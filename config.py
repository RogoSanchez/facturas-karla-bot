"""Configuración centralizada del bot."""
import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()


@dataclass
class Config:
    """Configuración de la aplicación."""

    # Telegram
    bot_token: str
    source_group_id: int
    target_group_id: int

    # OCR
    tesseract_path: str | None
    ocr_languages: str
    ocr_confidence_threshold: int

    # Procesamiento de imágenes
    crop_padding: int
    min_invoice_width: int
    min_invoice_height: int

    @classmethod
    def from_env(cls) -> "Config":
        """Crea configuración desde variables de entorno."""
        bot_token = os.getenv("BOT_TOKEN")
        if not bot_token:
            raise ValueError("BOT_TOKEN no está configurado en .env")

        source_group_id = int(os.getenv("SOURCE_GROUP_ID", "0"))
        target_group_id = int(os.getenv("TARGET_GROUP_ID", "0"))

        if target_group_id == 0:
            raise ValueError("TARGET_GROUP_ID no está configurado en .env")

        tesseract_path = os.getenv("TESSERACT_PATH") or None
        ocr_languages = os.getenv("OCR_LANGUAGES", "spa+eng")
        ocr_confidence_threshold = int(os.getenv("OCR_CONFIDENCE_THRESHOLD", "60"))
        crop_padding = int(os.getenv("CROP_PADDING", "20"))

        # Parsear MIN_INVOICE_SIZE (formato: "anchoxalto")
        min_size_str = os.getenv("MIN_INVOICE_SIZE", "200x200")
        try:
            min_width, min_height = map(int, min_size_str.lower().split("x"))
        except ValueError:
            min_width, min_height = 200, 200

        return cls(
            bot_token=bot_token,
            source_group_id=source_group_id,
            target_group_id=target_group_id,
            tesseract_path=tesseract_path,
            ocr_languages=ocr_languages,
            ocr_confidence_threshold=ocr_confidence_threshold,
            crop_padding=crop_padding,
            min_invoice_width=min_width,
            min_invoice_height=min_height,
        )


# Instancia global de configuración
config = Config.from_env()