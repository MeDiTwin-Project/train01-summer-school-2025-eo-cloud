from dagster import Definitions, load_assets_from_modules

from esa_worldcover_classification import assets  # noqa: TID252
from esa_worldcover_classification.jobs import (
    s2_worldcover_landcover_classification_pipeline,
)

all_assets = load_assets_from_modules([assets])

defs = Definitions(
    assets=all_assets,
    jobs=[s2_worldcover_landcover_classification_pipeline],  # pylint:disable=E1120
)
