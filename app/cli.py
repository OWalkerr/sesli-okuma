"""Komut satırından PDF -> MP3 (bölüm bölüm).

Örnek:  python -m app.cli kitap.pdf --engine edge --voice-tr tr-TR-AhmetNeural --split
"""
import argparse
import shutil
import sys
import time
from pathlib import Path

from . import library


def main():
    ap = argparse.ArgumentParser(description="PDF'i sesli kitaba (MP3) çevir")
    ap.add_argument("pdf")
    ap.add_argument("-o", "--out", default=".", help="çıktı klasörü")
    ap.add_argument("--engine", default="edge", choices=["edge", "piper"])
    ap.add_argument("--voice-tr", default=None)
    ap.add_argument("--voice-en", default=None)
    ap.add_argument("--mode", default="auto", choices=["auto", "tr", "en"])
    ap.add_argument("--rate", type=float, default=1.0)
    ap.add_argument("--split", action="store_true", help="her bölüm ayrı MP3")
    ap.add_argument("--no-ocr", action="store_true")
    a = ap.parse_args()

    defaults = {"edge": ("tr-TR-EmelNeural", "en-US-AndrewMultilingualNeural"),
                "piper": ("tr_TR-dfki-medium", "en_US-lessac-medium")}[a.engine]
    print("PDF okunuyor…")
    book = library.import_pdf(a.pdf, Path(a.pdf).name, ocr_lang=None if a.no_ocr else "tur+eng")
    print(f"{book['title']}: {len(book['chapters'])} bölüm")
    for i, ch in enumerate(book["chapters"], 1):
        print(f"  {i:2d}. {ch['title']}  ({len(ch['chunks'])} parça)")
    job = library.start_export(book["id"], None, {
        "engine": a.engine, "voice_tr": a.voice_tr or defaults[0], "voice_en": a.voice_en or defaults[1],
        "mode": a.mode, "rate": a.rate, "single_file": not a.split})
    j = library.JOBS[job]
    while j["status"] == "running":
        print(f"\r  {j['done']}/{j['total']} parça", end="", flush=True)
        time.sleep(1)
    print()
    if j["status"] == "error":
        sys.exit("Hata: " + j["error"])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in j["files"]:
        shutil.move(str(library.EXPORTS / book["id"] / f), out / f)
        print("✔", out / f)


if __name__ == "__main__":
    main()
