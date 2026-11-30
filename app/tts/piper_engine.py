"""Piper: tamamen çevrim dışı, CPU'da hızlı yerel TTS. Sesler voices/ klasöründeki .onnx dosyalarıdır."""
from __future__ import annotations

import threading
from pathlib import Path

from .base import Engine, Voice
from .mp3 import pcm_to_mp3

VOICES_DIR = Path(__file__).resolve().parents[2] / "voices"

NICE = {
    "tr_TR-dfki-medium": "DFKI (Türkçe, erkek)",
    "tr_TR-fahrettin-medium": "Fahrettin (Türkçe, erkek)",
    "tr_TR-fettah-medium": "Fettah (Türkçe, erkek)",
    "en_US-lessac-medium": "Lessac (İngilizce, kadın)",
    "en_US-ryan-high": "Ryan (İngilizce, erkek)",
}


class PiperEngine(Engine):
    name = "piper"
    label = "Piper (çevrim dışı)"
    offline = True
    spell_numbers = True

    def __init__(self):
        self._cache = {}
        self._lock = threading.Lock()

    def available(self):
        try:
            import piper  # noqa: F401
        except ImportError:
            return False, "piper-tts kurulu değil"
        if not self.voices():
            return False, "voices/ klasöründe ses yok (scripts/indir_sesler çalıştırın)"
        return True, ""

    def voices(self):
        out = []
        for p in sorted(VOICES_DIR.glob("*.onnx")):
            vid = p.stem
            lang = vid.split("_")[0]
            out.append(Voice(vid, NICE.get(vid, vid), lang, "piper"))
        return out

    def _load(self, voice_id):
        with self._lock:
            if voice_id not in self._cache:
                from piper import PiperVoice
                self._cache[voice_id] = PiperVoice.load(VOICES_DIR / f"{voice_id}.onnx")
            return self._cache[voice_id]

    def synthesize_mp3(self, text, voice_id, rate=1.0):
        from piper import SynthesisConfig
        voice = self._load(voice_id)
        cfg = SynthesisConfig(length_scale=1.0 / max(rate, 0.3))
        pcm, sr = bytearray(), 22050
        for ch in voice.synthesize(text, syn_config=cfg):
            pcm.extend(ch.audio_int16_bytes)
            sr = ch.sample_rate
            pcm.extend(b"\x00\x00" * int(sr * 0.25))  # cümle arası kısa sessizlik
        return pcm_to_mp3(bytes(pcm), sr)
