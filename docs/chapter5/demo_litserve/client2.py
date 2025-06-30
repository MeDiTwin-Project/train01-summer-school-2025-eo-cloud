import asyncio
import httpx


async def main():
    async with httpx.AsyncClient() as client:
        response = await client.post("http://localhost:8000/predict", json={"input": 4})
        print(response.json())


asyncio.run(main())
