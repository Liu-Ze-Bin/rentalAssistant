from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.map_client import MapClientError
from app.llm_client import LLMClientError
from app.models import RecommendRequest, RecommendResponse
from app.service import recommend_houses


app = FastAPI(title="Rental Assistant API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/recommend", response_model=RecommendResponse)
async def recommend(req: RecommendRequest) -> RecommendResponse:
    try:
        return await recommend_houses(req)
    except (MapClientError, LLMClientError) as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"内部错误: {e}") from e
