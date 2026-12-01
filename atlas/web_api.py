"""Loopback-only HTTP API and React application host for Atlas."""

import argparse
import logging
import os
import shutil
import signal
import subprocess
import threading
import time
import webbrowser
from dataclasses import asdict, dataclass

import requests

from .app import configure_logging
from .chat import ChatEngine, PendingAction
from .config import PROJECT_ROOT, Settings
from .conversation_store import ConversationStore
from .fine_tuning import FineTuningDataset
from .session_memory import SessionMemory

LOGGER = logging.getLogger(__name__)
WEB_DIST = PROJECT_ROOT / "web" / "dist"


@dataclass(slots=True)
class WebSession:
    memory: SessionMemory
    lock: threading.RLock
    last_access: float
    pending: PendingAction | None = None


class SessionStore:
    def __init__(
        self,
        engine: ChatEngine,
        conversations: ConversationStore,
        *,
        maximum: int = 100,
    ) -> None:
        self.engine = engine
        self.conversations = conversations
        self.maximum = maximum
        self._sessions: dict[str, WebSession] = {}
        self._lock = threading.RLock()

    def _purge(self) -> None:
        cutoff = time.monotonic() - self.engine.settings.memory_ttl_seconds
        expired = [key for key, session in self._sessions.items() if session.last_access < cutoff]
        for key in expired:
            del self._sessions[key]

    def get(self, session_id: str | None) -> tuple[str, WebSession]:
        with self._lock:
            self._purge()
            if session_id and session_id in self._sessions:
                session = self._sessions[session_id]
                if len(session.memory) == 0:
                    self._hydrate(session.memory, self.conversations.get(session_id))
                session.last_access = time.monotonic()
                return session_id, session
            if len(self._sessions) >= self.maximum:
                oldest = min(self._sessions, key=lambda key: self._sessions[key].last_access)
                del self._sessions[oldest]
            conversation = self.conversations.get(session_id) if session_id else None
            if conversation is None:
                conversation = self.conversations.create()
            identifier = conversation["id"]
            session = WebSession(self.engine.new_memory(), threading.RLock(), time.monotonic())
            self._hydrate(session.memory, conversation)
            self._sessions[identifier] = session
            return identifier, session

    @staticmethod
    def _hydrate(memory: SessionMemory, conversation: dict | None) -> None:
        if conversation is None:
            return
        for message in conversation.get("messages", []):
            role = message.get("role")
            content = message.get("content")
            if role in {"user", "assistant"} and isinstance(content, str):
                memory.add(role, content)

    def clear(self, session_id: str) -> bool:
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session is not None:
            with session.lock:
                session.memory.clear()
                session.pending = None
        return self.conversations.delete(session_id) or session is not None


def _model_health(settings: Settings) -> bool:
    root = settings.llm_base_url.removesuffix("/v1").rstrip("/")
    try:
        return requests.get(f"{root}/health", timeout=2).status_code == 200
    except requests.RequestException:
        return False


def create_app(
    settings: Settings | None = None,
    engine: ChatEngine | None = None,
    shutdown_callback=None,
):
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.middleware.cors import CORSMiddleware
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles
        from pydantic import BaseModel, ConfigDict, Field
    except ImportError as error:
        raise RuntimeError("Installez Atlas avec l’extra 'web' pour utiliser l’interface React") from error

    active_settings = settings or Settings.from_env()
    active_engine = engine or ChatEngine(active_settings)
    conversations = ConversationStore(active_settings.conversations_dir)
    sessions = SessionStore(active_engine, conversations)
    fine_tuning = FineTuningDataset(conversations, active_settings.fine_tuning_dir)

    class ChatRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")
        message: str = Field(min_length=1, max_length=12_000)
        session_id: str | None = Field(default=None, max_length=128)
        domain: str = "auto"

    class ConfirmationRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")
        session_id: str = Field(min_length=1, max_length=128)
        approved: bool

    class ShutdownRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")
        confirm: bool

    class FeedbackRequest(BaseModel):
        model_config = ConfigDict(extra="forbid")
        message_id: str = Field(min_length=1, max_length=128)
        rating: str
        preferred_response: str = Field(default="", max_length=12_000)

    api = FastAPI(
        title="Atlas local chat API",
        version="0.6.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @api.get("/api/status")
    def status():
        profile = active_engine.profile
        return {
            "ready": _model_health(active_settings),
            "model_endpoint": active_settings.llm_base_url,
            "google_enabled": active_settings.google_enabled,
            "memory_ttl_seconds": active_settings.memory_ttl_seconds,
            "profile": {
                "display_name": profile.display_name,
                "preferred_language": profile.preferred_language,
                "response_style": profile.response_style,
                "technical_level": profile.technical_level,
                "math_level": profile.math_level,
                "programming_level": profile.programming_level,
            },
        }

    @api.post("/api/chat")
    def chat(request: ChatRequest):
        session_id, session = sessions.get(request.session_id)
        with session.lock:
            if session.pending is not None:
                raise HTTPException(
                    status_code=409,
                    detail="Confirmez ou annulez l’action en attente avant de continuer.",
                )
            try:
                result, pending = active_engine.chat(request.message, session.memory, request.domain)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error
            except RuntimeError as error:
                raise HTTPException(status_code=503, detail=str(error)) from error
            except Exception as error:
                LOGGER.exception("Web chat request failed")
                raise HTTPException(status_code=502, detail="Le modèle local n’a pas pu répondre.") from error
            session.pending = pending
            user_message, assistant_message = conversations.append_exchange(
                session_id,
                request.message,
                result.answer,
                result.domain,
            )
            return {
                "session_id": session_id,
                "user_message_id": user_message["id"],
                "assistant_message_id": assistant_message["id"],
                **asdict(result),
            }

    @api.post("/api/confirm")
    def confirm(request: ConfirmationRequest):
        session_id, session = sessions.get(request.session_id)
        if session_id != request.session_id:
            raise HTTPException(status_code=404, detail="Session inconnue ou expirée.")
        with session.lock:
            action = session.pending
            if action is None:
                raise HTTPException(status_code=409, detail="Aucune action n’attend de confirmation.")
            try:
                result = active_engine.confirm(action, request.approved, session.memory)
            except Exception as error:
                LOGGER.exception("Confirmed web tool request failed")
                raise HTTPException(status_code=502, detail="L’action confirmée a échoué.") from error
            finally:
                session.pending = None
            message = conversations.append_assistant(session_id, result.answer, result.domain)
            return {"session_id": session_id, "assistant_message_id": message["id"], **asdict(result)}

    @api.get("/api/conversations")
    def list_conversations():
        return {"conversations": conversations.list()}

    @api.post("/api/conversations")
    def create_conversation():
        conversation = conversations.create()
        return conversation

    @api.get("/api/conversations/{conversation_id}")
    def get_conversation(conversation_id: str):
        conversation = conversations.get(conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation introuvable.")
        return conversation

    @api.post("/api/conversations/{conversation_id}/feedback")
    def add_feedback(conversation_id: str, request: FeedbackRequest):
        try:
            message = conversations.feedback(
                conversation_id,
                request.message_id,
                request.rating,
                request.preferred_response,
            )
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except KeyError as error:
            raise HTTPException(status_code=404, detail="Conversation introuvable.") from error
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Réponse introuvable.") from error
        return {"saved": True, "feedback": message["feedback"]}

    @api.post("/api/fine-tuning/prepare")
    def prepare_fine_tuning():
        return fine_tuning.prepare()

    @api.delete("/api/sessions/{session_id}")
    def clear_session(session_id: str):
        sessions.clear(session_id)
        return {"cleared": True}

    @api.post("/api/shutdown")
    def shutdown(request: ShutdownRequest):
        if not request.confirm:
            raise HTTPException(status_code=422, detail="Une confirmation explicite est requise.")
        if shutdown_callback is None:
            raise HTTPException(status_code=503, detail="L’arrêt complet n’est pas disponible.")
        threading.Timer(0.25, shutdown_callback).start()
        return {"stopping": True}

    if WEB_DIST.is_dir():
        assets = WEB_DIST / "assets"
        if assets.is_dir():
            api.mount("/assets", StaticFiles(directory=assets), name="assets")

        @api.get("/{path:path}")
        def react_app(path: str):
            candidate = (WEB_DIST / path).resolve()
            if candidate.is_relative_to(WEB_DIST.resolve()) and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(WEB_DIST / "index.html")
    else:

        @api.get("/")
        def missing_frontend():
            return {
                "detail": "Interface React non construite. Exécutez npm install puis npm run build dans web/."
            }

    return api


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Atlas's local React chat application")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the application in the default browser")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    try:
        import uvicorn
    except ImportError:
        print("Installez Atlas avec python -m pip install -e '.[web]'")
        return 1
    settings = Settings.from_env()
    configure_logging(
        settings.log_dir,
        conversation_enabled=settings.conversation_logging,
        max_bytes=settings.log_max_bytes,
        retention_days=settings.log_retention_days,
    )
    if args.open:
        threading.Timer(0.8, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()

    def stop_runtime() -> None:
        for engine in ("podman", "docker"):
            if not shutil.which(engine):
                continue
            try:
                result = subprocess.run(
                    [engine, "stop", "--time", "5", "atlas-qwen-server"],
                    check=False,
                    capture_output=True,
                    timeout=10,
                )
                if result.returncode == 0:
                    break
            except (OSError, subprocess.SubprocessError):
                LOGGER.exception("Could not stop the Atlas model container with %s", engine)
        os.kill(os.getpid(), signal.SIGINT)

    uvicorn.run(
        create_app(settings, shutdown_callback=stop_runtime),
        host="127.0.0.1",
        port=args.port,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
