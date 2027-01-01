"""Handlers de Telegram para el bot de facturas."""
import asyncio
import io
import logging
from telegram import Update, Message
from telegram.ext import (
    Application,
    MessageHandler,
    CommandHandler,
    ContextTypes,
    filters
)
from PIL import Image

from config import config
from ocr.processor import OCRProcessor
from image.processor import ImageProcessor
from bot.forwarder import Forwarder

logger = logging.getLogger(__name__)


class InvoiceBot:
    """Bot principal para procesar facturas."""

    def __init__(self, application: Application):
        self.app = application
        self.ocr = OCRProcessor()
        self.image_processor = ImageProcessor()
        self.forwarder = Forwarder(application.bot)
        self.stats = {"processed": 0, "sent": 0, "errors": 0}

    def _is_allowed_chat(self, chat_id: int) -> bool:
        """Verifica si el chat está permitido según SOURCE_GROUP_ID."""
        if config.source_group_id == 0:
            return True
        return chat_id == config.source_group_id

    async def handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Maneja mensajes con fotos."""
        message: Message = update.message

        if not self._is_allowed_chat(message.chat_id):
            logger.debug(f"Ignorando mensaje de chat {message.chat_id} (no es grupo origen)")
            return

        if not message.photo:
            return

        # Obtener la foto de mayor resolución
        photo = message.photo[-1]
        logger.info(f"Recibida foto de {photo.file_size} bytes de chat {message.chat_id}")

        status_msg = await message.reply_text("🔄 Procesando facturas...")

        try:
            file = await photo.get_file()
            img_bytes = await file.download_as_bytearray()
            image = Image.open(io.BytesIO(img_bytes))
            image.load()
            logger.info(f"Imagen cargada: {image.size}, modo: {image.mode}")
            await self._process_image(status_msg, image)
        except Exception as e:
            logger.exception("Error procesando foto")
            self.stats["errors"] += 1
            await status_msg.edit_text(f"❌ Error: {str(e)}")

    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Maneja documentos (imágenes enviadas como archivo)."""
        message: Message = update.message

        if not self._is_allowed_chat(message.chat_id):
            return

        if not message.document:
            return

        # Verificar que sea imagen
        mime_type = message.document.mime_type or ""
        if not mime_type.startswith("image/"):
            return

        logger.info(f"Recibido documento imagen: {message.document.file_name}")

        status_msg = await message.reply_text("🔄 Procesando documento...")

        try:
            file = await message.document.get_file()
            img_bytes = await file.download_as_bytearray()
            image = Image.open(io.BytesIO(img_bytes))
            image.load()
            logger.info(f"Imagen cargada: {image.size}, modo: {image.mode}")
            await self._process_image(status_msg, image)
        except Exception as e:
            logger.exception("Error procesando documento")
            self.stats["errors"] += 1
            await status_msg.edit_text(f"❌ Error: {str(e)}")

    async def _process_image(self, status_msg: Message, image: Image.Image) -> None:
        """Detecta, recorta y envía las facturas de una imagen."""
        # Procesar con OCR (en hilo aparte para no bloquear el event loop)
        await status_msg.edit_text("🔍 Detectando números de factura...")
        detections = await asyncio.to_thread(self.ocr.detect_invoices, image)

        if not detections:
            await status_msg.edit_text(
                "❌ No se detectaron números de 8 dígitos en la imagen.\n"
                "Intenta con una foto más clara o mejor iluminada."
            )
            self.stats["errors"] += 1
            return

        # Mostrar números detectados
        detected_numbers = [d.number for d in detections]
        if len(detections) == 1:
            status_text = (
                f"✅ Detectado 1 número: {detected_numbers[0]}\n"
                f"📤 Enviando la imagen completa (una sola factura)..."
            )
        else:
            status_text = (
                f"✅ Detectados {len(detections)} número(s): {', '.join(detected_numbers)}\n"
                f"✂️ Recortando cada factura completa..."
            )
        await status_msg.edit_text(status_text)

        # Recortar facturas (con una sola se conserva la imagen completa)
        cropped = await asyncio.to_thread(
            self.image_processor.crop_invoices, image, detections
        )

        if not cropped:
            await status_msg.edit_text("❌ Error al recortar las facturas.")
            self.stats["errors"] += 1
            return

        images = [c.image for c in cropped]
        numbers = [c.detection.number for c in cropped]

        # Enviar al grupo destino
        await status_msg.edit_text(f"📤 Enviando {len(images)} factura(s) al grupo destino...")
        results = await self.forwarder.send_multiple_invoices(images, numbers)

        sent_count = sum(1 for ok in results.values() if ok)
        await self.forwarder.send_summary(len(detections), sent_count, numbers)

        # Actualizar estadísticas
        self.stats["processed"] += 1
        self.stats["sent"] += sent_count

        # Respuesta final
        success_numbers = [n for n, ok in results.items() if ok]
        failed_numbers = [n for n, ok in results.items() if not ok]

        response = "✅ <b>Procesamiento completado</b>\n\n"
        response += f"📄 Facturas detectadas: {len(detections)}\n"
        response += f"📤 Facturas enviadas: {sent_count}\n"

        if success_numbers:
            response += f"✅ Enviadas: {', '.join(success_numbers)}\n"
        if failed_numbers:
            response += f"❌ Fallidas: {', '.join(failed_numbers)}\n"

        await status_msg.edit_text(response, parse_mode="HTML")

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Comando /start."""
        text = (
            "🤖 <b>Bot de Facturas</b>\n\n"
            "Envía una foto con múltiples facturas y yo:\n"
            "1. 🔍 Detectaré números de 8 dígitos (números de factura)\n"
            "2. ✂️ Recortaré cada factura individualmente\n"
            "3. 📤 Las enviaré al grupo destino configurado\n\n"
            "📋 <b>Comandos:</b>\n"
            "/start - Este mensaje\n"
            "/stats - Ver estadísticas\n"
            "/help - Ayuda detallada"
        )
        await update.message.reply_text(text, parse_mode="HTML")

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Comando /help."""
        text = (
            "📖 <b>Ayuda - Bot de Facturas</b>\n\n"
            "<b>¿Cómo funciona?</b>\n"
            "1. Envía una foto clara con varias facturas\n"
            "2. El bot usa OCR (Tesseract) para leer el texto\n"
            "3. Busca patrones de 8 dígitos consecutivos\n"
            "4. Recorta cada zona donde encuentra un número\n"
            "5. Envía cada recorte al grupo destino\n\n"
            "<b>Requisitos para mejor detección:</b>\n"
            "• Foto bien iluminada y enfocada\n"
            "• Facturas separadas visualmente\n"
            "• Números de factura legibles (8 dígitos)\n"
            "• Evita sombras y reflejos\n\n"
            "<b>Formatos soportados:</b>\n"
            "• Fotos (JPEG, PNG)\n"
            "• Documentos imagen\n\n"
            "<b>Comandos:</b>\n"
            "/start - Iniciar bot\n"
            "/stats - Estadísticas de uso\n"
            "/help - Esta ayuda"
        )
        await update.message.reply_text(text, parse_mode="HTML")

    async def cmd_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Comando /stats."""
        text = (
            f"📊 <b>Estadísticas del Bot</b>\n\n"
            f"📸 Fotos procesadas: {self.stats['processed']}\n"
            f"📤 Facturas enviadas: {self.stats['sent']}\n"
            f"❌ Errores: {self.stats['errors']}\n\n"
            f"⚙️ <b>Configuración:</b>\n"
            f"• Grupo origen: {config.source_group_id or 'Cualquiera'}\n"
            f"• Grupo destino: {config.target_group_id}\n"
            f"• Idiomas OCR: {config.ocr_languages}\n"
            f"• Umbral confianza: {config.ocr_confidence_threshold}%"
        )
        await update.message.reply_text(text, parse_mode="HTML")


def setup_handlers(application: Application) -> InvoiceBot:
    """Configura todos los handlers del bot."""
    bot = InvoiceBot(application)

    # Comandos
    application.add_handler(CommandHandler("start", bot.cmd_start))
    application.add_handler(CommandHandler("help", bot.cmd_help))
    application.add_handler(CommandHandler("stats", bot.cmd_stats))

    # Mensajes con fotos
    application.add_handler(MessageHandler(filters.PHOTO, bot.handle_photo))

    # Documentos imagen
    application.add_handler(MessageHandler(
        filters.Document.IMAGE,
        bot.handle_document
    ))

    logger.info("Handlers configurados")
    return bot
