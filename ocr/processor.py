"""Procesador OCR para detectar números de 8 dígitos en facturas."""
import re
import logging
from dataclasses import dataclass
from typing import Optional
from PIL import Image
import cv2
import numpy as np
import pytesseract

from config import config

logger = logging.getLogger(__name__)


@dataclass
class InvoiceDetection:
    """Representa una factura detectada con su número y posición."""
    number: str                    # Número de 8 dígitos detectado
    x: int                         # Coordenada X de la esquina superior izquierda
    y: int                         # Coordenada Y de la esquina superior izquierda
    width: int                     # Ancho de la región
    height: int                    # Alto de la región
    confidence: float              # Confianza del OCR (0-100)
    text_context: str              # Texto completo detectado en la región

    @property
    def bbox(self) -> tuple[int, int, int, int]:
        """Retorna bounding box como (x, y, x+width, y+height)."""
        return (self.x, self.y, self.x + self.width, self.y + self.height)

    @property
    def center(self) -> tuple[int, int]:
        """Centro de la detección."""
        return (self.x + self.width // 2, self.y + self.height // 2)


class OCRProcessor:
    """Procesa imágenes para detectar números de factura de 8 dígitos."""

    # Patrón para números de 8 dígitos (números de factura típicos)
    INVOICE_PATTERN = re.compile(r"\b\d{8}\b")

    def __init__(self):
        """Inicializa el procesador OCR."""
        if config.tesseract_path:
            pytesseract.pytesseract.tesseract_cmd = config.tesseract_path

        self.languages = config.ocr_languages
        self.confidence_threshold = config.ocr_confidence_threshold

        logger.info(f"OCRProcessor inicializado: idiomas={self.languages}, "
                   f"umbral_confianza={self.confidence_threshold}")

    def detect_invoices(self, image: Image.Image) -> list[InvoiceDetection]:
        """
        Detecta números de 8 dígitos en la imagen y retorna las regiones asociadas.

        Prueba la imagen original y varias versiones preprocesadas (más nítidas,
        umbral adaptativo, CLAHE) para fotos con sombras, poco contraste o
        iluminación desigual. Se queda con la variante que más facturas
        detecta (desempatando por confianza), en lugar de quedarse con la
        primera que devuelva algo: textos de la interfaz (tamaños, títulos de
        ventana) pueden colarse como falso positivo en la imagen original y
        ocultar las facturas reales si se corta ahí.

        Args:
            image: Imagen PIL a procesar

        Returns:
            Lista de InvoiceDetection con números de 8 dígitos encontrados
        """
        try:
            # Tesseract espera imágenes RGB/L; convertir si hace falta
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            best_detections: list[InvoiceDetection] = []
            best_variant: Optional[str] = None
            best_score: tuple[int, float] = (0, 0.0)

            for variant_name, variant_image, scale in self._build_ocr_variants(image):
                try:
                    ocr_data = pytesseract.image_to_data(
                        variant_image,
                        lang=self.languages,
                        output_type=pytesseract.Output.DICT
                    )
                except Exception as e:
                    logger.warning(f"OCR falló con variante '{variant_name}': {e}")
                    continue

                detections = self._process_ocr_data(
                    ocr_data, variant_image.size, scale=scale
                )

                # Filtrar por confianza mínima. Las variantes preprocesadas
                # exigen un poco más de confianza para evitar falsos positivos
                # de textos de la pantalla/fondo (tamaños, nombres de archivo).
                min_confidence = (
                    self.confidence_threshold
                    if variant_name == "original"
                    else max(self.confidence_threshold, 80)
                )
                filtered = [
                    d for d in detections
                    if d.confidence >= min_confidence
                ]
                if not filtered:
                    continue

                # Agrupar detecciones cercanas (pueden ser la misma factura)
                grouped = self._group_nearby_detections(filtered)
                score = (len(grouped), sum(d.confidence for d in grouped))
                if score > best_score:
                    best_score = score
                    best_detections = grouped
                    best_variant = variant_name
                    logger.info(
                        f"Detectadas {len(grouped)} facturas potenciales "
                        f"(variante: {variant_name})"
                    )

                # Resultado claro (varias facturas con buena confianza o una
                # sola con confianza muy alta): no hace falta seguir probando.
                if (
                    len(grouped) >= 2
                    and min(d.confidence for d in grouped) >= 80
                ) or any(d.confidence >= 90 for d in grouped):
                    break

            if best_detections:
                logger.info(
                    f"Usando variante '{best_variant}' con "
                    f"{len(best_detections)} factura(s)"
                )
                return best_detections

            logger.info("Detectadas 0 facturas potenciales")
            return []

        except Exception as e:
            logger.error(f"Error en OCR: {e}")
            return []

    def _build_ocr_variants(
        self, image: Image.Image
    ) -> list[tuple[str, Image.Image, float]]:
        """
        Genera versiones de la imagen para intentar OCR en orden de prioridad.

        Cada variante es (nombre, imagen, escala). La escala indica cuánto se
        redujo la imagen respecto al original para poder reconvertir las
        coordenadas detectadas a la imagen original.
        """
        variants: list[tuple[str, Image.Image, float]] = [("original", image, 1.0)]

        try:
            gray = cv2.cvtColor(
                np.array(image.convert("RGB")), cv2.COLOR_RGB2GRAY
            )
        except Exception as e:
            logger.warning(f"No se pudieron generar variantes de imagen: {e}")
            return variants

        h, w = gray.shape[:2]

        # 1) Umbral adaptativo (maneja sombras e iluminación desigual).
        # Si la imagen es muy grande se reduce primero: además de acelerar el
        # OCR, elimina ruido/moiré de fotos de pantallas y resalta el texto.
        max_dim = max(h, w)
        scale = min(1.0, 1536 / max_dim) if max_dim > 1536 else 1.0
        if scale < 1.0:
            gray_small = cv2.resize(
                gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
            )
        else:
            gray_small = gray

        blurred_small = cv2.GaussianBlur(gray_small, (5, 5), 0)
        adaptive = cv2.adaptiveThreshold(
            blurred_small, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            51, 8
        )
        variants.append(("adaptativo", Image.fromarray(adaptive), scale))

        # 2) Realce de nitidez y contraste
        blurred_soft = cv2.GaussianBlur(gray, (0, 0), 3)
        sharpened = cv2.addWeighted(gray, 1.5, blurred_soft, -0.5, 0)
        variants.append(("realce", Image.fromarray(sharpened), 1.0))

        # 3) Umbral adaptativo a resolución original con bloque proporcional
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        block_size = max(15, int(min(h, w) * 0.06))
        if block_size % 2 == 0:
            block_size += 1
        adaptive_full = cv2.adaptiveThreshold(
            blurred, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            block_size, 15
        )
        variants.append(("adaptativo completo", Image.fromarray(adaptive_full), 1.0))

        # 4) Ecualización de contraste local (CLAHE)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
        variants.append(("clahe", Image.fromarray(clahe), 1.0))

        return variants

    def _process_ocr_data(
        self,
        ocr_data: dict,
        image_size: tuple[int, int],
        scale: float = 1.0
    ) -> list[InvoiceDetection]:
        """Procesa los datos brutos de Tesseract y extrae detecciones de 8 dígitos."""
        detections = []
        n_boxes = len(ocr_data["text"])

        for i in range(n_boxes):
            text = ocr_data["text"][i].strip()
            conf = float(ocr_data["conf"][i]) if ocr_data["conf"][i] != "-1" else 0

            # Buscar números de 8 dígitos en el texto. Se descartan los que
            # forman parte de nombres de archivo/códigos con guiones, como
            # "IMG-20261231-WA0006" (ese 20261231 no es una factura).
            matches = []
            for m in self.INVOICE_PATTERN.finditer(text):
                start, end = m.span()
                before = text[start - 1] if start > 0 else ""
                after = text[end] if end < len(text) else ""
                if before == "-" or after == "-":
                    continue
                matches.append(m.group())

            for match in matches:
                # Convertir coordenadas de la variante (posiblemente reducida)
                # a coordenadas de la imagen original
                x = int(round(ocr_data["left"][i] / scale))
                y = int(round(ocr_data["top"][i] / scale))
                w = int(round(ocr_data["width"][i] / scale))
                h = int(round(ocr_data["height"][i] / scale))

                # Validar que la región tenga tamaño razonable
                if w < 50 or h < 20:
                    continue

                detection = InvoiceDetection(
                    number=match,
                    x=x,
                    y=y,
                    width=w,
                    height=h,
                    confidence=conf,
                    text_context=text
                )
                detections.append(detection)
                logger.debug(f"Detectado: {match} en ({x},{y}) conf={conf:.1f}")

        return detections

    def _group_nearby_detections(
        self,
        detections: list[InvoiceDetection],
        distance_threshold: int = 100
    ) -> list[InvoiceDetection]:
        """
        Agrupa detecciones que están cerca entre sí (misma factura).
        Retorna una detección representativa por grupo.
        """
        if not detections:
            return []

        # Ordenar por posición Y (top to bottom), luego X
        detections.sort(key=lambda d: (d.y, d.x))

        groups = []
        current_group = [detections[0]]

        for detection in detections[1:]:
            # Verificar si está cerca del último del grupo actual
            last = current_group[-1]
            dx = abs(detection.center[0] - last.center[0])
            dy = abs(detection.center[1] - last.center[1])

            if dx < distance_threshold and dy < distance_threshold:
                current_group.append(detection)
            else:
                groups.append(current_group)
                current_group = [detection]

        groups.append(current_group)

        # Seleccionar la mejor detección de cada grupo (mayor confianza)
        result = []
        for group in groups:
            best = max(group, key=lambda d: d.confidence)
            # Expandir bounding box para cubrir todo el grupo
            min_x = min(d.x for d in group)
            min_y = min(d.y for d in group)
            max_x = max(d.x + d.width for d in group)
            max_y = max(d.y + d.height for d in group)

            best.x = min_x
            best.y = min_y
            best.width = max_x - min_x
            best.height = max_y - min_y

            result.append(best)

        return result

    def extract_full_text(self, image: Image.Image) -> str:
        """Extrae todo el texto de la imagen (para debugging)."""
        try:
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            return pytesseract.image_to_string(image, lang=self.languages)
        except Exception as e:
            logger.error(f"Error extrayendo texto completo: {e}")
            return ""