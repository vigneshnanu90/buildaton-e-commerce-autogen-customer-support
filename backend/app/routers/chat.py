from fastapi import APIRouter

from app.config import get_settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import chat_service

router = APIRouter(prefix="/api/chat", tags=["Chat (Managing Agent)"])


@router.post("", response_model=ChatResponse,
             summary="Send a message; the Managing Agent routes it to the Order or Support Agent")
async def chat(body: ChatRequest):
    return await chat_service.handle_message(body)


@router.get("/engine", summary="Which chat engine is active")
def engine():
    s = get_settings()
    return {"engine": "agents" if s.use_agents else "rules", "model": s.openai_model if s.use_agents else None}
