"""Atlas application orchestration."""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
import webbrowser
from datetime import date, datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .calendar_store import CalendarStore
from .config import Settings
from .fidelity import verify_rewrite
from .intents import Intent, is_explicit_confirmation, parse_command
from .llm import LocalModelClient
from .model_routing import KnowledgeDomain, route_query
from .runtime import DesktopConsole, SpeechRuntime, TerminalConsole, WakeWordDetector
from .services import EmailService, web_search, wikipedia_summary
from .session_memory import SessionMemory
from .tooling import ToolRegistry
from .user_profile import UserProfile
from .weather import WeatherService

LOGGER = logging.getLogger(__name__)
CONVERSATION = logging.getLogger("atlas.conversation")


class RedactionFilter(logging.Filter):
    PATTERNS = (
        (re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"), "[email-redacted]"),
        (re.compile(r"(?i)(bearer|token|password|api[_ -]?key)\s*[:=]?\s*[^\s,;]+"), r"\1 [redacted]"),
    )

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        for pattern, replacement in self.PATTERNS:
            message = pattern.sub(replacement, message)
        record.msg, record.args = message, ()
        return True


def _purge_old_rotated_logs(log_dir: Path, retention_days: int) -> None:
    cutoff = time.time() - retention_days * 86400
    for path in log_dir.glob("*.log.*"):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
        except OSError:
            LOGGER.warning("Could not inspect or remove old log %s", path)


def configure_logging(
    log_dir: Path,
    *,
    conversation_enabled: bool = False,
    max_bytes: int = 2_000_000,
    retention_days: int = 14,
) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    _purge_old_rotated_logs(log_dir, retention_days)
    redaction = RedactionFilter()
    app_handler = RotatingFileHandler(
        log_dir / "app.log",
        maxBytes=max_bytes,
        backupCount=5,
        encoding="utf-8",
    )
    app_handler.addFilter(redaction)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[app_handler],
        force=True,
    )
    CONVERSATION.handlers.clear()
    if conversation_enabled:
        handler = RotatingFileHandler(
            log_dir / "conversations.log",
            maxBytes=max_bytes,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s - %(message)s"))
        handler.addFilter(redaction)
        CONVERSATION.addHandler(handler)
    else:
        CONVERSATION.addHandler(logging.NullHandler())
    CONVERSATION.setLevel(logging.INFO)
    CONVERSATION.propagate = False


class AtlasApp:
    def __init__(self, settings: Settings, *, text_mode: bool = False):
        self.settings = settings
        self.text_mode = text_mode
        self.console = TerminalConsole() if text_mode else DesktopConsole()
        self.speech = SpeechRuntime(
            settings.whisper_model,
            settings.language,
            settings.recording_seconds,
            settings.wav_dir,
            vad_enabled=settings.vad_enabled,
            vad_silence_seconds=settings.vad_silence_seconds,
            vad_threshold=settings.vad_threshold,
            tts_enabled=settings.tts_enabled and not text_mode,
        )
        self.console.set_stop_callback(self.speech.stop_speaking)
        self.calendar = CalendarStore(settings.calendar_path)
        google = None
        if settings.google_enabled:
            from .google_workspace import GoogleWorkspace

            google = GoogleWorkspace(settings.google_credentials_path, settings.google_token_path)
        self.tools = ToolRegistry(google)
        self.user_profile = UserProfile.load(settings.user_profile_path)
        self.memory = SessionMemory(
            settings.memory_turns,
            settings.memory_ttl_seconds,
            settings.memory_max_characters,
        )
        self.model = None
        if settings.llm_enabled:
            self.model = LocalModelClient(
                settings.llm_base_url,
                settings.llm_model,
                settings.system_prompt_path,
                settings.llm_timeout,
                settings.llm_max_tokens,
                settings.llm_allow_remote,
            )

    def say(self, text: str) -> None:
        CONVERSATION.info("Assistant: %s", text)
        self.console.append(f"Assistant: {text}")
        self.speech.speak(text, on_poll=self.console.pump)

    def listen(self) -> str | None:
        text = self.speech.listen()
        if text:
            CONVERSATION.info("User: %s", text)
            self.console.append(f"User: {text}")
        return text

    def ask(self, prompt: str) -> str | None:
        self.say(prompt)
        return self.listen()

    def _calendar_command(self) -> None:
        prompt = "Would you like today, tomorrow, this week, or to add an event?"
        command = (self.ask(prompt) or "").casefold()
        today = date.today()
        if "today" in command:
            events = self.calendar.events_on(today)
            label = "today"
        elif "tomorrow" in command:
            events = self.calendar.events_on(today + timedelta(days=1))
            label = "tomorrow"
        elif "week" in command:
            events = self.calendar.events_between(today, today + timedelta(days=7))
            label = "the next seven days"
        elif "add" in command:
            name = self.ask("What is the event name?")
            start_text = self.ask("When does it start? Use year-month-day hour:minute.")
            end_text = self.ask("When does it end? Use year-month-day hour:minute.")
            if not all((name, start_text, end_text)):
                self.say("The event was cancelled because some information was missing.")
                return
            try:
                start = datetime.strptime(start_text, "%Y-%m-%d %H:%M")
                end = datetime.strptime(end_text, "%Y-%m-%d %H:%M")
                confirmation = self.ask(f"Add {name} from {start_text} to {end_text}? Say yes to confirm.")
                if is_explicit_confirmation(confirmation):
                    self.calendar.add(name, start, end)
                    self.say("The event has been added.")
                else:
                    self.say("The event was cancelled.")
            except ValueError as error:
                self.say(f"I could not add the event: {error}")
            return
        else:
            self.say("I could not understand the calendar command.")
            return

        if not events:
            self.say(f"There are no events for {label}.")
            return
        self.console.append(f"Events for {label}:")
        for event in events:
            self.console.append(f"- {event.begin} to {event.end}: {event.name}")
        self.say(f"I listed {len(events)} event or events for {label}.")

    def _email_command(self) -> None:
        if not self.settings.email_sender or not self.settings.email_password:
            self.say("Email is not configured. Set the Atlas email environment variables first.")
            return
        name = self.ask("Who should receive the email?")
        if not name:
            self.say("Email cancelled.")
            return
        service = EmailService(
            sender=self.settings.email_sender,
            password=self.settings.email_password,
            contacts_path=self.settings.contacts_path,
            host=self.settings.smtp_host,
            port=self.settings.smtp_port,
        )
        recipient = service.resolve_recipient(name)
        if not recipient:
            self.say(f"I do not have a contact named {name}.")
            return
        subject = self.ask("What is the subject?")
        body = self.ask("What should the message say?")
        if not subject or not body:
            self.say("Email cancelled because the subject or message was missing.")
            return
        confirmation = self.ask(f"Send the email to {name} with subject {subject}? Say yes to confirm.")
        if not is_explicit_confirmation(confirmation):
            self.say("Email cancelled.")
            return
        service.send(recipient, subject, body)
        self.say("Email sent successfully.")

    def _web_search(self, query: str) -> None:
        query = query or self.ask("What would you like me to search for?") or ""
        if not query:
            self.say("Search cancelled.")
            return
        results = web_search(query)
        if not results:
            self.say("I could not find any results.")
            return
        self.console.append(f"Search results for {query}:")
        for index, result in enumerate(results, 1):
            self.console.append(f"{index}. {result.title}\n{result.snippet}\n{result.url}\n")
        self.say(f"The first result is {results[0].title}. {results[0].snippet}")
        choice = self.ask("Say open to open the first result, or nothing to continue.")
        if choice and "open" in choice.casefold():
            webbrowser.open(results[0].url)

    def _wikipedia_search(self, query: str) -> None:
        query = query or self.ask("What should I look up on Wikipedia?") or ""
        if not query:
            self.say("Search cancelled.")
            return
        summary = wikipedia_summary(query, self.settings.language)
        self.say(summary or "I could not find that topic on Wikipedia.")

    def _adapt_model_answer(self, answer: str, domain: KnowledgeDomain) -> str:
        if (
            self.model is None
            or not self.settings.llm_profile_rendering
            or domain is not KnowledgeDomain.GENERAL
            or "```" in answer
        ):
            return answer
        try:
            adapted = self.model.adapt_response(
                answer,
                self.user_profile,
                self.settings.llm_profile_model,
            )
            fidelity = verify_rewrite(answer, adapted)
            if not fidelity.accepted:
                LOGGER.warning("Rejected profile rewrite: %s", fidelity.reason)
                return answer
            return adapted
        except Exception:
            LOGGER.exception("The profile model could not adapt the response")
            return answer

    def _model_command(self, text: str, *, force_general: bool = False) -> None:
        if self.model is None:
            self.say("Sorry, I do not understand that command and the local model is disabled.")
            return
        routing = route_query(text, self.settings.routing_min_confidence)
        domain = KnowledgeDomain.GENERAL if force_general else routing.domain
        query = text if force_general else routing.query
        self.console.append(f"Model route: {domain.value} ({routing.confidence:.0%}, {routing.reason})")
        model = {
            KnowledgeDomain.GENERAL: self.settings.llm_model,
            KnowledgeDomain.CODE: self.settings.llm_code_model,
            KnowledgeDomain.MATH: self.settings.llm_math_model,
        }[domain]
        catalog = self.tools.catalog() if domain is KnowledgeDomain.GENERAL else []
        decision = self.model.decide(
            query,
            catalog,
            model=model,
            profile=self.user_profile,
            history=self.memory.messages() if self.settings.memory_enabled else None,
            specialty=domain.value,
        )
        if self.settings.memory_enabled:
            self.memory.add("user", query)
        if decision.kind == "answer":
            answer = self._adapt_model_answer(decision.message, domain)
            if self.settings.memory_enabled:
                self.memory.add("assistant", answer)
            self.say(answer)
            return

        tool = self.tools.get(decision.tool or "")
        arguments = tool.validate(decision.arguments or {})
        self.console.append(
            "Proposed tool call:\n"
            + json.dumps({"tool": tool.name, "arguments": arguments}, ensure_ascii=False, indent=2)
        )
        if tool.mutating:
            confirmation = self.ask(f"{decision.message} This will modify Google data. Say yes to confirm.")
            if not is_explicit_confirmation(confirmation):
                self.say("The Google change was cancelled.")
                return
        result = self.tools.execute(tool.name, arguments)
        self.console.append("Tool result:\n" + json.dumps(result, ensure_ascii=False, default=str, indent=2))
        try:
            summary = self.model.summarize_tool_result(
                text,
                decision,
                result,
                catalog,
                profile=self.user_profile,
                model=self.settings.llm_model,
            )
        except Exception:
            LOGGER.exception("The model could not summarize a successful tool result")
            summary = "The requested tool completed successfully. The result is shown on screen."
        answer = self._adapt_model_answer(summary, KnowledgeDomain.GENERAL)
        if self.settings.memory_enabled:
            self.memory.add("assistant", answer)
        self.say(answer)

    def handle(self, text: str) -> bool:
        command = parse_command(text)
        try:
            if command.intent is Intent.SHUTDOWN:
                self.say("Goodbye!")
                return False
            if command.intent is Intent.CLEAR_MEMORY:
                self.memory.clear()
                self.say("La mémoire de cette session a été effacée.")
                return True
            if command.intent is Intent.STOP_SPEAKING:
                self.speech.stop_speaking()
                return True
            google_hint = any(
                word in text.casefold() for word in ("google", "drive", "sheet", "spreadsheet", "contacts")
            )
            if google_hint and self.settings.google_enabled:
                self._model_command(text, force_general=True)
            elif command.intent is Intent.CALENDAR:
                self._calendar_command()
            elif command.intent is Intent.EMAIL:
                self._email_command()
            elif command.intent is Intent.WEB_SEARCH:
                self._web_search(command.query)
            elif command.intent is Intent.WIKIPEDIA_SEARCH:
                self._wikipedia_search(command.query)
            elif command.intent is Intent.WEATHER:
                if not self.settings.weather_api_key:
                    self.say("Weather is not configured. Set ATLAS_WEATHER_API_KEY first.")
                else:
                    service = WeatherService(
                        self.settings.weather_api_key,
                        self.settings.city,
                        self.settings.ipinfo_token,
                    )
                    self.say(service.current_summary())
            elif command.intent is Intent.TIME:
                self.say(f"It is {datetime.now().strftime('%I:%M %p')}.")
            elif command.intent is Intent.DATE:
                self.say(f"Today is {datetime.now().strftime('%A %d %B %Y')}.")
            elif command.intent is Intent.GREETING:
                self.say("Hello! How can I help you?")
            elif command.intent is Intent.THANKS:
                self.say("You're welcome!")
            elif command.intent is Intent.STATUS:
                self.say(f"I'm ready to help. Session memory contains {len(self.memory)} messages.")
            elif command.intent is Intent.IDENTITY:
                self.say("I am Atlas, your local desktop assistant.")
            elif command.intent is Intent.CAPABILITIES:
                self.say(
                    "I can manage a local calendar, search, report weather, tell the time, "
                    "send confirmed emails, and use a local language model."
                )
            elif command.intent is Intent.NOTHING:
                self.say("All right.")
            else:
                self._model_command(text)
        except Exception:
            LOGGER.exception("Command failed")
            self.say("The command could not be completed. Check the application log for details.")
        return True

    def run(self) -> None:
        key = self.settings.porcupine_access_key
        if not key:
            raise RuntimeError("ATLAS_PORCUPINE_ACCESS_KEY is required")
        if not self.settings.porcupine_keyword_path.exists():
            raise RuntimeError(f"Wake-word model not found: {self.settings.porcupine_keyword_path}")
        detector = WakeWordDetector(key, self.settings.porcupine_keyword_path)
        self.speech.play_sound("wake.wav")
        while not self.console.closed:
            queued = self.console.pop_input()
            if queued:
                if not self.handle(queued):
                    break
                continue

            def poll() -> bool:
                return self.console.pump() and not self.console.has_input()

            if detector.wait(on_poll=poll):
                command = self.ask("How can I assist you?")
                if command and not self.handle(command):
                    break
        self.console.close()

    def run_text(self) -> None:
        self.console.append("Atlas text mode. Type /quit to exit or /code, /math, /general to route.")
        while True:
            try:
                command = input("> ").strip()
            except EOFError:
                break
            if command and not self.handle(command):
                break
        self.console.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Atlas local assistant")
    parser.add_argument("--text", action="store_true", help="Use terminal input without audio or Tk")
    args = parser.parse_args(argv)
    try:
        settings = Settings.from_env()
        configure_logging(
            settings.log_dir,
            conversation_enabled=settings.conversation_logging,
            max_bytes=settings.log_max_bytes,
            retention_days=settings.log_retention_days,
        )
        text_mode = args.text or settings.input_mode == "text"
        if settings.input_mode == "auto" and not settings.porcupine_access_key:
            text_mode = True
        app = AtlasApp(settings, text_mode=text_mode)
        app.run_text() if text_mode else app.run()
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        logging.exception("Atlas could not start")
        print(f"Atlas could not start: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
