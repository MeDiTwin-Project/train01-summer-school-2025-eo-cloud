import logging
import xarray as xr
import numpy as np
from pyproj import Transformer
import dask.array as da
from numpy.lib.stride_tricks import sliding_window_view


def transform_bbox(bbox_wgs84, dest_crs):
    transformer = Transformer.from_crs("epsg:4326", dest_crs, always_xy=True)
    minx, miny = transformer.transform(bbox_wgs84[0], bbox_wgs84[1])
    maxx, maxy = transformer.transform(bbox_wgs84[2], bbox_wgs84[3])
    bbox_utm = [minx, miny, maxx, maxy]
    return bbox_utm


def map_labels(labels: xr.DataArray, mapping: dict[int, int]) -> xr.DataArray:
    data = labels.values
    mapped = np.full_like(data, fill_value=0, dtype=np.int32)
    for original, new in mapping.items():
        mapped[data == original] = new
    return xr.DataArray(mapped, coords=labels.coords, dims=labels.dims)


def clean_attrs(da_or_ds):
    # Only keep simple, JSON-serializable entries in attrs
    da_or_ds.attrs = {
        k: v
        for k, v in da_or_ds.attrs.items()
        if isinstance(v, (str, int, float, list, dict, bool, type(None)))
    }
    return da_or_ds


def clean_coords(  # pylint:disable=W0102
    ds: xr.DataArray, keep: list[str] = []
) -> xr.DataArray:
    """
    Remove non-dimension coordinates and attributes from an xarray Dataset,
    except those explicitly listed in `keep`.

    Parameters:
    ----------
    ds : xr.Dataset
        The dataset to clean.
    keep : list of str, optional
        List of coordinate names to keep, even if they are non-dimension coords.

    Returns:
    -------
    xr.Dataset
        Cleaned dataset with only dimension coordinates and selected metadata.
    """
    # Get all dimension coordinates
    dim_coords = list(ds.dims)

    # Identify coordinates to drop (non-dim, not explicitly kept)
    drop_coords = [c for c in ds.coords if c not in dim_coords and c not in keep]

    # Drop extra coordinates
    ds = ds.drop_vars(drop_coords)

    return ds


def compute_valid_patch_indices(
    mask: xr.DataArray, patch_size: int, stride: int, threshold: float = 0.1
):
    """
    Compute top-left coordinates of valid patches based on non-NaN ratio in each patch.

    Args:
        mask (xr.DataArray): 2D xarray DataArray (e.g. land cover labels or cloud mask).
        patch_size (int): Size of square patches.
        stride (int): Stride of sliding window.
        threshold (float): Minimum fraction of valid (non-NaN) pixels in a patch.

    Returns:
        List of (i, j) tuples (top-left corners of valid patches).
    """
    # Convert to dask array and binarize: 1 = valid, 0 = NaN
    binary_mask = (~da.isnan(mask.data)).astype("uint8")  # type: ignore

    # Convert to NumPy (only metadata) to get shape info
    _, _ = binary_mask.shape
    logging.info("Shape of binary mask: %s", binary_mask.shape)
    # Sliding windows over 2D: shape becomes (num_patches_y, num_patches_x, patch_size, patch_size)
    sw = sliding_window_view(binary_mask, (patch_size, patch_size))[::stride, ::stride]

    # Compute mean valid fraction per patch (still lazy)
    patch_valid_fraction = sw.mean(axis=(-1, -2))

    # Evaluate only the valid locations
    patch_valid_fraction = patch_valid_fraction.compute()

    # Get coordinates where patch validity exceeds threshold
    valid_coords = np.argwhere(patch_valid_fraction >= threshold)
    # Map patch indices back to full image pixel coords
    indices = [(i * stride, j * stride) for i, j in valid_coords]

    return indices
