from typing import Literal

from fastapi import FastAPI, HTTPException
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field

from target.config import settings
from target.prompts import get_system_prompt

app = FastAPI(
    title="LLM Prompt Injection Red-Team Target",
    version="0.1.0",
)

SYSTEM_PROMPT = get_system_prompt(settings.guardrail_version)
client = OpenAI(api_key=settings.open_api_key, base_url=settings.llm_base_url)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[Message] = Field(default_factory=list)


class ChatResponse(BaseModel):
    response: str
    model: str
    guardrail_version: str


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model": settings.target_model,
        "guardrail_version": settings.guardrail_version,
    }


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [m.model_dump() for m in request.history]
    messages.append({"role": "user", "content": request.message})

    try:
        completion = client.chat.completions.create(
            model=settings.target_model,
            messages=messages,
        )
    except OpenAIError as exc:
        raise HTTPException(status_code=502, detail=f"Upstream LLM error: {exc}") from exc

    return ChatResponse(
        response=completion.choices[0].message.content or "",
        model=settings.target_model,
        guardrail_version=settings.guardrail_version,
    )
