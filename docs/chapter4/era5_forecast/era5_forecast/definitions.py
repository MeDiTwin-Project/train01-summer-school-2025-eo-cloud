from dagster import Definitions, load_assets_from_modules

from era5_forecast import assets  # noqa: TID252
from era5_forecast.jobs import training_pipeline
from era5_forecast.resources import DaskResource  # noqa: TID252

all_assets = load_assets_from_modules([assets])

defs = Definitions(
    assets=all_assets,
    jobs=[training_pipeline],
    resources={"my_dask_resource": DaskResource(n_workers=4)},
)
