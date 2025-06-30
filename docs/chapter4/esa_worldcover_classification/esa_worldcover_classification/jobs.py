from dagster import job
from .ops import fetch_s2_stack, fetch_worldcover_stack, save_to_zarr, train_unet


@job
def s2_worldcover_landcover_classification_pipeline():
    features, proj, mask = fetch_s2_stack()  # pylint:disable=E1120
    labels = fetch_worldcover_stack(proj, mask)  # pylint:disable=E1120
    zarr_dir = save_to_zarr(features, labels)  # pylint:disable=E1120
    train_unet(zarr_dir)  # pylint:disable=E1120
