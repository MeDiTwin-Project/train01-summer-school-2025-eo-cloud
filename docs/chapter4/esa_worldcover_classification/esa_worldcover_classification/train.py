import os
from tqdm import tqdm
import torch
from torch.utils.data import DataLoader
import mlflow
from dagster import get_dagster_logger
import xarray as xr
from sklearn.model_selection import train_test_split
from torchmetrics import JaccardIndex
from torchmetrics.segmentation import DiceScore, MeanIoU
from dotenv import load_dotenv
from .loss import FocalLoss
from .model import UNet, UNetBaseLine, SegformerB0FourBand
from .dataset import XarrayPatchDataset
from .utils import compute_valid_patch_indices

load_dotenv("../../.env")

MLFLOW_SERVER_URL = os.getenv("MLFLOW_SERVER_URL")
MLFLOW_TRACKING_USERNAME = os.getenv("MLFLOW_TRACKING_USERNAME")
MLFLOW_TRACKING_PASSWORD = os.getenv("MLFLOW_TRACKING_PASSWORD")
S3_ACCESS_KEY=os.getenv("S3_ACCESS_KEY")
S3_SECRET_ACCESS_KEY=os.getenv("S3_SECRET_ACCESS_KEY")
S3_END_POINT=os.getenv("S3_END_POINT")
logger = get_dagster_logger()


def train_model(config):
    os.makedirs(os.path.dirname(config.model_path), exist_ok=True)
    if not config.mlflow_tracking_uri:
        mlflow_tracking_uri = MLFLOW_SERVER_URL
    else:
        mlflow_tracking_uri = config.mlflow_tracking_uri
    if config.model == "unet":
        model = UNet(
            in_channels=config.in_channels,
            out_classes=config.out_classes,
            dropout=0.2,
        )
    elif config.model == "segformer":
        model = SegformerB0FourBand(
            in_channels=config.in_channels,
            out_classes=config.out_classes,
        )
    else:
        model = UNetBaseLine(
            in_channels=config.in_channels, out_classes=config.out_classes
        )
    mask = xr.open_zarr(os.path.join(config.zarr_cache_dir, "mask.zarr"))
    mask = next(iter(mask.data_vars.values()))
    full_indices = compute_valid_patch_indices(
        mask,
        config.patch_size,
        config.stride,
        threshold=0.1
    )
    # Shuffle + split
    train_indices, val_indices = train_test_split(
        full_indices, test_size=0.2, random_state=42
    )
    train_dataset = XarrayPatchDataset(
        config.patch_size,
        config.stride,
        config.zarr_cache_dir,
        indices=train_indices
    )
    valid_dataset = XarrayPatchDataset(
        config.patch_size,
        config.stride,
        config.zarr_cache_dir,
        indices=val_indices
    )
    if config.loss == "focal":
        criterion = FocalLoss(alpha=None, gamma=2.0, ignore_index=0)
    else:
        criterion = torch.nn.CrossEntropyLoss(ignore_index=0)
    optimizer = torch.optim.Adam(model.parameters(), lr=config.learning_rate)
    jaccard = JaccardIndex(
        task="multiclass",
        num_classes=config.out_classes,
        average="weighted",
        zero_division=0.0,
        ignore_index=0,
    ).to(config.device)
    dice = DiceScore(
        num_classes=config.out_classes, input_format="index", zero_division=0.0
    ).to(config.device)
    iou = MeanIoU(num_classes=config.out_classes, input_format="index").to(
        config.device
    )
    model.to(config.device)
    model.train()
    train_loader = DataLoader(
        train_dataset,
        batch_size=config.batch_size,
        shuffle=True,
        num_workers=config.num_workers,
        prefetch_factor=2,
    )
    val_loader = DataLoader(
        valid_dataset,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=config.num_workers,
        prefetch_factor=2,
    )
    n_train = len(train_loader)
    n_val = len(val_loader)
    best_val_loss = float("inf")
    best_model_path = os.path.join(os.path.dirname(config.model_path), f"best_model.pth")
    os.environ["MLFLOW_TRACKING_USERNAME"] = MLFLOW_TRACKING_USERNAME
    os.environ["MLFLOW_TRACKING_PASSWORD"] = MLFLOW_TRACKING_PASSWORD
    os.environ["AWS_ACCESS_KEY_ID"] = S3_ACCESS_KEY
    os.environ["AWS_SECRET_ACCESS_KEY"] = S3_SECRET_ACCESS_KEY
    os.environ["MLFLOW_S3_ENDPOINT_URL"] = S3_END_POINT
    mlflow.set_tracking_uri(mlflow_tracking_uri)
    mlflow.set_experiment(config.mlflow_experiment_name)
    with mlflow.start_run():
        mlflow.log_params(
            {
                "model": config.model,
                "num_epochs": config.epochs,
                "learning_rate": config.learning_rate,
                "loss": config.loss,
                "batch_size": config.batch_size,
                "patch_size": config.patch_size,
                "stride": config.stride,
                "num_workers": config.num_workers,
                "in_channels": config.in_channels,
                "out_classes": config.out_classes,
                "zarr_cache_dir": config.zarr_cache_dir,
                "model_path": config.model_path,
                "best_model_path": best_model_path,
            }
        )
        for epoch in range(config.epochs):  # pylint:disable=W0612
            progress_bar = tqdm(train_loader, desc=f"Epoch {epoch+1}", leave=False)
            total_train_loss = 0
            total_train_dice = 0
            total_train_jaccard = 0
            total_train_iou = 0
            total_val_loss = 0
            total_val_dice = 0
            total_val_jaccard = 0
            total_val_iou = 0
            model.train()
            for _, (X_batch, y_batch) in enumerate(progress_bar):
                X_batch = X_batch.to(config.device)
                y_batch = y_batch.to(config.device)
                out = model(X_batch)
                loss = criterion(out, y_batch)
                preds = torch.argmax(out, dim=1)
                dice_coef = dice(preds, y_batch)
                jaccard_index = jaccard(preds, y_batch)
                iou_index = iou(preds, y_batch)
                optimizer.zero_grad()
                # torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                loss.backward()
                optimizer.step()
                total_train_loss += loss.item()
                total_train_dice += dice_coef.item()
                total_train_jaccard += jaccard_index.item()
                total_train_iou += iou_index.item()

            mlflow.log_metric("loss", total_train_loss / n_train, step=epoch)
            mlflow.log_metric("dice", total_train_dice / n_train, step=epoch)
            mlflow.log_metric("jaccard", total_train_jaccard / n_train, step=epoch)
            mlflow.log_metric("iou", total_train_iou / n_train, step=epoch)
            model.eval()
            with torch.no_grad():
                for X_batch, y_batch in val_loader:
                    X_batch = X_batch.to(config.device)
                    y_batch = y_batch.to(config.device)
                    out = model(X_batch)
                    loss = criterion(out, y_batch)
                    preds = torch.argmax(out, dim=1)
                    total_val_loss += loss.item()
                    total_val_dice += dice(preds, y_batch).item()
                    total_val_jaccard += jaccard(preds, y_batch).item()
                    total_val_iou += iou(preds, y_batch).item()
            avg_val_loss = total_val_loss / n_val
            mlflow.log_metric("val_loss", avg_val_loss, step=epoch)
            mlflow.log_metric("val_dice", total_val_dice / n_val, step=epoch)
            mlflow.log_metric("val_jaccard", total_val_jaccard / n_val, step=epoch)
            mlflow.log_metric("val_iou", total_val_iou / n_val, step=epoch)
            if avg_val_loss < best_val_loss:
                best_val_loss = avg_val_loss
                torch.save(model.state_dict(),best_model_path)
                logger.info(f"Saved new best model at epoch {epoch+1} with val_loss={avg_val_loss:.4f}")
        torch.save(model.state_dict(), config.model_path)
        input_example = X_batch[0].unsqueeze(0).cpu().numpy()
        mlflow.pytorch.log_model(model, artifact_path="last_model",input_example=input_example)
        model.load_state_dict(torch.load(best_model_path))
        mlflow.pytorch.log_model(model, artifact_path="best_model",input_example=input_example)
