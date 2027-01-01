"""Procesador de imágenes para recortar facturas detectadas."""
import logging
from dataclasses import dataclass
from typing import Optional

from PIL import Image
import cv2
import numpy as np

from config import config
from ocr.processor import InvoiceDetection

logger = logging.getLogger(__name__)


@dataclass
class CroppedInvoice:
    """Recorte de una factura junto con la detección que lo originó."""
    detection: InvoiceDetection
    image: Image.Image


class ImageProcessor:
    """Procesa imágenes para recortar y separar facturas individuales."""

    # Dimensión máxima para buscar contornos (más rápido en fotos grandes)
    MAX_CONTOUR_DIM = 1600

    def __init__(self):
        self.padding = config.crop_padding
        self.min_width = config.min_invoice_width
        self.min_height = config.min_invoice_height

    def crop_invoices(
        self,
        image: Image.Image,
        detections: list[InvoiceDetection]
    ) -> list[CroppedInvoice]:
        """
        Recorta las regiones de facturas detectadas de la imagen original.

        - Si solo hay una factura detectada, NO se recorta: se devuelve la
          imagen completa tal cual.
        - Si hay varias, se busca el marco de cada factura (contorno del
          papel) para que el recorte muestre la factura entera.

        Args:
            image: Imagen original PIL
            detections: Lista de detecciones de facturas

        Returns:
            Lista de CroppedInvoice (detección + imagen recortada), en el
            mismo orden que las detecciones que se pudieron recortar.
        """
        if not detections:
            logger.warning("No hay detecciones para recortar")
            return []

        # Una sola factura: se envía la foto completa sin cortar nada
        if len(detections) == 1:
            logger.info("Una sola factura detectada: se conserva la imagen completa")
            return [CroppedInvoice(detections[0], image.copy())]

        # Convertir PIL a OpenCV para procesamiento
        cv_image = self._pil_to_cv(image)
        height, width = cv_image.shape[:2]

        # Buscar contornos candidatos de hojas/facturas
        candidate_regions = self._find_invoice_regions(cv_image, width, height)

        # Asignar cada detección a un marco que la contenga
        assigned, unassigned = self._assign_regions(detections, candidate_regions)

        items: list[tuple[int, InvoiceDetection, tuple[int, int, int, int]]] = []
        for pos, detection, box in assigned:
            items.append((pos, detection, box))

        # Detecciones sin contorno claro: repartir el espacio entre ellas
        if unassigned:
            boxes = self._fallback_regions(
                [d for _, d in unassigned], detections, width, height
            )
            for (pos, detection), box in zip(unassigned, boxes):
                items.append((pos, detection, box))

        # Mantener el orden original de las detecciones
        items.sort(key=lambda item: item[0])

        cropped_invoices: list[CroppedInvoice] = []
        for i, (_, detection, box) in enumerate(items):
            try:
                cropped = self._crop_region(cv_image, box, width, height)
                if cropped is not None:
                    pil_cropped = self._cv_to_pil(cropped)
                    cropped_invoices.append(CroppedInvoice(detection, pil_cropped))
                    logger.info(
                        f"Factura {i+1} recortada: {pil_cropped.size} - "
                        f"Número: {detection.number}"
                    )
            except Exception as e:
                logger.error(f"Error recortando factura {i+1}: {e}")

        return cropped_invoices

    def _assign_regions(
        self,
        detections: list[InvoiceDetection],
        candidate_regions: list[tuple[int, int, int, int]]
    ) -> tuple[
        list[tuple[int, InvoiceDetection, tuple[int, int, int, int]]],
        list[tuple[int, InvoiceDetection]]
    ]:
        """
        Asigna a cada detección el marco más grande que la contiene y que no
        contiene ninguna otra detección (es decir, su factura completa).

        Los marcos candidatos vienen ordenados de mayor a menor área, así que
        se prefiere el contorno exterior del papel antes que marcos impresos
        interiores más pequeños.
        """
        # Contar cuántas detecciones caen dentro de cada candidato
        counts: list[int] = []
        for x1, y1, x2, y2 in candidate_regions:
            count = sum(
                1 for d in detections
                if x1 <= d.center[0] <= x2 and y1 <= d.center[1] <= y2
            )
            counts.append(count)

        assigned: list[tuple[int, InvoiceDetection, tuple[int, int, int, int]]] = []
        unassigned: list[tuple[int, InvoiceDetection]] = []

        for pos, detection in enumerate(detections):
            cx, cy = detection.center
            chosen = None
            for idx, box in enumerate(candidate_regions):
                # Un marco con 2+ detecciones probablemente abarca varias
                # facturas (o es el fondo), no una factura individual
                if counts[idx] != 1:
                    continue
                x1, y1, x2, y2 = box
                if x1 <= cx <= x2 and y1 <= cy <= y2:
                    chosen = box
                    break  # ya están ordenados de mayor a menor área

            if chosen is not None:
                assigned.append((pos, detection, chosen))
            else:
                unassigned.append((pos, detection))

        return assigned, unassigned

    def _find_invoice_regions(
        self,
        cv_image: np.ndarray,
        img_width: int,
        img_height: int
    ) -> list[tuple[int, int, int, int]]:
        """
        Busca contornos rectangulares que parezcan hojas/facturas completas.

        Combina detección de bordes (Canny) y regiones claras (Otsu).

        Returns:
            Lista de (x1, y1, x2, y2) ordenada de mayor a menor área.
        """
        try:
            gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)
            height, width = gray.shape[:2]

            # Reducir imágenes muy grandes para acelerar la búsqueda
            scale = min(1.0, self.MAX_CONTOUR_DIM / max(height, width))
            if scale < 1.0:
                small = cv2.resize(
                    gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
                )
            else:
                small = gray

            sh, sw = small.shape[:2]
            img_area = sw * sh
            min_area = self.min_width * self.min_height * (scale ** 2)

            blurred = cv2.GaussianBlur(small, (5, 5), 0)
            candidates: list[tuple[int, int, int, int]] = []

            # 1) Bordes del papel
            edges = cv2.Canny(blurred, 30, 100)
            kernel = np.ones((5, 5), np.uint8)
            closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
            closed = cv2.dilate(closed, kernel, iterations=1)
            candidates.extend(
                self._extract_candidates_from_mask(closed, scale, img_area, min_area)
            )

            # 2) Regiones claras (las hojas suelen ser más claras que el fondo)
            _, thresh = cv2.threshold(
                blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
            )
            kernel2 = np.ones((7, 7), np.uint8)
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel2, iterations=2)
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel2, iterations=1)
            candidates.extend(
                self._extract_candidates_from_mask(thresh, scale, img_area, min_area)
            )

            # Deduplicar contornos muy parecidos (mismo papel detectado 2 veces)
            deduped: list[tuple[int, int, int, int]] = []
            for box in sorted(candidates, key=self._box_area, reverse=True):
                if any(self._iou(box, other) > 0.85 for other in deduped):
                    continue
                deduped.append(box)

            deduped.sort(key=self._box_area, reverse=True)
            return deduped

        except Exception as e:
            logger.error(f"Error detectando contornos de facturas: {e}")
            return []

    @staticmethod
    def _box_area(box: tuple[int, int, int, int]) -> int:
        x1, y1, x2, y2 = box
        return max(0, x2 - x1) * max(0, y2 - y1)

    @staticmethod
    def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
        """Intersección sobre unión de dos cajas (x1, y1, x2, y2)."""
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        ix1, iy1 = max(ax1, bx1), max(ay1, by1)
        ix2, iy2 = min(ax2, bx2), min(ay2, by2)
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        if inter == 0:
            return 0.0
        union = (
            max(0, ax2 - ax1) * max(0, ay2 - ay1)
            + max(0, bx2 - bx1) * max(0, by2 - by1)
            - inter
        )
        return inter / union if union else 0.0

    def _extract_candidates_from_mask(
        self,
        mask: np.ndarray,
        scale: float,
        img_area: int,
        min_area: float
    ) -> list[tuple[int, int, int, int]]:
        """Extrae cajas rectangulares de los contornos de una máscara binaria."""
        regions: list[tuple[int, int, int, int]] = []
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w <= 0 or h <= 0:
                continue

            rect_area = w * h
            # Descartar regiones muy pequeñas o que cubren casi toda la foto
            # (esas suelen ser el fondo o la imagen completa)
            if rect_area < min_area or rect_area > 0.90 * img_area:
                continue

            contour_area = cv2.contourArea(contour)
            extent = contour_area / rect_area
            if extent < 0.55:
                continue

            aspect = w / h
            if aspect < 0.1 or aspect > 10:
                continue

            x1 = int(round(x / scale))
            y1 = int(round(y / scale))
            x2 = int(round((x + w) / scale))
            y2 = int(round((y + h) / scale))
            regions.append((x1, y1, x2, y2))

        return regions

    def _fallback_regions(
        self,
        unassigned: list[InvoiceDetection],
        all_detections: list[InvoiceDetection],
        img_width: int,
        img_height: int
    ) -> list[tuple[int, int, int, int]]:
        """
        Regiones de respaldo cuando no se encontró contorno de factura.

        Divide la imagen por la mitad entre detecciones (estilo Voronoi),
        de modo que cada factura reciba un marco amplio que no invade a las
        demás, en lugar de recortar solo el número.
        """
        boxes: list[tuple[int, int, int, int]] = []

        for detection in unassigned:
            cx, cy = detection.center
            x1, y1, x2, y2 = 0, 0, img_width, img_height

            for other in all_detections:
                if other is detection:
                    continue
                ox, oy = other.center
                if ox < cx:
                    x1 = max(x1, (cx + ox) // 2)
                elif ox > cx:
                    x2 = min(x2, (cx + ox + 1) // 2)
                if oy < cy:
                    y1 = max(y1, (cy + oy) // 2)
                elif oy > cy:
                    y2 = min(y2, (cy + oy + 1) // 2)

            # Asegurar que el número detectado quede dentro del marco
            x1 = min(x1, detection.x)
            y1 = min(y1, detection.y)
            x2 = max(x2, detection.x + detection.width)
            y2 = max(y2, detection.y + detection.height)
            boxes.append((x1, y1, x2, y2))

        return boxes

    def _crop_region(
        self,
        cv_image: np.ndarray,
        raw_box: tuple[int, int, int, int],
        img_width: int,
        img_height: int
    ) -> Optional[np.ndarray]:
        """Aplica padding a una región, valida tamaño mínimo y recorta."""
        padding = self.padding
        raw_x1, raw_y1, raw_x2, raw_y2 = raw_box

        x1 = max(0, raw_x1 - padding)
        y1 = max(0, raw_y1 - padding)
        x2 = min(img_width, raw_x2 + padding)
        y2 = min(img_height, raw_y2 + padding)

        crop_width = x2 - x1
        crop_height = y2 - y1

        if crop_width < self.min_width or crop_height < self.min_height:
            logger.warning(
                f"Recorte muy pequeño ({crop_width}x{crop_height}), "
                f"mínimo: {self.min_width}x{self.min_height}. "
                f"Intentando expandir..."
            )
            x1, y1, x2, y2 = self._expand_crop_region(
                x1, y1, x2, y2, img_width, img_height
            )
            crop_width = x2 - x1
            crop_height = y2 - y1

            if crop_width < self.min_width or crop_height < self.min_height:
                logger.warning("Región aún muy pequeña, omitiendo")
                return None

        cropped = cv_image[y1:y2, x1:x2]
        if cropped.size == 0:
            logger.warning("Recorte vacío, omitiendo")
            return None

        return cropped

    def _expand_crop_region(
        self,
        x1: int, y1: int, x2: int, y2: int,
        img_width: int, img_height: int
    ) -> tuple[int, int, int, int]:
        """Expande la región de recorte para cumplir tamaño mínimo."""
        target_w = max(self.min_width, x2 - x1)
        target_h = max(self.min_height, y2 - y1)

        current_w = x2 - x1
        current_h = y2 - y1

        # Expandir simétricamente
        dw = target_w - current_w
        dh = target_h - current_h

        x1 = max(0, x1 - dw // 2)
        x2 = min(img_width, x2 + dw - dw // 2)
        y1 = max(0, y1 - dh // 2)
        y2 = min(img_height, y2 + dh - dh // 2)

        return x1, y1, x2, y2

    def _pil_to_cv(self, pil_image: Image.Image) -> np.ndarray:
        """Convierte PIL Image a OpenCV (BGR)."""
        # PIL es RGB, OpenCV es BGR
        rgb = pil_image.convert("RGB")
        return cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)

    def _cv_to_pil(self, cv_image: np.ndarray) -> Image.Image:
        """Convierte OpenCV (BGR) a PIL Image."""
        rgb = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)


def crop_invoice_region(
    image: Image.Image,
    detection: InvoiceDetection,
    padding: int = 20
) -> Optional[Image.Image]:
    """
    Función de conveniencia para procesar una sola detección.

    Si solo hay una factura, no se recorta: devuelve la imagen completa.

    Args:
        image: Imagen original
        detection: Detección con coordenadas
        padding: Padding en píxeles (se usa solo si hay varios recortes)

    Returns:
        Imagen procesada o None si no se pudo procesar
    """
    processor = ImageProcessor()
    processor.padding = padding
    results = processor.crop_invoices(image, [detection])
    return results[0].image if results else None
