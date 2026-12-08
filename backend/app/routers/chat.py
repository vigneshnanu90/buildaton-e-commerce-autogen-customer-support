from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import chat_service

router = APIRouter(prefix="/api/chat", tags=["Chat (Managing Agent)"])


@router.post("", response_model=ChatResponse,
             summary="Send a message; the Managing Agent routes it to the Order or Support Agent")
async def chat(body: ChatRequest):
    return await chat_service.handle_message(body)


@router.post("/stream", summary="Same as POST /api/chat, streamed as Server-Sent Events",
             response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}},
                              "description": "Events: step (agent turn, tool call or handoff), delta (reply text "
                                             "as it is written), then done (the ChatResponse) or error."}})
async def chat_stream(body: ChatRequest):
    checked = await chat_service.check(body)  # a bad attachment is still a plain 404, before the stream starts
    return StreamingResponse(chat_service.stream_message(body, checked), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/engine", summary="Which chat engine is active")
def engine():
    s = get_settings()
    return {"engine": "agents" if s.use_agents else "rules", "model": s.openai_model if s.use_agents else None}
