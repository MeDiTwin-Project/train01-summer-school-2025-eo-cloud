import os
import torch
from torch.utils.data import Dataset
import xarray as xr
from .utils import compute_valid_patch_indices


class XarrayPatchDataset(Dataset):
    def __init__(self, patch_size: int, stride: int, zarr_cache_dir: str,indices=None):
        """
        Dataset for extracting patches from xarray images, using precomputed valid patch indices.

        Args:
            patch_size (int): Size of square patches.
            stride (int): Stride of sliding window.
            zarr_cache_dir (str): Directory to store the cached data in Zarr format.
        """
        self.patch_size = patch_size
        self.stride = stride
        self.zarr_cache_dir = zarr_cache_dir
        self.img_zarr_path = os.path.join(zarr_cache_dir, "img.zarr")
        self.mask_zarr_path = os.path.join(zarr_cache_dir, "mask.zarr")
        self.img = xr.open_zarr(self.img_zarr_path)
        self.img = next(iter(self.img.data_vars.values()))
        self.mask = xr.open_zarr(self.mask_zarr_path)
        self.mask = next(iter(self.mask.data_vars.values()))
        self.mask.data.compute_chunk_sizes()
        if indices is None:
            full_indices = compute_valid_patch_indices(self.mask, patch_size, stride, threshold=0.1)
        self.valid_indices = (
            indices if indices is not None else full_indices
        )

    def __len__(self):
        """Return the number of valid patches."""
        return len(self.valid_indices)

    def __getitem__(self, idx):
        """Get the patch at the given index."""
        # Get the top-left coordinates of the patch
        i, j = self.valid_indices[idx]

        # Use Dask arrays directly for patch extraction
        img_patch = self.img[:, i : i + self.patch_size, j : j + self.patch_size]
        mask_patch = self.mask[i : i + self.patch_size, j : j + self.patch_size]

        # Convert to Dask arrays (lazily loaded)
        img_patch = img_patch.data  # Dask array
        mask_patch = mask_patch.data  # Dask array

        # Compute and convert to PyTorch tensors
        x = torch.tensor(img_patch.compute(), dtype=torch.float32)
        y = torch.tensor(mask_patch.compute(), dtype=torch.long)

        # Scale and apply mask
        x = x / 10000.0
        x = x.clip(min=0.0, max=1.0)

        return x, y
