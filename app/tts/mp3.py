"""PCM -> MP3 kodlama (lameenc ile; ffmpeg gerekmez)."""
import lameenc

TARGET_RATE = 24000  # tüm motorlar aynı örnekleme hızında MP3 üretsin ki birleştirme sorunsuz olsun


def _resample(pcm16: bytes, src_rate: int, dst_rate: int) -> bytes:
    if src_rate == dst_rate:
        return pcm16
    import numpy as np
    x = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32)
    if len(x) == 0:
        return b""
    n_out = int(len(x) * dst_rate / src_rate)
    y = np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x)
    return np.clip(y, -32768, 32767).astype(np.int16).tobytes()


def pcm_to_mp3(pcm16: bytes, sample_rate: int, bitrate: int = 64) -> bytes:
    pcm16 = _resample(pcm16, sample_rate, TARGET_RATE)
    enc = lameenc.Encoder()
    enc.set_bit_rate(bitrate)
    enc.set_in_sample_rate(TARGET_RATE)
    enc.set_channels(1)
    enc.set_quality(2)
    return bytes(enc.encode(pcm16) + enc.flush())
