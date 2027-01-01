"""Tests para image/processor.py."""
import os
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

# Configurar entorno de pruebas antes de importar config
os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault("TARGET_GROUP_ID", "-1001")
os.environ.setdefault("CROP_PADDING", "20")
os.environ.setdefault("MIN_INVOICE_SIZE", "200x200")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ocr.processor import InvoiceDetection  # noqa: E402
from image.processor import ImageProcessor, crop_invoice_region  # noqa: E402


def make_image_with_rectangles(rects: list[tuple[int, int, int, int]], size=(800, 800)) -> Image.Image:
    """Crea una imagen blanca con rectángulos negros (simulan facturas)."""
    img = np.full((size[1], size[0], 3), 255, dtype=np.uint8)
    for x1, y1, x2, y2 in rects:
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 0), thickness=3)
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))


def make_table_with_papers(papers: list[tuple[int, int, int, int]], size=(1600, 1200)) -> Image.Image:
    """Simula una foto: fondo oscuro (mesa) con hojas blancas (facturas)."""
    img = np.full((size[1], size[0], 3), 60, dtype=np.uint8)
    for x1, y1, x2, y2 in papers:
        cv2.rectangle(img, (x1, y1), (x2, y2), (245, 245, 245), thickness=-1)
        cv2.rectangle(img, (x1, y1), (x2, y2), (200, 200, 200), thickness=4)
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))


class TestImageProcessor(unittest.TestCase):
    def setUp(self):
        self.processor = ImageProcessor()

    def test_single_invoice_is_not_cropped(self):
        image = make_image_with_rectangles([(200, 150, 600, 650)])
        detection = InvoiceDetection("12345678", 340, 385, 120, 30, 95, "12345678")

        results = self.processor.crop_invoices(image, [detection])

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].detection.number, "12345678")
        # Con una sola factura se conserva la imagen completa
        self.assertEqual(results[0].image.size, image.size)

    def test_multiple_invoices_crop_their_contours(self):
        image = make_image_with_rectangles([
            (50, 50, 400, 400),
            (450, 450, 780, 780),
        ])
        detections = [
            InvoiceDetection("11111111", 170, 210, 120, 30, 90, "11111111"),
            InvoiceDetection("22222222", 560, 590, 120, 30, 90, "22222222"),
        ]

        results = self.processor.crop_invoices(image, detections)

        self.assertEqual([r.detection.number for r in results], ["11111111", "22222222"])
        # Cada recorte debe estar centrado en su propia factura
        self.assertLess(results[0].image.size[0], 420)
        self.assertLess(results[1].image.size[0], 400)
        # No debe recortar solo el número
        self.assertGreater(results[0].image.size[1], 300)

    def test_multiple_invoices_on_table_crop_whole_papers(self):
        papers = [
            (100, 80, 700, 520),
            (850, 600, 1450, 1100),
        ]
        image = make_table_with_papers(papers)
        detections = [
            InvoiceDetection("11111111", 300, 280, 150, 30, 95, "11111111"),
            InvoiceDetection("22222222", 1050, 820, 150, 30, 95, "22222222"),
        ]

        results = self.processor.crop_invoices(image, detections)

        self.assertEqual([r.detection.number for r in results], ["11111111", "22222222"])
        # Cada recorte debe cubrir la hoja completa (con padding), no solo el número
        for result, (x1, y1, x2, y2) in zip(results, papers):
            w, h = result.image.size
            self.assertGreaterEqual(w, x2 - x1)
            self.assertGreaterEqual(h, y2 - y1)
            self.assertLessEqual(w, (x2 - x1) + 60)
            self.assertLessEqual(h, (y2 - y1) + 60)

    def test_fallback_splits_space_between_detections(self):
        # Imagen blanca lisa: no hay contornos, se usa el reparto por mitades
        image = Image.new("RGB", (800, 800), "white")
        detections = [
            InvoiceDetection("11111111", 150, 150, 120, 30, 90, "11111111"),
            InvoiceDetection("22222222", 550, 550, 120, 30, 90, "22222222"),
        ]

        results = self.processor.crop_invoices(image, detections)

        self.assertEqual([r.detection.number for r in results], ["11111111", "22222222"])
        for result in results:
            w, h = result.image.size
            # Marco amplio alrededor del número, no solo el número
            self.assertGreater(w, 350)
            self.assertGreater(h, 350)
            self.assertLess(w, 800)
            self.assertLess(h, 800)

    def test_contour_covering_both_detections_is_ignored(self):
        # Un rectángulo grande que contiene ambas detecciones no debe usarse
        # como factura individual
        image = make_image_with_rectangles([(50, 50, 950, 950)], size=(1000, 1000))
        detections = [
            InvoiceDetection("11111111", 150, 200, 120, 30, 90, "11111111"),
            InvoiceDetection("22222222", 700, 700, 120, 30, 90, "22222222"),
        ]

        results = self.processor.crop_invoices(image, detections)

        self.assertEqual(len(results), 2)
        # Ningún recorte debe ser la imagen completa ni el rectángulo gigante
        for result in results:
            self.assertLess(result.image.size[0], 900)
            self.assertLess(result.image.size[1], 900)

    def test_skips_when_image_smaller_than_min_size(self):
        image = Image.new("RGB", (100, 100), "white")
        detections = [
            InvoiceDetection("11111111", 10, 10, 20, 10, 90, "11111111"),
            InvoiceDetection("22222222", 60, 60, 20, 10, 90, "22222222"),
        ]

        self.assertEqual(self.processor.crop_invoices(image, detections), [])

    def test_empty_detections(self):
        image = Image.new("RGB", (800, 800), "white")
        self.assertEqual(self.processor.crop_invoices(image, []), [])

    def test_crop_invoice_region_helper_single_not_cropped(self):
        image = Image.new("RGB", (800, 800), "white")
        detection = InvoiceDetection("12345678", 350, 380, 120, 30, 95, "12345678")

        result = crop_invoice_region(image, detection, padding=20)

        self.assertIsNotNone(result)
        self.assertEqual(result.size, (800, 800))


if __name__ == "__main__":
    unittest.main()
