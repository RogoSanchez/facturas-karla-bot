"""Módulo para reenviar facturas procesadas al grupo destino."""
import io
import logging
from typing import Optional
from PIL import Image
from telegram import Bot, InputFile
from telegram.error import TelegramError

from config import config
from utils.helpers import image_to_bytes, get_timestamp

logger = logging.getLogger(__name__)


class Forwarder:
    """Maneja el envío de facturas recortadas al grupo destino."""

    def __init__(self, bot: Bot):
        self.bot = bot
        self.target_group_id = config.target_group_id

    async def send_invoice(
        self,
        image: Image.Image,
        invoice_number: str,
        caption: Optional[str] = None
    ) -> bool:
        """
        Envía una factura recortada al grupo destino.

        Args:
            image: Imagen recortada de la factura
            invoice_number: Número de factura detectado (8 dígitos)
            caption: Texto opcional adicional

        Returns:
            True si se envió correctamente
        """
        try:
            # Convertir imagen a bytes
            img_bytes = image_to_bytes(image, format="JPEG", quality=85)

            # Preparar caption
            if caption is None:
                caption = (
                    f"📄 Factura detectada\n"
                    f"🔢 Número: {invoice_number}\n"
                    f"🕐 {get_timestamp()}"
                )

            # Enviar como documento (mejor calidad) y como foto (vista previa)
            await self.bot.send_document(
                chat_id=self.target_group_id,
                document=InputFile(
                    io.BytesIO(img_bytes),
                    filename=f"factura_{invoice_number}_{get_timestamp()}.jpg"
                ),
                caption=caption,
                disable_notification=False
            )

            logger.info(f"Factura {invoice_number} enviada al grupo {self.target_group_id}")
            return True

        except TelegramError as e:
            logger.error(f"Error de Telegram enviando factura {invoice_number}: {e}")
            return False
        except Exception as e:
            logger.error(f"Error inesperado enviando factura {invoice_number}: {e}")
            return False

    async def send_multiple_invoices(
        self,
        images: list[Image.Image],
        invoice_numbers: list[str]
    ) -> dict[str, bool]:
        """
        Envía múltiples facturas al grupo destino.

        Args:
            images: Lista de imágenes recortadas
            invoice_numbers: Lista de números de factura correspondientes

        Returns:
            Diccionario con número de factura -> éxito (True/False)
        """
        results = {}

        for image, number in zip(images, invoice_numbers):
            success = await self.send_invoice(image, number)
            results[number] = success

            # Pequeña pausa para no saturar la API
            import asyncio
            await asyncio.sleep(0.5)

        success_count = sum(1 for v in results.values() if v)
        logger.info(f"Enviadas {success_count}/{len(results)} facturas al grupo destino")

        return results

    async def send_summary(
        self,
        total_detected: int,
        total_sent: int,
        invoice_numbers: list[str]
    ) -> bool:
        """Envía un resumen del procesamiento al grupo destino."""
        try:
            text = (
                f"📊 <b>Resumen de procesamiento</b>\n\n"
                f"🔍 Facturas detectadas: {total_detected}\n"
                f"✅ Facturas enviadas: {total_sent}\n"
                f"📋 Números: {', '.join(invoice_numbers) if invoice_numbers else 'Ninguno'}"
            )

            await self.bot.send_message(
                chat_id=self.target_group_id,
                text=text,
                parse_mode="HTML"
            )
            return True
        except Exception as e:
            logger.error(f"Error enviando resumen: {e}")
            return False