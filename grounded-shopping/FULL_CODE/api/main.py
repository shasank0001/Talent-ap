"""HTTP API for the web chat. Business logic lives in `shopping`; this module only adapts it."""

import logging
import os
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from shopping.config import Settings
from shopping.dialogue import Dialogue
from shopping.engine import ShoppingAssistant
from shopping.llm import LocalModel
from shopping.presentation import ChatService, browse_catalogue
from shopping.responder import Responder
from shopping.schema import Adjustment

LOG = logging.getLogger(__name__)
WEB_DIST = Path(__file__).resolve().parents[1] / "web" / "dist"
CONVERSATION_ID = r"^[A-Za-z0-9_-]{8,64}$"
DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


class ChatRequest(BaseModel):
    conversation_id: str = Field(pattern=CONVERSATION_ID)
    message: str = Field(min_length=1, max_length=500)
    natural: bool = True
    # A product picked from a clarification's options; resolved exactly, not re-parsed.
    product_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,40}$")
    # A refinement tapped from a suggestion (add or drop one requirement), applied exactly.
    adjust: Adjustment | None = None


class ResetRequest(BaseModel):
    conversation_id: str = Field(pattern=CONVERSATION_ID)


def build_service(settings: Settings) -> ChatService:
    model = LocalModel(settings)
    assistant = ShoppingAssistant(settings, model)
    dialogue = Dialogue(model, assistant.catalogue)
    return ChatService(assistant, Responder(assistant.catalogue, model), dialogue)


def create_app(service: ChatService | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    chat = service or build_service(settings)
    app = FastAPI(title="Saffron grounded shopping assistant", docs_url="/api/docs")
    origins = os.getenv("R3_CORS_ORIGINS", DEFAULT_ORIGINS).split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in origins if o.strip()],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/api/health")
    def health() -> dict:
        try:
            response = requests.get(settings.base_url.rstrip("/") + "/models", timeout=3)
            model_ready = response.ok
        except requests.RequestException:
            model_ready = False
        return {
            "status": "ok",
            "model_ready": model_ready,
            "products": len(chat.assistant.catalogue.rows),
            "policy_sections": len(chat.assistant.policy_sections),
        }

    @app.get("/api/products")
    def products(
        q: str = Query("", max_length=80),
        category: str = Query("", max_length=60),
        offset: int = Query(0, ge=0),
        limit: int = Query(40, ge=1, le=100),
    ) -> dict:
        rows = chat.assistant.catalogue.rows
        return browse_catalogue(rows, q.strip(), category, offset, limit)

    @app.post("/api/chat")
    def chat_turn(request: ChatRequest) -> dict:
        try:
            return chat.reply(
                request.conversation_id,
                request.message.strip(),
                request.natural,
                request.product_id,
                request.adjust,
            )
        except ValueError as exc:
            # The verifier refused an unsupported claim; never send it to the shopper.
            LOG.exception("Verification failed for a chat turn")
            raise HTTPException(status_code=500, detail="Answer verification failed") from exc

    @app.post("/api/reset")
    def reset(request: ResetRequest) -> dict:
        chat.reset(request.conversation_id)
        return {"status": "reset"}

    if WEB_DIST.exists():
        app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
    return app
