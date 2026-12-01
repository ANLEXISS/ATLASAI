"""Environment-backed application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else default


def _enabled(name: str, default: str = "false") -> bool:
    return (_env(name, default) or default).casefold() in {"1", "true", "yes", "on"}


def _secret(name: str) -> str | None:
    value = _env(name)
    if value or not _enabled("ATLAS_KEYRING_ENABLED"):
        return value
    try:
        import keyring
    except ImportError as error:
        raise RuntimeError("Install Atlas with the 'keyring' extra to use the system keyring") from error
    service = _env("ATLAS_KEYRING_SERVICE", "atlas-local-assistant") or "atlas-local-assistant"
    return keyring.get_password(service, name)


@dataclass(frozen=True, slots=True)
class Settings:
    project_root: Path
    whisper_model: str
    language: str
    input_mode: str
    recording_seconds: float
    vad_enabled: bool
    vad_silence_seconds: float
    vad_threshold: int
    tts_enabled: bool
    porcupine_access_key: str | None
    porcupine_keyword_path: Path
    email_sender: str | None
    email_password: str | None
    smtp_host: str
    smtp_port: int
    city: str | None
    ipinfo_token: str | None
    weather_api_key: str | None
    llm_enabled: bool
    llm_base_url: str
    llm_model: str
    llm_code_model: str
    llm_math_model: str
    llm_profile_model: str
    llm_profile_rendering: bool
    llm_timeout: float
    llm_max_tokens: int
    llm_allow_remote: bool
    routing_min_confidence: float
    system_prompt_path: Path
    user_profile_path: Path
    conversations_dir: Path
    fine_tuning_dir: Path
    memory_enabled: bool
    memory_turns: int
    memory_ttl_seconds: int
    memory_max_characters: int
    conversation_logging: bool
    log_retention_days: int
    log_max_bytes: int
    google_enabled: bool
    wikipedia_enabled: bool
    google_credentials_path: Path
    google_token_path: Path

    @property
    def contacts_path(self) -> Path:
        return self.project_root / "bin" / "contacts.json"

    @property
    def calendar_path(self) -> Path:
        return self.project_root / "bin" / "calendar.ics"

    @property
    def log_dir(self) -> Path:
        return self.project_root / "log"

    @property
    def wav_dir(self) -> Path:
        return self.project_root / "wav"

    @classmethod
    def from_env(cls, project_root: Path = PROJECT_ROOT) -> Settings:
        seconds = float(_env("ATLAS_RECORDING_SECONDS", "12") or "12")
        if seconds <= 0 or seconds > 60:
            raise ValueError("ATLAS_RECORDING_SECONDS must be between 0 and 60")
        silence_seconds = float(_env("ATLAS_VAD_SILENCE_SECONDS", "0.8") or "0.8")
        if not 0.2 <= silence_seconds <= 5:
            raise ValueError("ATLAS_VAD_SILENCE_SECONDS must be between 0.2 and 5")
        vad_threshold = int(_env("ATLAS_VAD_THRESHOLD", "450") or "450")
        if not 1 <= vad_threshold <= 32767:
            raise ValueError("ATLAS_VAD_THRESHOLD must be between 1 and 32767")
        input_mode = (_env("ATLAS_INPUT_MODE", "auto") or "auto").casefold()
        if input_mode not in {"auto", "voice", "text"}:
            raise ValueError("ATLAS_INPUT_MODE must be auto, voice, or text")
        port = int(_env("ATLAS_SMTP_PORT", "465") or "465")
        if not 1 <= port <= 65535:
            raise ValueError("ATLAS_SMTP_PORT must be a valid TCP port")

        keyword = Path(_env("ATLAS_PORCUPINE_KEYWORD_PATH", "bin/atlas.ppn") or "bin/atlas.ppn")
        if not keyword.is_absolute():
            keyword = project_root / keyword

        prompt_path = Path(
            _env("ATLAS_SYSTEM_PROMPT", "atlas/prompts/system.md") or "atlas/prompts/system.md"
        )
        if not prompt_path.is_absolute():
            prompt_path = project_root / prompt_path

        user_profile_path = Path(
            _env("ATLAS_USER_PROFILE", "config/user-profile.json") or "config/user-profile.json"
        )
        if not user_profile_path.is_absolute():
            user_profile_path = project_root / user_profile_path

        conversations_dir = Path(
            _env("ATLAS_CONVERSATIONS_DIR", "data/conversations") or "data/conversations"
        )
        if not conversations_dir.is_absolute():
            conversations_dir = project_root / conversations_dir
        fine_tuning_dir = Path(_env("ATLAS_FINE_TUNING_DIR", "data/fine-tuning") or "data/fine-tuning")
        if not fine_tuning_dir.is_absolute():
            fine_tuning_dir = project_root / fine_tuning_dir

        google_credentials = Path(
            _env("ATLAS_GOOGLE_CREDENTIALS", "config/google-client-secret.json")
            or "config/google-client-secret.json"
        )
        if not google_credentials.is_absolute():
            google_credentials = project_root / google_credentials
        google_token = Path(
            _env("ATLAS_GOOGLE_TOKEN", "config/google-token.json") or "config/google-token.json"
        )
        if not google_token.is_absolute():
            google_token = project_root / google_token

        llm_timeout = float(_env("ATLAS_LLM_TIMEOUT", "90") or "90")
        if not 1 <= llm_timeout <= 600:
            raise ValueError("ATLAS_LLM_TIMEOUT must be between 1 and 600 seconds")
        llm_max_tokens = int(_env("ATLAS_LLM_MAX_TOKENS", "768") or "768")
        if not 32 <= llm_max_tokens <= 4096:
            raise ValueError("ATLAS_LLM_MAX_TOKENS must be between 32 and 4096")
        routing_confidence = float(_env("ATLAS_ROUTING_MIN_CONFIDENCE", "0.55") or "0.55")
        if not 0 <= routing_confidence <= 1:
            raise ValueError("ATLAS_ROUTING_MIN_CONFIDENCE must be between 0 and 1")
        memory_turns = int(_env("ATLAS_MEMORY_TURNS", "8") or "8")
        memory_ttl = int(_env("ATLAS_MEMORY_TTL_SECONDS", "1800") or "1800")
        memory_characters = int(_env("ATLAS_MEMORY_MAX_CHARACTERS", "12000") or "12000")
        if not 1 <= memory_turns <= 50 or not 60 <= memory_ttl <= 86400:
            raise ValueError("Atlas memory turn or TTL bounds are invalid")
        if not 500 <= memory_characters <= 100_000:
            raise ValueError("ATLAS_MEMORY_MAX_CHARACTERS must be between 500 and 100000")
        retention_days = int(_env("ATLAS_LOG_RETENTION_DAYS", "14") or "14")
        log_max_bytes = int(_env("ATLAS_LOG_MAX_BYTES", "2000000") or "2000000")
        if not 1 <= retention_days <= 365 or not 10_000 <= log_max_bytes <= 100_000_000:
            raise ValueError("Atlas log retention settings are invalid")

        return cls(
            project_root=project_root,
            whisper_model=_env("ATLAS_WHISPER_MODEL", "small") or "small",
            language=_env("ATLAS_LANGUAGE", "en") or "en",
            input_mode=input_mode,
            recording_seconds=seconds,
            vad_enabled=_enabled("ATLAS_VAD_ENABLED", "true"),
            vad_silence_seconds=silence_seconds,
            vad_threshold=vad_threshold,
            tts_enabled=_enabled("ATLAS_TTS_ENABLED", "true"),
            porcupine_access_key=_secret("ATLAS_PORCUPINE_ACCESS_KEY"),
            porcupine_keyword_path=keyword,
            email_sender=_env("ATLAS_EMAIL_SENDER"),
            email_password=_secret("ATLAS_EMAIL_PASSWORD"),
            smtp_host=_env("ATLAS_SMTP_HOST", "smtp.gmail.com") or "smtp.gmail.com",
            smtp_port=port,
            city=_env("ATLAS_CITY"),
            ipinfo_token=_secret("ATLAS_IPINFO_TOKEN"),
            weather_api_key=_secret("ATLAS_WEATHER_API_KEY"),
            llm_enabled=_enabled("ATLAS_LLM_ENABLED", "true"),
            llm_base_url=_env("ATLAS_LLM_BASE_URL", "http://127.0.0.1:8080/v1") or "http://127.0.0.1:8080/v1",
            llm_model=_env("ATLAS_LLM_MODEL", "atlas-general") or "atlas-general",
            llm_code_model=_env("ATLAS_LLM_CODE_MODEL", "atlas-code") or "atlas-code",
            llm_math_model=_env("ATLAS_LLM_MATH_MODEL", "atlas-general") or "atlas-general",
            llm_profile_model=_env("ATLAS_LLM_PROFILE_MODEL", "atlas-profile") or "atlas-profile",
            llm_profile_rendering=_enabled("ATLAS_LLM_PROFILE_RENDERING", "true"),
            llm_timeout=llm_timeout,
            llm_max_tokens=llm_max_tokens,
            llm_allow_remote=_enabled("ATLAS_LLM_ALLOW_REMOTE"),
            routing_min_confidence=routing_confidence,
            system_prompt_path=prompt_path,
            user_profile_path=user_profile_path,
            conversations_dir=conversations_dir,
            fine_tuning_dir=fine_tuning_dir,
            memory_enabled=_enabled("ATLAS_MEMORY_ENABLED", "true"),
            memory_turns=memory_turns,
            memory_ttl_seconds=memory_ttl,
            memory_max_characters=memory_characters,
            conversation_logging=_enabled("ATLAS_LOG_CONVERSATIONS", "false"),
            log_retention_days=retention_days,
            log_max_bytes=log_max_bytes,
            google_enabled=_enabled("ATLAS_GOOGLE_ENABLED"),
            wikipedia_enabled=_enabled("ATLAS_WIKIPEDIA_ENABLED", "true"),
            google_credentials_path=google_credentials,
            google_token_path=google_token,
        )
