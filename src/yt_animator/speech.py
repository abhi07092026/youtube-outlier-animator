"""Offline narration: natural Kokoro voices when installed, espeak otherwise."""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import wave
from functools import lru_cache
from pathlib import Path
from typing import Any

KOKORO_DIR = Path("models/kokoro")
KOKORO_VOICE = "af_heart"
ESPEAK_VOICE = "en-us"
SPEED = 0.9  # Slightly slower than normal speech, for young listeners.
# The first letter of a Kokoro voice name is its language.
LANGUAGES = {"a": "en-us", "b": "en-gb", "h": "hi", "e": "es", "f": "fr-fr", "i": "it", "p": "pt-br"}


def is_kokoro_voice(voice: str) -> bool:
    return re.fullmatch(r"[a-z][fm]_[a-z]+", voice) is not None


def kokoro_ready() -> bool:
    return importlib.util.find_spec("kokoro_onnx") is not None and all(
        (KOKORO_DIR / name).is_file() for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin")
    )


def resolve_voice(voice: str) -> str:
    """Turn ``auto`` into the best installed voice and reject unusable choices."""
    if voice == "auto":
        return KOKORO_VOICE if kokoro_ready() else ESPEAK_VOICE
    if is_kokoro_voice(voice):
        if voice[0] not in LANGUAGES:
            raise ValueError(f"Voice {voice} uses a language this project does not support.")
        if not kokoro_ready():
            raise RuntimeError(
                f"Voice {voice} needs Kokoro. See 'Natural voice' in README.md, "
                "or use --voice en-us for espeak."
            )
    return voice


@lru_cache(maxsize=1)
def _kokoro() -> Any:
    from kokoro_onnx import Kokoro

    return Kokoro(str(KOKORO_DIR / "kokoro-v1.0.onnx"), str(KOKORO_DIR / "voices-v1.0.bin"))


def synthesize(text: str, voice: str, path: Path) -> None:
    """Write ``text`` to a WAV file using an already resolved voice."""
    if is_kokoro_voice(voice):
        import numpy as np

        samples, rate = _kokoro().create(text, voice=voice, speed=SPEED, lang=LANGUAGES[voice[0]])
        with wave.open(str(path), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(rate)
            output.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
        return

    synthesizer = shutil.which("espeak-ng") or shutil.which("espeak")
    if not synthesizer:
        raise RuntimeError("Offline narration requires espeak-ng (recommended) or espeak on PATH.")
    subprocess.run(
        [synthesizer, "-v", voice, "-w", str(path), text],
        check=True, capture_output=True, text=True,
    )
