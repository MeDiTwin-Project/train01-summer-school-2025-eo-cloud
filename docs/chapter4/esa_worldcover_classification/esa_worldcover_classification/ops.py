import gc
import os
from typing import Optional
from dagster import op, Out, Config, get_dagster_logger
from pystac_client import Client
import planetary_computer
import requests
import stackstac
import xarray as xr
from rasterio.enums import Resampling
from .utils import clean_attrs, clean_coords, map_labels, transform_bbox
from .configurations import (
    AWS_STAC_API,
    CLASS_MAPPING,
    PLANETARY_COMPUTER_STAC_API,
    PLANETARY_COMPUTER_TOKEN_URL,
)
from .train import train_model


logger = get_dagster_logger()


class StackConfig(Config):
    bbox: list[float]
    time_range: str


class ZarrConfig(Config):
    zarr_cache_dir: str


class TrainUNetConfig(Config):
    patch_size: int
    stride: int
    num_workers: int
    batch_size: int
    model: str
    epochs: int
    learning_rate: float
    loss: str
    in_channels: int
    out_classes: int
    mlflow_tracking_uri: Optional[str] = None
    mlflow_experiment_name: str
    model_path: str
    zarr_cache_dir: str
    device: str


@op(out={"pixels_output": Out(), "proj_output": Out(), "valid_mask": Out()})
def fetch_s2_stack(config: StackConfig) -> tuple[xr.DataArray, str, xr.DataArray]:
    catalog = Client.open(AWS_STAC_API)
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=config.bbox,
        datetime=config.time_range,
        query={
            "eo:cloud_cover": {"lt": 10},
            "s2:nodata_pixel_percentage": {"lt": 10},
        },
        max_items=5000,
    )
    all_items = search.item_collection()
    items = []
    granules = []
    for item in all_items:
        if item.properties["s2:granule_id"] not in granules:
            items.append(item)
            granules.append(item.properties["s2:granule_id"])

    logger.info("Found %d Sentinel-2-L2A items", len(items))
    proj = items[0].properties["proj:code"]
    bbox_utm = transform_bbox(config.bbox, items[0].properties["proj:code"])
    assets = ["blue", "green", "red", "nir", "swir16", "scl"]
    ds = stackstac.stack(
        items,
        assets=assets,
        bounds=bbox_utm,  # pyright: ignore
        resolution=20,
        epsg=int(proj.split(":")[-1]),
        dtype="float64",  # pyright: ignore
        rescale=False,
        snap_bounds=True,
        resampling=Resampling.nearest,
        chunksize=(1, 1, 512, 512),
    )

    cloud_values = [0, 1, 2, 3, 8, 9, 10]  # cloud, shadows, cirrus, etc.
    scl_mask = ds.sel(band="scl")
    bands = ds.sel(band=["blue", "green", "red", "nir", "swir16"])
    valid_mask = ~scl_mask.isin(cloud_values)
    bands_masked = bands.where(valid_mask)
    median_ds = bands_masked.groupby("time.month").median("time", skipna=True)
    valid_mask_median = ~xr.ufuncs.isnan(median_ds.isel(band=0))
    median_ds = median_ds.fillna(0)
    logger.info("Median dataset shape: %s", median_ds.shape)
    return (median_ds, proj, valid_mask_median)


@op
def fetch_worldcover_stack(
    config: StackConfig, proj: str, valid_mask: xr.DataArray
) -> xr.DataArray:
    logger.info("Projection: %s", proj)
    catalog = Client.open(PLANETARY_COMPUTER_STAC_API)
    response = requests.get(
        f"{PLANETARY_COMPUTER_TOKEN_URL}/esa-worldcover", timeout=10
    )

    if response.status_code == 200:
        response = response.json()
        token = response["token"]
        _ = {"Authorization": f"Bearer {token}"}
    else:
        print(f"Failed to get token. Status code: {response.status_code}")
        exit()
    search = search = catalog.search(
        collections=["esa-worldcover"],
        bbox=config.bbox,
        query={
            "start_datetime": {"eq": "2020-01-01T00:00:00Z"},
            "end_datetime": {"eq": "2020-12-31T23:59:59Z"},
        },
    )
    all_items = search.item_collection()
    items = [planetary_computer.sign_item(item) for item in all_items]
    logger.info("Found %d ESA World Cover items", len(items))
    bbox_utm = transform_bbox(config.bbox, proj)
    ds = stackstac.stack(
        items,
        assets=["map"],
        bounds=bbox_utm,  # pyright: ignore
        resolution=20,
        epsg=int(proj.split(":")[-1]),
        dtype="float64",  # pyright: ignore
        rescale=False,
        snap_bounds=True,
        resampling=Resampling.nearest,
        chunksize=(1, 1, 512, 512),
    )
    ds = ds.sel(time=ds.notnull().any(dim=["x", "y", "band"]))
    ds = ds.where(valid_mask)
    ds = ds.fillna(0)
    logger.info("WorldCover dataset shape: %s", ds.shape)
    return ds


@op
def save_to_zarr(
    config: ZarrConfig, features: xr.DataArray, labels: xr.DataArray
) -> str:
    features = features.squeeze()
    labels = labels.squeeze()
    features = features.drop_vars(
        [dim for dim in ["time", "month"] if dim in features.dims]
    )
    labels = labels.drop_vars([dim for dim in ["time", "month"] if dim in labels.dims])
    features, labels = xr.align(features, labels, join="inner")
    labels = map_labels(labels, CLASS_MAPPING)
    img_zarr_path = os.path.join(config.zarr_cache_dir, "img.zarr")
    mask_zarr_path = os.path.join(config.zarr_cache_dir, "mask.zarr")
    if not os.path.exists(img_zarr_path) and not os.path.exists(mask_zarr_path):
        features = features.chunk({"x": 512, "y": 512})
        labels = labels.chunk({"x": 512, "y": 512})
        features.data = features.data.compute_chunk_sizes()
        labels.data = labels.data.compute_chunk_sizes()
        features = clean_attrs(features)
        features = clean_coords(features)
        features.to_zarr(img_zarr_path)

        labels = clean_attrs(labels)
        labels = clean_coords(labels)
        labels.to_zarr(mask_zarr_path)
        del features
        del labels
        gc.collect()
    return config.zarr_cache_dir


@op
def train_unet(config: TrainUNetConfig, zarr_dir: str):  # pylint:disable=W0613
    train_model(config)
