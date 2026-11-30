"""Çevrim dışı Piper seslerini voices/ klasörüne indirir (Türkçe + İngilizce)."""
import subprocess
import sys
from pathlib import Path

VOICES = ["tr_TR-dfki-medium", "tr_TR-fahrettin-medium", "tr_TR-fettah-medium", "en_US-lessac-medium"]
d = Path(__file__).resolve().parents[1] / "voices"
d.mkdir(exist_ok=True)
for v in VOICES:
    if (d / f"{v}.onnx").exists():
        print("✔ zaten var:", v)
        continue
    r = subprocess.run([sys.executable, "-m", "piper.download_voices", "--download-dir", str(d), v])
    print(("✔ indirildi: " if r.returncode == 0 else "✘ indirilemedi: ") + v)
