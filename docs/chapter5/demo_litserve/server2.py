from typing import Dict
import litserve as ls
from pydantic import BaseModel as PydanticBaseModel
from fastapi.middleware.cors import CORSMiddleware


class BaseModel(PydanticBaseModel):
    class Config:
        arbitrary_types_allowed = True


class SimpleLitRequest(BaseModel):
    input: float


class SimpleLitResponse(BaseModel):
    output: float


class AsyncLitAPI(ls.LitAPI):
    def setup(self, device):
        self.model1 = lambda x: x**2  # pylint:disable=W0201
        self.model2 = lambda x: x**3  # pylint:disable=W0201

    async def decode_request(self, request: SimpleLitRequest):  # type: ignore pylint:disable=W0221
        return request.input

    async def predict(self, x: float):  # type: ignore pylint:disable=W0221
        squared = self.model1(x)
        cubed = self.model2(x)
        output = squared + cubed
        return {"output": output}

    async def encode_response(self, output: Dict) -> SimpleLitResponse:  # type: ignore pylint:disable=W0221
        return SimpleLitResponse(output=output["output"])


if __name__ == "__main__":
    api = AsyncLitAPI(enable_async=True)
    cors_middleware = (
        CORSMiddleware,
        {
            "allow_origins": ["*"],  # Allows all origins
            "allow_methods": ["GET", "POST"],  # Allows GET and POST methods
            "allow_headers": ["*"],  # Allows all headers
        },
    )
    server = ls.LitServer(api, accelerator="auto", middlewares=[cors_middleware])
    server.run(port=8000)
