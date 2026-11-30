"""Microsoft Edge çevrim içi sinir ağı sesleri (ücretsiz, API anahtarı yok, internet gerekir).
Türkçe için en doğal seçenek: tr-TR-EmelNeural (kadın), tr-TR-AhmetNeural (erkek)."""
from __future__ import annotations

import asyncio
import os

from .base import Engine, Voice

VOICES = [
    Voice("tr-TR-EmelNeural", "Emel (Türkçe, kadın)", "tr", "edge"),
    Voice("tr-TR-AhmetNeural", "Ahmet (Türkçe, erkek)", "tr", "edge"),
    Voice("en-US-AndrewMultilingualNeural", "Andrew (İngilizce, erkek)", "en", "edge"),
    Voice("en-US-EmmaMultilingualNeural", "Emma (İngilizce, kadın)", "en", "edge"),
    Voice("en-US-AriaNeural", "Aria (İngilizce, kadın)", "en", "edge"),
    Voice("en-GB-RyanNeural", "Ryan (İngiliz İngilizcesi, erkek)", "en", "edge"),
]


class EdgeEngine(Engine):
    name = "edge"
    label = "Edge Neural (çevrim içi, en doğal)"
    offline = False

    def available(self):
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            return False, "edge-tts kurulu değil"
        return True, "İnternet bağlantısı gerekir"

    def voices(self):
        return VOICES

    def synthesize_mp3(self, text, voice_id, rate=1.0):
        return asyncio.run(self._synth(text, voice_id, rate))

    async def _synth(self, text, voice_id, rate):
        import edge_tts
        pct = int(round((rate - 1.0) * 100))
        com = edge_tts.Communicate(text, voice_id, rate=f"{pct:+d}%",
                                   proxy=os.environ.get("SESLI_PROXY") or None)
        buf = bytearray()
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                buf.extend(chunk["data"])
        if not buf:
            raise RuntimeError("Edge TTS ses döndürmedi")
        return bytes(buf)
