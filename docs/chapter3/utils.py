import math
import datetime
import numpy as np
import torch
import einops
import rasterio
from PIL import Image
from pyproj import Transformer
import torch.nn.functional as F


def get_patch_centers(image_path, patch_size, stride):
    with rasterio.open(image_path) as src:
        transform = src.transform
        crs = src.crs
        width = src.width
        height = src.height
    transformer = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    centers = []
    for i in range(0, height - patch_size + 1, stride):
        for j in range(0, width - patch_size + 1, stride):
            center_x, center_y = transform * (j + patch_size / 2, i + patch_size / 2)
            center_lon, center_lat = transformer.transform(center_x, center_y)
            centers.append((center_lon, center_lat))
    return centers


def create_image_patches(image_path, patch_size, stride):
    if image_path.endswith(".tif"):
        image = rasterio.open(image_path).read()
        image_np = np.moveaxis(image, 0, -1)
    else:
        image = Image.open(image_path).convert("RGB")
        image_np = np.array(image)
    image_np = image_np[..., ::-1]
    image_np = (image_np / 255.0) * 10000
    image_tensor = torch.from_numpy(image_np).permute(2, 0, 1)
    patches = image_tensor.unfold(1, patch_size, stride).unfold(2, patch_size, stride)
    patches = patches.contiguous().view(3, -1, patch_size, patch_size)
    patches = patches.permute(1, 0, 2, 3)
    return patches


def extract_datetime_from_filename(filename):
    datetime_str = filename.split("_")[1]
    date = datetime.datetime.strptime(datetime_str, "%Y%m%dT%H%M%S")
    return date


def normalize_timestamp(date):
    week = date.isocalendar().week * 2 * np.pi / 52
    hour = date.hour * 2 * np.pi / 24
    return (math.sin(week), math.cos(week)), (math.sin(hour), math.cos(hour))


def normalize_latlon(lat, lon):
    lat = lat * np.pi / 180
    lon = lon * np.pi / 180
    return (math.sin(lat), math.cos(lat)), (math.sin(lon), math.cos(lon))


def denormalize_images(normalized_images, means, stds):
    means = np.array(means)
    stds = np.array(stds)
    means = means.reshape(1, -1, 1, 1)  # pylint:disable=E1121
    stds = stds.reshape(1, -1, 1, 1)  # pylint:disable=E1121
    denormalized_images = normalized_images * stds + means
    return denormalized_images


def rearrange_embeddings(unmsk_patch):
    unmsk_embed = einops.rearrange(
        unmsk_patch[:, 1:, :].detach().cpu().numpy(), "b (h w) d-> b d h w", h=32, w=32
    )
    return unmsk_embed


def denormalize_latlon(lat_sin_cos, lon_sin_cos):
    lat_sin, lat_cos = lat_sin_cos
    lon_sin, lon_cos = lon_sin_cos

    lat = math.atan2(lat_sin, lat_cos) * 180 / np.pi
    lon = math.atan2(lon_sin, lon_cos) * 180 / np.pi

    return lat, lon


def reconstruct_image_from_patches(patches, image_size, patch_size, stride, channels=1):
    # Calculate the number of patches along height and width
    num_patches_h = (image_size[0] - patch_size) // stride + 1
    num_patches_w = (image_size[1] - patch_size) // stride + 1

    # Initialize an empty tensor to hold the reconstructed image
    reconstructed_image = torch.zeros(channels, image_size[0], image_size[1])

    # Initialize a tensor to count the number of times each pixel is covered by a patch
    count_tensor = torch.zeros(channels, image_size[0], image_size[1])

    # Iterate over the patches and place them in the reconstructed image tensor
    patch_idx = 0
    for i in range(0, num_patches_h * stride, stride):
        for j in range(0, num_patches_w * stride, stride):
            reconstructed_image[:, i : i + patch_size, j : j + patch_size] += patches[
                patch_idx
            ]
            count_tensor[:, i : i + patch_size, j : j + patch_size] += 1
            patch_idx += 1

    image_np = reconstructed_image.permute(1, 2, 0).cpu().numpy().astype(np.float32)
    return image_np


def save_array_as_geotiff(array, reference_image_path, output_path):
    # Open the reference image to get metadata
    with rasterio.open(reference_image_path) as src:
        meta = src.meta.copy()
        transform = src.transform

    # Update the metadata to match the array dimensions
    meta.update(
        {
            "driver": "GTiff",
            "height": array.shape[0],
            "width": array.shape[1],
            "count": array.shape[2],
            "dtype": array.dtype,
            "transform": transform,
        }
    )

    # Write the array to a new GeoTIFF file
    with rasterio.open(output_path, "w", **meta) as dst:
        for i in range(array.shape[2]):
            dst.write(array[:, :, i], i + 1)


def pixelwise_cosine_distance_npy(P, Q):
    """
    Compute pixel-wise cosine distance between two tensors (P, Q) for each pixel.
    P and Q are numpy arrays of shape (batch_size, 1024, 32, 32).
    """
    # Normalize the embeddings along the channel axis (axis=1)
    P_norm = P / np.linalg.norm(P, axis=1, keepdims=True)
    Q_norm = Q / np.linalg.norm(Q, axis=1, keepdims=True)

    # Compute cosine similarity for each pixel (dot product along the channel axis)
    cosine_sim = np.sum(P_norm * Q_norm, axis=1)  # Sum across the 1024 channels
    cosine_dist = 1 - cosine_sim  # Cosine distance = 1 - cosine similarity

    return cosine_dist


def pixelwise_cosine_distance_torch(P, Q):
    """
    Compute pixel-wise cosine distance between two tensors (P, Q) for each pixel.
    P and Q are tensors of shape (batch_size, 1024, 32, 32).
    """
    # Normalize the embeddings along the channel (1024) and spatial dimensions (32, 32)
    P_norm = F.normalize(P, p=2, dim=1)  # Normalize across channel axis (dim=1)
    Q_norm = F.normalize(Q, p=2, dim=1)

    # Compute cosine similarity for each pixel
    cosine_sim = torch.sum(P_norm * Q_norm, dim=1)  # Sum across the channel dimension
    cosine_dist = 1 - cosine_sim  # Cosine distance = 1 - cosine similarity

    return cosine_dist
