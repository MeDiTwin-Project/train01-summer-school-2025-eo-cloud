from typing import Dict, List
import torch
import numpy as np
import litserve as ls
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel as PydanticBaseModel
from model import UNet
from config import IN_CHANNELS, OUT_CLASSES, MODEL_PATH


class BaseModel(PydanticBaseModel):
    class Config:
        arbitrary_types_allowed = True


class ESAWCRequest(BaseModel):
    image: List[List[List[float]]]


class ESAWCResponse(BaseModel):
    output: List[List[int]]


class ESAWorldCoverLitAPI(ls.LitAPI):
    def setup(self, device):
        self.model = UNet(  # pylint:disable=W0201
            in_channels=IN_CHANNELS, out_classes=OUT_CLASSES, dropout=0.0
        )
        self.model.load_state_dict(
            torch.load(MODEL_PATH, weights_only=True, map_location="cpu")
        )
        self.model.to(device)
        self.model.eval()
        self.device = device

    def decode_request(self, request: ESAWCRequest):  # type: ignore pylint:disable=W0221,W0236
        image_array = np.array(request.image, dtype=np.float32)
        return image_array

    def predict(self, x: np.array):  # type: ignore pylint:disable=W0221,W0236
        x = x / 10000.0
        x = torch.from_numpy(x).float()
        x = x.clip(min=0.0, max=1.0)
        x = x.to(self.device)
        with torch.no_grad():
            prediction = self.model(x.unsqueeze(0))  # Add batch dimension
        mask = torch.argmax(prediction, dim=1)
        return {"output": mask.cpu().numpy()[0, ...].tolist()}

    def encode_response(self, output: Dict) -> ESAWCResponse:  # type: ignore pylint:disable=W0221,W0236
        return ESAWCResponse(output=output["output"])  # type: ignore


if __name__ == "__main__":
    api = ESAWorldCoverLitAPI()
    cors_middleware = (
        CORSMiddleware,
        {
            "allow_origins": ["*"],  # Allows all origins
            "allow_methods": ["GET", "POST"],  # Allows GET and POST methods
            "allow_headers": ["*"],  # Allows all headers
        },
    )
    server = ls.LitServer(
        api,
        accelerator="auto",
        middlewares=[cors_middleware],
        # devices=3, #1 on CUDA VMs with 1 GPU, locally on mps you can scale to 3 or more
    )
    server.run(port=8000)
