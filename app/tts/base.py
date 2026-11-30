"""TTS motoru ortak arayüzü. Her motor bir metni MP3 baytlarına çevirir."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Voice:
    id: str
    name: str
    lang: str  # "tr" / "en" / ...
    engine: str


class Engine:
    name = "base"
    label = "Base"
    offline = True
    spell_numbers = False  # sayıları Türkçe yazıya çevirmesi gerekiyor mu

    def available(self) -> tuple[bool, str]:
        return True, ""

    def voices(self) -> list[Voice]:
        return []

    def synthesize_mp3(self, text: str, voice_id: str, rate: float = 1.0) -> bytes:
        raise NotImplementedError


_ENGINES: dict[str, Engine] = {}


def _register():
    if _ENGINES:
        return
    from .edge import EdgeEngine
    from .piper_engine import PiperEngine
    for e in (EdgeEngine(), PiperEngine()):
        _ENGINES[e.name] = e
    if os.environ.get("SESLI_TEST_ENGINE"):
        from .tone import ToneEngine
        _ENGINES["tone"] = ToneEngine()


def get_engine(name: str) -> Engine:
    _register()
    if name not in _ENGINES:
        raise KeyError(f"Bilinmeyen motor: {name}")
    return _ENGINES[name]


def list_engines() -> list[Engine]:
    _register()
    return list(_ENGINES.values())
