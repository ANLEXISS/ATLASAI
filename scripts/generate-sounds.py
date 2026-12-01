"""Generate Atlas notification tones without third-party audio assets."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import wave


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_RATE = 44_100


def write_tone(name: str, frequencies: tuple[float, ...], duration: float) -> None:
    path = ROOT / "wav" / name
    frames = bytearray()
    count = int(SAMPLE_RATE * duration)
    for index in range(count):
        progress = index / max(count - 1, 1)
        envelope = min(progress / 0.08, (1.0 - progress) / 0.12, 1.0)
        segment = min(int(progress * len(frequencies)), len(frequencies) - 1)
        value = math.sin(2.0 * math.pi * frequencies[segment] * index / SAMPLE_RATE)
        frames.extend(struct.pack("<h", int(9_000 * max(envelope, 0.0) * value)))
    with wave.open(str(path), "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(SAMPLE_RATE)
        sound.writeframes(frames)


def main() -> None:
    write_tone("wake.wav", (523.25, 659.25), 0.45)
    write_tone("start.wav", (659.25, 783.99), 0.28)
    write_tone("end.wav", (783.99, 523.25), 0.28)


if __name__ == "__main__":
    main()
