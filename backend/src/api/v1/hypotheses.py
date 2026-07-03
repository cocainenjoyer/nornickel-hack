"""
POST /hypotheses/generate — генерация ранжированных гипотез по запросу с KPI.
"""

import logging

from fastapi import APIRouter

from src.schemas.hypothesis import GenerateRequest, GenerateResponse
from src.services.inference_service import generate_hypotheses

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/hypotheses", tags=["hypotheses"])


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    """Запрос → топ-K гипотез со ссылками на источники."""
    hypotheses = generate_hypotheses(
        query=request.query,
        weights=request.weights,
        similarity_threshold=request.similarity_threshold,
        top_k=request.top_k,
    )
    return GenerateResponse(
        query=request.query,
        count=len(hypotheses),
        hypotheses=hypotheses,
    )
