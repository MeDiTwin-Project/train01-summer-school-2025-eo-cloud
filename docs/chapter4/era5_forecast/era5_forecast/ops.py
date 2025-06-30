import os
from dagster import op, Out, get_dagster_logger
import dask
import numpy as np
import xarray as xr
from xgboost.dask import DaskDMatrix, train
from .resources import DaskResource

logger = get_dagster_logger()

# ----------- CONFIG -----------
ZARR_URL = "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
LAGS = list(range(1, 7))  # 6 days autoregressive lag features




def create_lagged_features(da, lags):
    lagged = [da.shift(time=lag).rename(f"lag_{lag}") for lag in lags]
    return xr.merge(lagged + [da.rename("target")])


# ----------- OPS -----------
@op
def load_and_preprocess_data():
    ds = xr.open_zarr(
        ZARR_URL,
        chunks={"time": 1},  # type: ignore
        storage_options={"token": "anon"},
    )
    temp = ds["2m_temperature"].sel(
        time=slice("2018-01-01", "2018-01-31"),
        # latitude=slice(40, 50),
        # longitude=slice(0, 10),
    )
    daily = temp.resample(time="1D").mean()
    daily = daily.persist()
    return daily


@op(out={"features": Out(), "labels": Out()})
def generate_training_data(daily):
    ds_lagged = create_lagged_features(daily, lags=LAGS)
    X = xr.concat([ds_lagged[f"lag_{lag}"] for lag in LAGS], dim="feature")
    X = (
        X.stack(sample=("time", "latitude", "longitude"))
        .transpose("sample", "feature")
        .data
    )
    y = ds_lagged["target"].chunk({"time": -1, "latitude": 10, "longitude": 10})
    y = y.stack(sample=("time", "latitude", "longitude")).data
    return X, y


# @op
# def train_model(my_dask_resource: DaskResource, X, y):
#     client = my_dask_resource.make_dask_cluster()
#     logger.info("Dask dashboard link %s", client.dashboard_link)
#     sample_frac = 0.05  # or whatever % you'd like
#     logger.info(f"Sampling {sample_frac*100:.0f}% of data before rechunking")

#     n_samples = X.shape[0]
#     sample_size = int(n_samples * sample_frac)
#     random_indices = np.random.permutation(n_samples)[:sample_size]
#     X = X[random_indices]
#     y = y[random_indices]
#     logger.info("X.shape: %s", X.shape)
#     logger.info("y.shape: %s", y.shape)
#     chunk_size = 32  # or whatever fits your cluster
#     logger.info("Rechunking X and y...")
#     X = X.rechunk((chunk_size, -1))  # all columns together in each chunk
#     y = y.rechunk((chunk_size,))  # chunk by rows for labels
#     logger.info("Creating DaskDMatrix...")
#     dtrain = DaskDMatrix(client, X, y)
#     logger.info("Starting training...")
#     output = train(
#         client,
#         {"verbosity": 2, "tree_method": "hist", "objective": "reg:squarederror"},
#         dtrain,
#         num_boost_round=100,
#         evals=[(dtrain, "train")],
#         early_stopping_rounds=4,
#     )
#     booster = output["booster"]
#     os.makedirs("models", exist_ok=True)
#     booster.save_model("models/xgb_model.json")
#     client.close()

@op
def train_model(my_dask_resource: DaskResource, X, y):
    client = my_dask_resource.make_dask_cluster()
    logger.info("Dask dashboard link %s", client.dashboard_link)

    sample_frac = 0.05
    logger.info(f"Sampling {sample_frac * 100:.0f}% of data before rechunking")

    n_samples = X.shape[0]
    sample_size = int(n_samples * sample_frac)
    random_indices = np.random.permutation(n_samples)[:sample_size]

    # Turn indices into a Dask array for indexing
    random_indices = dask.array.from_array(random_indices, chunks=(sample_size,))

    # Sample X and y using Dask indexing
    X = X[random_indices]
    y = y[random_indices]

    logger.info("X.shape: %s", X.shape)
    logger.info("y.shape: %s", y.shape)

    logger.info("Splitting sampled data into train/val sets using Dask...")
    val_frac = 0.2
    val_size = int(sample_size * val_frac)
    train_size = sample_size - val_size


    X_train = X[:train_size]
    y_train = y[:train_size]
    X_val = X[train_size:]
    y_val = y[train_size:]

    chunk_size = 32
    X_train = X_train.rechunk((chunk_size, -1))
    y_train = y_train.rechunk((chunk_size,))
    X_val = X_val.rechunk((chunk_size, -1))
    y_val = y_val.rechunk((chunk_size,))

    logger.info("Creating DaskDMatrix for training and validation...")
    dtrain = DaskDMatrix(client, X_train, y_train)
    dval = DaskDMatrix(client, X_val, y_val)

    logger.info("Starting training with validation...")
    output = train(
        client,
        {
            "verbosity": 2,
            "tree_method": "hist",
            "objective": "reg:squarederror",
        },
        dtrain,
        num_boost_round=100,
        evals=[(dtrain, "train"), (dval, "validation")],
        early_stopping_rounds=4,
    )
    booster = output["booster"]
    best_iteration = booster.best_iteration
    logger.info(f"Training stopped at iteration: {best_iteration}")
    os.makedirs("models", exist_ok=True)
    booster.save_model("models/xgb_model.json")
    logger.info("Model saved to models/xgb_model.json")

    client.close()
