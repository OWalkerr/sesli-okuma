#!/usr/bin/env bash
# Kurulum (Linux / macOS)
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
. .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
python scripts/sesleri_indir.py
echo "Kurulum tamam. Başlatmak için: ./baslat.sh"
