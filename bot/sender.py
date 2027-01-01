"""Módulo para devolver las facturas recortadas al chat del usuario."""
import asyncio
import io
import logging
from typing import Optional

from PIL import Image
from telegram import Bot, InputFile, ReplyParameters
from telegram.error import TelegramError

from utils.helpers import image_to_bytes, get_timestamp

logger = logging.getLogger(__name__)


class InvoiceSender:
    """Envía las facturas recortadas como mensajes con el número en la descripción."""

    def __init__(self, bot: Bot):
        self.bot = bot

    async def send_invoice(
        self,
        image: Image.Image,
        invoice_number: str,
        chat_id: int,
        reply_to_message_id: Optional[int] = None
    ) -> bool:
        """
        Envía una factura recortada como foto al chat indicado.

        Args:
            image: Imagen recortada de la factura
            invoice_number: Número de factura detectado (8 dígitos)
            chat_id: Chat donde responder (normalmente el del mensaje original)
            reply_to_message_id: Mensaje al que responder (opcional)

        Returns:
            True si se envió correctamente
        """
        try:
            img_bytes = image_to_bytes(image, format="JPEG", quality=92)
            caption = f"📄 Número de factura: {invoice_number}"
            filename = f"factura_{invoice_number}_{get_timestamp()}.jpg"
            reply_parameters = (
                ReplyParameters(
                    message_id=reply_to_message_id,
                    allow_sending_without_reply=True
                )
                if reply_to_message_id is not None
                else None
            )

            try:
                await self.bot.send_photo(
                    chat_id=chat_id,
                    photo=InputFile(io.BytesIO(img_bytes), filename=filename),
                    caption=caption,
                    reply_parameters=reply_parameters
                )
            except TelegramError as e:
                # Si Telegram rechaza la foto (p. ej. demasiado grande), enviar como documento
                logger.warning(
                    f"send_photo falló para factura {invoice_number} ({e}); "
                    f"reintentando como documento"
                )
                await self.bot.send_document(
                    chat_id=chat_id,
                    document=InputFile(io.BytesIO(img_bytes), filename=filename),
                    caption=caption,
                    reply_parameters=reply_parameters
                )

            logger.info(
                f"Factura {invoice_number} devuelta al chat {chat_id}"
            )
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
        invoice_numbers: list[str],
        chat_id: int,
        reply_to_message_id: Optional[int] = None
    ) -> dict[str, bool]:
        """
        Envía múltiples facturas al chat indicado, una por mensaje.

        Args:
            images: Lista de imágenes recortadas
            invoice_numbers: Lista de números de factura correspondientes
            chat_id: Chat donde responder
            reply_to_message_id: Mensaje al que responder (opcional)

        Returns:
            Diccionario con número de factura -> éxito (True/False)
        """
        results = {}

        for image, number in zip(images, invoice_numbers):
            success = await self.send_invoice(
                image,
                number,
                chat_id=chat_id,
                reply_to_message_id=reply_to_message_id
            )
            results[number] = success

            # Pequeña pausa para no saturar la API
            await asyncio.sleep(0.3)

        success_count = sum(1 for v in results.values() if v)
        logger.info(f"Enviadas {success_count}/{len(results)} facturas al chat {chat_id}")

        return results
