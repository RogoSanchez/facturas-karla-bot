"""Funciones auxiliares varias."""
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from PIL import Image
import io


def setup_logging(level: int = logging.INFO) -> None:
    """Configura logging para la aplicación."""
    # Formato personalizado
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%H:%M:%S"
    )

    # Handler de consola
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    # Configurar root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.handlers = [console_handler]

    # Reducir verbosidad de librerías externas
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("telegram").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)


def save_image_bytes(image: Image.Image, filepath: Path, format: str = "JPEG", quality: int = 90) -> bool:
    """
    Guarda una imagen PIL en disco.

    Args:
        image: Imagen PIL a guardar
        filepath: Ruta de destino
        format: Formato de imagen (JPEG, PNG, etc.)
        quality: Calidad para JPEG (1-100)

    Returns:
        True si se guardó correctamente
    """
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)

        if format.upper() == "JPEG" and image.mode in ("RGBA", "LA", "P"):
            # Convertir a RGB para JPEG
            rgb_image = Image.new("RGB", image.size, (255, 255, 255))
            if image.mode == "P":
                image = image.convert("RGBA")
            if image.mode in ("RGBA", "LA"):
                rgb_image.paste(image, mask=image.split()[-1])
            else:
                rgb_image.paste(image)
            image = rgb_image

        image.save(filepath, format=format, quality=quality, optimize=True)
        return True
    except Exception as e:
        logging.getLogger(__name__).error(f"Error guardando imagen: {e}")
        return False


def get_timestamp() -> str:
    """Retorna timestamp actual formateado para nombres de archivo."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def image_to_bytes(image: Image.Image, format: str = "JPEG", quality: int = 90) -> bytes:
    """Convierte imagen PIL a bytes."""
    if format.upper() == "JPEG" and image.mode not in ("RGB", "L"):
        # JPEG no admite RGBA/P/LA: convertir sobre fondo blanco
        if image.mode == "P":
            image = image.convert("RGBA")
        if image.mode in ("RGBA", "LA"):
            background = Image.new("RGB", image.size, (255, 255, 255))
            background.paste(image, mask=image.split()[-1])
            image = background
        else:
            image = image.convert("RGB")

    buffer = io.BytesIO()
    image.save(buffer, format=format, quality=quality, optimize=True)
    buffer.seek(0)
    return buffer.getvalue()


def bytes_to_image(data: bytes) -> Optional[Image.Image]:
    """Convierte bytes a imagen PIL."""
    try:
        return Image.open(io.BytesIO(data))
    except Exception as e:
        logging.getLogger(__name__).error(f"Error cargando imagen desde bytes: {e}")
        return None


def format_file_size(size_bytes: int) -> str:
    """Formatea tamaño de archivo en formato legible."""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"