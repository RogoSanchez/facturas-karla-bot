#!/usr/bin/env bash
# Arranque para HOKAS (y otros contenedores Linux sin Tesseract preinstalado).
# Instala Tesseract si falta, instala las dependencias de Python y ejecuta el bot.
set -e

if ! command -v tesseract >/dev/null 2>&1; then
    if command -v apt-get >/dev/null 2>&1; then
        if [ "$(id -u)" -ne 0 ]; then
            APT="sudo apt-get"
        else
            APT="apt-get"
        fi
        $APT update
        $APT install -y --no-install-recommends \
            tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng
        rm -rf /var/lib/apt/lists/*
    else
        echo "ERROR: tesseract no está instalado y no se encontró apt-get." >&2
        exit 1
    fi
fi

python3 -m pip install --no-cache-dir -r requirements.txt
exec python3 -u main.py
