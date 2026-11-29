"""Environment-backed application configuration."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else default


@dataclass(frozen=True, slots=True)
class Settings:
    project_root: Path
    whisper_model: str
    language: str
    recording_seconds: float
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
    system_prompt_path: Path
    user_profile_path: Path
    google_enabled: bool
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
    def from_env(cls, project_root: Path = PROJECT_ROOT) -> "Settings":
        seconds = float(_env("ATLAS_RECORDING_SECONDS", "5") or "5")
        if seconds <= 0 or seconds > 60:
            raise ValueError("ATLAS_RECORDING_SECONDS must be between 0 and 60")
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
        llm_max_tokens = int(_env("ATLAS_LLM_MAX_TOKENS", "512") or "512")
        if not 32 <= llm_max_tokens <= 4096:
            raise ValueError("ATLAS_LLM_MAX_TOKENS must be between 32 and 4096")

        return cls(
            project_root=project_root,
            whisper_model=_env("ATLAS_WHISPER_MODEL", "small") or "small",
            language=_env("ATLAS_LANGUAGE", "en") or "en",
            recording_seconds=seconds,
            porcupine_access_key=_env("ATLAS_PORCUPINE_ACCESS_KEY"),
            porcupine_keyword_path=keyword,
            email_sender=_env("ATLAS_EMAIL_SENDER"),
            email_password=_env("ATLAS_EMAIL_PASSWORD"),
            smtp_host=_env("ATLAS_SMTP_HOST", "smtp.gmail.com") or "smtp.gmail.com",
            smtp_port=port,
            city=_env("ATLAS_CITY"),
            ipinfo_token=_env("ATLAS_IPINFO_TOKEN"),
            weather_api_key=_env("ATLAS_WEATHER_API_KEY"),
            llm_enabled=_env("ATLAS_LLM_ENABLED", "true").casefold() in {"1", "true", "yes", "on"},
            llm_base_url=_env("ATLAS_LLM_BASE_URL", "http://127.0.0.1:8080/v1")
            or "http://127.0.0.1:8080/v1",
            llm_model=_env("ATLAS_LLM_MODEL", "atlas-general") or "atlas-general",
            llm_code_model=_env("ATLAS_LLM_CODE_MODEL", "atlas-code") or "atlas-code",
            llm_math_model=_env("ATLAS_LLM_MATH_MODEL", "atlas-math") or "atlas-math",
            llm_profile_model=_env("ATLAS_LLM_PROFILE_MODEL", "atlas-profile") or "atlas-profile",
            llm_profile_rendering=_env("ATLAS_LLM_PROFILE_RENDERING", "true").casefold()
            in {"1", "true", "yes", "on"},
            llm_timeout=llm_timeout,
            llm_max_tokens=llm_max_tokens,
            llm_allow_remote=_env("ATLAS_LLM_ALLOW_REMOTE", "false").casefold()
            in {"1", "true", "yes", "on"},
            system_prompt_path=prompt_path,
            user_profile_path=user_profile_path,
            google_enabled=_env("ATLAS_GOOGLE_ENABLED", "false").casefold()
            in {"1", "true", "yes", "on"},
            google_credentials_path=google_credentials,
            google_token_path=google_token,
        )
