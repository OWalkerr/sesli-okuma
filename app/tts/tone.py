"""Sadece testler için: metin uzunluğuna göre bip sesi üreten sahte motor."""
import numpy as np

from .base import Engine, Voice
from .mp3 import pcm_to_mp3


class ToneEngine(Engine):
    name = "tone"
    label = "Test tonu"

    def voices(self):
        return [Voice("tone-tr", "Ton TR", "tr", "tone"), Voice("tone-en", "Ton EN", "en", "tone")]

    def synthesize_mp3(self, text, voice_id, rate=1.0):
        sr = 22050
        dur = min(0.03 * len(text) / rate, 5)
        t = np.arange(int(sr * dur)) / sr
        f = 440 if voice_id.endswith("tr") else 660
        pcm = (np.sin(2 * np.pi * f * t) * 8000).astype(np.int16).tobytes()
        return pcm_to_mp3(pcm, sr)
