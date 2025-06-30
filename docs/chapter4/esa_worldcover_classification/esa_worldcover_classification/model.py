import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers.models.segformer import (
    SegformerForSemanticSegmentation,
    SegformerConfig,
)


class UNetBaseLine(nn.Module):
    def __init__(self, in_channels=4, out_classes=11, dropout=0.2):
        super(UNetBaseLine, self).__init__()

        def conv_block(in_ch, out_ch):
            return nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 3, padding=1),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_ch, out_ch, 3, padding=1),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Dropout2d(dropout),
            )

        self.enc1 = conv_block(in_channels, 64)
        self.enc2 = conv_block(64, 128)
        self.enc3 = conv_block(128, 256)

        self.bottleneck = conv_block(256, 512)

        self.pool = nn.MaxPool2d(2)

        self.dec2 = conv_block(512 + 128, 128)
        self.dec1 = conv_block(128 + 64, 64)

        self.final = nn.Conv2d(64, out_classes, kernel_size=1)

    def forward(self, x):
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool(e1))
        e3 = self.enc3(self.pool(e2))
        b = self.bottleneck(self.pool(e3))

        d2 = self._upsample_concat(b, e2)
        d2 = self.dec2(d2)

        d1 = self._upsample_concat(d2, e1)
        d1 = self.dec1(d1)

        return self.final(d1)  # (B, 11, H, W)

    def _upsample_concat(self, x, skip):
        x = F.interpolate(x, size=skip.shape[2:], mode="bilinear", align_corners=False)
        return torch.cat([x, skip], dim=1)


class UNet(nn.Module):
    def __init__(self, in_channels=4, out_classes=11, dropout=0.1, init_weights=True):
        super(UNet, self).__init__()

        def conv_block(in_ch, out_ch):
            return nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 3, padding=1),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_ch, out_ch, 3, padding=1),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Dropout2d(dropout),
            )

        # Encoder
        self.enc1 = conv_block(in_channels, 64)
        self.enc2 = conv_block(64, 128)
        self.enc3 = conv_block(128, 256)

        self.pool = nn.MaxPool2d(2)

        # Bottleneck
        self.bottleneck = conv_block(256, 512)

        # Decoder
        self.dec3 = conv_block(512 + 256, 256)
        self.dec2 = conv_block(256 + 128, 128)
        self.dec1 = conv_block(128 + 64, 64)
        self.dec0 = conv_block(64, 32)

        # Final classifier
        self.final = nn.Conv2d(32, out_classes, kernel_size=1)

        if init_weights:
            self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                nn.init.kaiming_normal_(m.weight, nonlinearity="relu")
                if m.bias is not None:
                    nn.init.zeros_(m.bias)

    def forward(self, x):
        e1 = self.enc1(x)  # (B, 64, H, W)
        e2 = self.enc2(self.pool(e1))  # (B, 128, H/2, W/2)
        e3 = self.enc3(self.pool(e2))  # (B, 256, H/4, W/4)
        b = self.bottleneck(self.pool(e3))  # (B, 512, H/8, W/8)

        d3 = self._upsample_concat(b, e3)  # (B, 512+256, H/4, W/4)
        d3 = self.dec3(d3)

        d2 = self._upsample_concat(d3, e2)  # (B, 256+128, H/2, W/2)
        d2 = self.dec2(d2)

        d1 = self._upsample_concat(d2, e1)  # (B, 128+64, H, W)
        d1 = self.dec1(d1)

        d0 = self.dec0(d1)  # (B, 32, H, W)

        return self.final(d0)  # logits: (B, out_classes, H, W)

    def _upsample_concat(self, x, skip):
        x = F.interpolate(x, size=skip.shape[2:], mode="bilinear", align_corners=False)
        return torch.cat([x, skip], dim=1)


class SegformerB0FourBand(nn.Module):
    def __init__(self, in_channels=4, out_classes=11):
        super().__init__()

        # Step 1: Load pretrained model to extract 3-channel conv weights
        pretrained_model = SegformerForSemanticSegmentation.from_pretrained(
            "nvidia/segformer-b0-finetuned-ade-512-512"
        )
        pretrained_conv = pretrained_model.segformer.encoder.patch_embeddings[0].proj
        pretrained_weights = pretrained_conv.weight  # type: ignore # shape: [32, 3, 7, 7]

        # Step 2: Create modified config
        config = SegformerConfig.from_pretrained(
            "nvidia/segformer-b0-finetuned-ade-512-512"
        )
        config.num_channels = in_channels
        config.num_labels = out_classes

        # Step 3: Create your model
        self.model = SegformerForSemanticSegmentation(config)

        # Step 4: Replace first conv with 4-band version and copy weights
        old_conv = self.model.segformer.encoder.patch_embeddings[0].proj
        new_conv = nn.Conv2d(
            4,
            old_conv.out_channels,  # type: ignore
            kernel_size=old_conv.kernel_size,  # type: ignore
            stride=old_conv.stride,  # type: ignore
            padding=old_conv.padding,  # type: ignore
            bias=old_conv.bias is not None,  # type: ignore
        )
        with torch.no_grad():
            new_conv.weight[:, :3] = pretrained_weights  # type: ignore # use original RGB weights
            new_conv.weight[:, 3] = pretrained_weights[:, 0]  # type: ignore # init 4th like Red
            if old_conv.bias is not None:  # type: ignore
                new_conv.bias.copy_(pretrained_conv.bias)  # type: ignore
        self.model.segformer.encoder.patch_embeddings[0].proj = new_conv

        # Step 5: Load other pretrained weights (except the mismatched ones)
        state_dict = pretrained_model.state_dict()
        for key in [
            "segformer.encoder.patch_embeddings.0.proj.weight",
            "decode_head.classifier.weight",
            "decode_head.classifier.bias",
        ]:
            state_dict.pop(key, None)
        self.model.load_state_dict(state_dict, strict=False)

    def forward(self, x):
        logits = self.model(pixel_values=x).logits
        logits = F.interpolate(
            logits, size=x.shape[-2:], mode="bilinear", align_corners=False
        )
        logits = logits.contiguous()
        return logits
