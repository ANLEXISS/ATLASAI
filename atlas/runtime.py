"""Hardware-facing runtime objects, imported lazily by the application."""

from __future__ import annotations

import logging
from pathlib import Path
import tempfile
import wave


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
        try:
            self.root.destroy()
        except self._tk.TclError:
            pass


class SpeechRuntime:
    def __init__(self, model_name: str, language: str, recording_seconds: float, wav_dir: Path):
        self.model_name = model_name
        self.language = language
        self.recording_seconds = recording_seconds
        self.wav_dir = wav_dir
        self._model = None
        self._tts = None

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

    def speak(self, text: str) -> None:
        engine = self._tts_engine()
        engine.say(text)
        engine.runAndWait()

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
            frame_count = int(16000 / 1024 * self.recording_seconds)
            for _ in range(frame_count):
                frames.append(stream.read(1024, exception_on_overflow=False))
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
