# backend/api/routers/chat.py
from typing import Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

# Import your Phase-4 pipeline
from services.chat_service import answer_query_pipeline

router = APIRouter()

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, description="User question")
    session_id: Optional[str] = Field(None, description="Optional session id")

class ChatResponse(BaseModel):
    answer: str

@router.post("", response_model=ChatResponse)
def chat(req: ChatRequest):
    try:
        # NOTE: Phase-4 pipeline already handles memory in-process.
        # If you later add Redis per session, you can use req.session_id.
        answer = answer_query_pipeline(req.question, interactive=False)
        return ChatResponse(answer=answer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
