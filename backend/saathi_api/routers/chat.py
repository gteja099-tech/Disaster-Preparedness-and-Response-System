"""AI disaster preparedness chat endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from saathi_api.dependencies import get_chat_service, get_engine, require_csrf
from saathi_api.schemas.features import ChatRequest, ChatResponse
from saathi_api.services.chat import ChatService

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(require_csrf)])
async def post_chat(
    payload: ChatRequest,
    engine: Any | None = Depends(get_engine),
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    """Answer preparedness questions with urgent-danger gating, PII redaction, and verified sources."""
    result = await chat_service.answer_question(
        engine=engine,
        question=payload.question,
        hazard=payload.hazard,
        location_id=payload.locationId,
        lang=payload.lang,
        allow_cloud=payload.allowCloud,
    )
    return ChatResponse(**result)
