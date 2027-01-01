"""Tests para ocr/processor.py."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

# Configurar entorno de pruebas antes de importar config
os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("OCR_CONFIDENCE_THRESHOLD", "60")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ocr.processor import OCRProcessor, InvoiceDetection  # noqa: E402


def make_ocr_data(boxes: list[dict]) -> dict:
    """Construye un dict con el formato de pytesseract.image_to_data."""
    return {
        "text": [b["text"] for b in boxes],
        "conf": [str(b.get("conf", 90)) for b in boxes],
        "left": [b["left"] for b in boxes],
        "top": [b["top"] for b in boxes],
        "width": [b["width"] for b in boxes],
        "height": [b["height"] for b in boxes],
    }


class TestOCRProcessor(unittest.TestCase):
    def setUp(self):
        self.processor = OCRProcessor()

    def test_process_ocr_data_detects_8_digits(self):
        data = make_ocr_data([
            {"text": "FACTURA", "left": 10, "top": 10, "width": 100, "height": 30, "conf": 95},
            {"text": "12345678", "left": 50, "top": 50, "width": 120, "height": 30, "conf": 90},
            {"text": "1234567", "left": 50, "top": 100, "width": 100, "height": 30, "conf": 90},
        ])
        detections = self.processor._process_ocr_data(data, (800, 800))

        assert len(detections) == 1
        assert detections[0].number == "12345678"
        assert detections[0].x == 50
        assert detections[0].y == 50
        assert detections[0].bbox == (50, 50, 170, 80)

    def test_process_ocr_data_ignores_small_regions(self):
        data = make_ocr_data([
            {"text": "12345678", "left": 50, "top": 50, "width": 20, "height": 10, "conf": 90},
        ])
        assert self.processor._process_ocr_data(data, (800, 800)) == []

    def test_process_ocr_data_ignores_number_inside_filename(self):
        data = make_ocr_data([
            {"text": "IMG-20261231-WA0007.jpg", "left": 100, "top": 100, "width": 400, "height": 40, "conf": 80},
            {"text": "1599x899", "left": 600, "top": 100, "width": 200, "height": 40, "conf": 80},
        ])
        assert self.processor._process_ocr_data(data, (3072, 3072)) == []

    def test_process_ocr_data_rescales_coordinates_from_downscaled_variant(self):
        data = make_ocr_data([
            {"text": "10355470", "left": 500, "top": 400, "width": 100, "height": 20, "conf": 96},
        ])
        detections = self.processor._process_ocr_data(data, (1536, 1536), scale=0.5)

        assert len(detections) == 1
        assert detections[0].number == "10355470"
        assert detections[0].bbox == (1000, 800, 1200, 840)

    def test_preprocessed_variant_requires_high_confidence(self):
        empty = make_ocr_data([])
        low_conf = make_ocr_data([
            {"text": "15994299", "left": 500, "top": 400, "width": 100, "height": 20, "conf": 75},
        ])
        image = Image.new("RGB", (800, 600), "white")

        with patch(
            "ocr.processor.pytesseract.image_to_data",
            side_effect=[empty, low_conf, low_conf, low_conf, low_conf],
        ):
            detections = self.processor.detect_invoices(image)

        assert detections == []

    def test_group_nearby_detections_merges_close(self):
        detections = [
            InvoiceDetection("11111111", 100, 100, 120, 30, 90, "11111111"),
            InvoiceDetection("22222222", 150, 120, 120, 30, 95, "22222222"),
            InvoiceDetection("33333333", 700, 700, 120, 30, 90, "33333333"),
        ]
        grouped = self.processor._group_nearby_detections(detections)

        assert len(grouped) == 2
        # El grupo cercano conserva la detección de mayor confianza
        assert grouped[0].number == "22222222"
        # ...pero su bbox cubre todo el grupo
        assert grouped[0].x == 100
        assert grouped[0].y == 100
        assert grouped[0].bbox[2] == 270
        assert grouped[0].bbox[3] == 150

    def test_detect_invoices_filters_by_confidence(self):
        data = make_ocr_data([
            {"text": "11111111", "left": 10, "top": 10, "width": 120, "height": 30, "conf": 90},
            {"text": "22222222", "left": 600, "top": 600, "width": 120, "height": 30, "conf": 30},
        ])
        with patch("ocr.processor.pytesseract.image_to_data", return_value=data):
            detections = self.processor.detect_invoices(_dummy_image())

        assert [d.number for d in detections] == ["11111111"]

    def test_detect_invoices_prefers_variant_with_more_invoices(self):
        # La variante original lee mal el texto de la interfaz "1599x899"
        # como un falso número de factura; la preprocesada detecta las 3
        # facturas reales y debe ganar aunque la original haya acertado antes.
        false_positive = make_ocr_data([
            {"text": "15994899", "left": 680, "top": 275, "width": 166, "height": 55, "conf": 65},
        ])
        real_invoices = make_ocr_data([
            {"text": "10359226", "left": 259, "top": 411, "width": 102, "height": 24, "conf": 96},
            {"text": "10355470", "left": 1150, "top": 480, "width": 133, "height": 24, "conf": 96},
            {"text": "10354618", "left": 812, "top": 988, "width": 145, "height": 32, "conf": 96},
        ])
        image = Image.new("RGB", (800, 600), "white")

        with patch(
            "ocr.processor.pytesseract.image_to_data",
            side_effect=[false_positive, real_invoices],
        ):
            detections = self.processor.detect_invoices(image)

        assert sorted(d.number for d in detections) == [
            "10354618", "10355470", "10359226",
        ]

    def test_detect_invoices_retries_with_preprocessed_variant(self):
        empty = make_ocr_data([])
        data = make_ocr_data([
            {"text": "10355470", "left": 547, "top": 292, "width": 198, "height": 37, "conf": 96},
        ])
        image = Image.new("RGB", (800, 600), "white")

        with patch(
            "ocr.processor.pytesseract.image_to_data",
            side_effect=[empty, data],
        ) as mock_ocr:
            detections = self.processor.detect_invoices(image)

        self.assertEqual([d.number for d in detections], ["10355470"])
        self.assertGreaterEqual(mock_ocr.call_count, 2)


class _DummyImage:
    """Sustituto mínimo de PIL.Image para los tests (solo se pasa al mock)."""
    mode = "RGB"
    size = (800, 800)


def _dummy_image():
    return _DummyImage()


if __name__ == "__main__":
    unittest.main()
