"""Hardware-facing runtime objects, imported lazily by the application."""

from __future__ import annotations

import contextlib
import logging
import math
import queue
import tempfile
import threading
import wave
from pathlib import Path

LOGGER = logging.getLogger(__name__)


class DesktopConsole:
    def __init__(self) -> None:
        import tkinter as tk
        from tkinter import scrolledtext

        self._tk = tk
        self.root = tk.Tk()
        self.root.title("Atlas Assistant")
        tk.Label(self.root, text="Say the wake phrase to activate Atlas.").pack(padx=10, pady=10)
        self.text_area = scrolledtext.ScrolledText(self.root, wrap=tk.WORD)
        self.text_area.pack(padx=10, pady=10, expand=True, fill="both")
        controls = tk.Frame(self.root)
        controls.pack(fill="x", padx=10, pady=(0, 10))
        self.entry = tk.Entry(controls)
        self.entry.pack(side="left", expand=True, fill="x")
        self.entry.bind("<Return>", lambda _event: self._submit())
        tk.Button(controls, text="Send", command=self._submit).pack(side="left", padx=(6, 0))
        self.stop_button = tk.Button(controls, text="Stop speaking", state="disabled")
        self.stop_button.pack(side="left", padx=(6, 0))
        self._inputs: queue.Queue[str] = queue.Queue()
        self._closed = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.pump()

    @property
    def closed(self) -> bool:
        return self._closed

    def append(self, text: str) -> None:
        if not self._closed:
            self.text_area.insert(self._tk.END, text + "\n")
            self.text_area.yview(self._tk.END)
            self.pump()

    def _submit(self) -> None:
        value = self.entry.get().strip()
        if value:
            self._inputs.put(value)
            self.entry.delete(0, self._tk.END)

    def pop_input(self) -> str | None:
        try:
            return self._inputs.get_nowait()
        except queue.Empty:
            return None

    def has_input(self) -> bool:
        return not self._inputs.empty()

    def set_stop_callback(self, callback) -> None:
        self.stop_button.configure(command=callback, state="normal")

    def pump(self) -> bool:
        if self._closed:
            return False
        try:
            self.root.update_idletasks()
            self.root.update()
        except self._tk.TclError:
            self._closed = True
        return not self._closed

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(self._tk.TclError):
            self.root.destroy()


class TerminalConsole:
    """Minimal console for keyboard-only and headless use."""

    closed = False

    def append(self, text: str) -> None:
        print(text)

    def pump(self) -> bool:
        return True

    def pop_input(self) -> str | None:
        return None

    def has_input(self) -> bool:
        return False

    def set_stop_callback(self, _callback) -> None:
        return None

    def close(self) -> None:
        self.closed = True


class VoiceActivityTracker:
    """Stop after speech followed by a bounded silence interval."""

    def __init__(self, threshold: int, silence_frames: int, minimum_frames: int):
        self.threshold = threshold
        self.silence_frames = silence_frames
        self.minimum_frames = minimum_frames
        self.frames = 0
        self.trailing_silence = 0
        self.heard_speech = False

    def update(self, rms: float) -> bool:
        self.frames += 1
        if rms >= self.threshold:
            self.heard_speech = True
            self.trailing_silence = 0
        elif self.heard_speech:
            self.trailing_silence += 1
        return (
            self.heard_speech
            and self.frames >= self.minimum_frames
            and self.trailing_silence >= self.silence_frames
        )


class SpeechRuntime:
    def __init__(
        self,
        model_name: str,
        language: str,
        recording_seconds: float,
        wav_dir: Path,
        *,
        vad_enabled: bool = True,
        vad_silence_seconds: float = 0.8,
        vad_threshold: int = 450,
        tts_enabled: bool = True,
    ):
        self.model_name = model_name
        self.language = language
        self.recording_seconds = recording_seconds
        self.wav_dir = wav_dir
        self.vad_enabled = vad_enabled
        self.vad_silence_seconds = vad_silence_seconds
        self.vad_threshold = vad_threshold
        self.tts_enabled = tts_enabled
        self._model = None
        self._tts = None
        self._speech_thread: threading.Thread | None = None

    def _speech_model(self):
        if self._model is None:
            import whisper

            LOGGER.info("Loading Whisper model %s", self.model_name)
            self._model = whisper.load_model(self.model_name)
        return self._model

    def _tts_engine(self):
        if self._tts is None:
            import pyttsx3

            self._tts = pyttsx3.init()
            self._tts.setProperty("rate", 200)
            self._tts.setProperty("volume", 1.0)
            voices = self._tts.getProperty("voices")
            if voices:
                self._tts.setProperty("voice", voices[min(1, len(voices) - 1)].id)
        return self._tts

    def speak(self, text: str, on_poll=None) -> None:
        if not self.tts_enabled:
            return
        self.stop_speaking()

        def worker() -> None:
            engine = self._tts_engine()
            engine.say(text)
            engine.runAndWait()

        self._speech_thread = threading.Thread(target=worker, name="atlas-tts", daemon=True)
        self._speech_thread.start()
        while self._speech_thread.is_alive():
            self._speech_thread.join(0.05)
            if on_poll is not None and on_poll() is False:
                self.stop_speaking()
                break

    def stop_speaking(self) -> None:
        if self._tts is not None and self._speech_thread is not None and self._speech_thread.is_alive():
            self._tts.stop()

    def play_sound(self, name: str) -> None:
        import pyaudio

        audio = pyaudio.PyAudio()
        stream = None
        try:
            with wave.open(str(self.wav_dir / name), "rb") as sound:
                stream = audio.open(
                    format=audio.get_format_from_width(sound.getsampwidth()),
                    channels=sound.getnchannels(),
                    rate=sound.getframerate(),
                    output=True,
                )
                while data := sound.readframes(1024):
                    stream.write(data)
        finally:
            if stream is not None:
                stream.stop_stream()
                stream.close()
            audio.terminate()

    def listen(self) -> str | None:
        import pyaudio

        self.play_sound("start.wav")
        audio = pyaudio.PyAudio()
        stream = None
        sample_format = pyaudio.paInt16
        frames: list[bytes] = []
        try:
            stream = audio.open(
                format=sample_format,
                channels=1,
                rate=16000,
                input=True,
                frames_per_buffer=1024,
            )
            frame_count = math.ceil(16000 / 1024 * self.recording_seconds)
            tracker = VoiceActivityTracker(
                self.vad_threshold,
                math.ceil(self.vad_silence_seconds * 16000 / 1024),
                math.ceil(0.5 * 16000 / 1024),
            )
            for _ in range(frame_count):
                frame = stream.read(1024, exception_on_overflow=False)
                frames.append(frame)
                if self.vad_enabled:
                    import numpy as np

                    samples = np.frombuffer(frame, dtype=np.int16).astype(np.float64)
                    rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
                    if tracker.update(rms):
                        break
            sample_width = audio.get_sample_size(sample_format)
        finally:
            if stream is not None:
                stream.stop_stream()
                stream.close()
            audio.terminate()

        temporary_name = ""
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
                temporary_name = temporary.name
            with wave.open(temporary_name, "wb") as recording:
                recording.setnchannels(1)
                recording.setsampwidth(sample_width)
                recording.setframerate(16000)
                recording.writeframes(b"".join(frames))
            result = self._speech_model().transcribe(temporary_name, language=self.language)
            text = str(result.get("text", "")).strip()
            return text or None
        finally:
            if temporary_name:
                Path(temporary_name).unlink(missing_ok=True)
            self.play_sound("end.wav")


class WakeWordDetector:
    def __init__(self, access_key: str, keyword_path: Path):
        self.access_key = access_key
        self.keyword_path = keyword_path

    def wait(self, on_poll=None) -> bool:
        import numpy as np
        import pvporcupine
        import pyaudio

        porcupine = pvporcupine.create(access_key=self.access_key, keyword_paths=[str(self.keyword_path)])
        audio = pyaudio.PyAudio()
        stream = None
        try:
            stream = audio.open(
                rate=porcupine.sample_rate,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=porcupine.frame_length,
            )
            while True:
                pcm = stream.read(porcupine.frame_length, exception_on_overflow=False)
                if porcupine.process(np.frombuffer(pcm, dtype=np.int16)) >= 0:
                    return True
                if on_poll is not None and on_poll() is False:
                    return False
        finally:
            if stream is not None:
                stream.stop_stream()
                stream.close()
            audio.terminate()
            porcupine.delete()
