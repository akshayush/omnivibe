from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field

try:  # Works when served as ``backend.main:app`` (Docker/production).
    from backend import llm
except ImportError:  # Works when served as ``main:app`` from the backend/ dir (local dev).
    import llm  # type: ignore[no-redef]

app = FastAPI(title="ForgeWithAI API")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/message")
def message() -> dict[str, str]:
    return {"message": "Welcome to your AI education platform."}


class ContactRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    message: str = Field(min_length=10, max_length=2_000)


@app.post("/api/contact", status_code=202)
def contact(request: ContactRequest) -> dict[str, str]:
    """Accept a validated inquiry; connect this to a CRM or email provider in production."""
    _ = request
    return {"message": "Thanks — your inquiry has been received."}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4_000)


@app.get("/api/chat/status")
def chat_status() -> dict[str, object]:
    """Report whether the assistant is configured and which model it will use."""
    return {"configured": llm.is_configured(), "model": llm.get_model()}


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict[str, str]:
    """Answer a single question using the configured OpenRouter model."""
    try:
        reply = llm.complete_chat(request.message)
    except llm.LLMConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except llm.LLMUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"reply": reply, "model": llm.get_model()}


frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if frontend_dist.exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{path_name:path}")
    def spa_fallback(path_name: str) -> FileResponse:
        _ = path_name
        return FileResponse(frontend_dist / "index.html")
