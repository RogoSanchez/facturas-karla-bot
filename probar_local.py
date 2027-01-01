#!/usr/bin/env python3
"""Prueba local: detecta números de factura y recorta facturas sin usar Telegram.

Uso:
    python probar_local.py <ruta_imagen> [carpeta_salida]

No necesita .env ni token: usa variables de entorno dummy para cargar config.
"""
import os
import sys
from pathlib import Path

# Valores dummy para poder importar config sin .env
os.environ.setdefault("BOT_TOKEN", "test-local")
os.environ.setdefault("TARGET_GROUP_ID", "-1")

from PIL import Image  # noqa: E402

from ocr.processor import OCRProcessor  # noqa: E402
from image.processor import ImageProcessor  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print("Uso: python probar_local.py <ruta_imagen> [carpeta_salida]")
        return 1

    image_path = Path(sys.argv[1])
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("salida")

    if not image_path.is_file():
        print(f"❌ No existe la imagen: {image_path}")
        return 1

    image = Image.open(image_path)
    image.load()
    print(f"🖼️  Imagen: {image_path} ({image.size[0]}x{image.size[1]}, {image.mode})")

    ocr = OCRProcessor()
    print(f"🔍 Ejecutando OCR (idiomas={ocr.languages}, umbral={ocr.confidence_threshold})...")
    detections = ocr.detect_invoices(image)

    if not detections:
        print("❌ No se detectaron números de 8 dígitos.")
        print("   Prueba con una foto más nítida o baja OCR_CONFIDENCE_THRESHOLD.")
        return 2

    print(f"✅ Detectados {len(detections)} número(s):")
    for d in detections:
        print(f"   - {d.number}  bbox={d.bbox}  confianza={d.confidence:.1f}")

    cropped = ImageProcessor().crop_invoices(image, detections)
    if not cropped:
        print("❌ No se pudo recortar ninguna factura.")
        return 3

    output_dir.mkdir(parents=True, exist_ok=True)
    for i, item in enumerate(cropped, start=1):
        out_path = output_dir / f"factura_{i}_{item.detection.number}.jpg"
        item.image.save(out_path, format="JPEG", quality=95)
        print(f"✂️  Guardado: {out_path} ({item.image.size[0]}x{item.image.size[1]})")

    print(f"📁 {len(cropped)} recorte(s) en: {output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
