#!/usr/bin/env python3
"""Punto de entrada principal del Bot de Facturas para Telegram."""
import sys
import asyncio
import logging
import signal
from pathlib import Path

# Asegurar que el directorio del proyecto esté en el path
sys.path.insert(0, str(Path(__file__).parent))

from telegram.ext import Application
from config import config
from bot.handlers import setup_handlers
from utils.helpers import setup_logging

# Configurar logging
setup_logging()
logger = logging.getLogger(__name__)


class InvoiceBotApp:
    """Aplicación principal del bot."""

    def __init__(self):
        self.application: Application | None = None
        self._shutdown_event = asyncio.Event()

    async def initialize(self) -> None:
        """Inicializa la aplicación de Telegram."""
        logger.info("Inicializando bot...")

        # Crear aplicación
        # Timeouts amplios: la conexión a la API de Telegram puede ser lenta
        # y los valores por defecto (5 s) cortan el long polling.
        self.application = (
            Application.builder()
            .token(config.bot_token)
            .connect_timeout(30)
            .read_timeout(30)
            .write_timeout(30)
            .pool_timeout(30)
            .get_updates_connect_timeout(30)
            .get_updates_read_timeout(30)
            .get_updates_write_timeout(30)
            .get_updates_pool_timeout(30)
            .build()
        )

        # Configurar handlers
        setup_handlers(self.application)

        # Inicializar
        await self.application.initialize()
        await self.application.start()

        logger.info("Bot inicializado correctamente")

    async def run_polling(self) -> None:
        """Ejecuta el bot en modo polling."""
        if not self.application:
            raise RuntimeError("Bot no inicializado")

        logger.info("Iniciando polling...")

        # Iniciar polling
        await self.application.updater.start_polling(
            allowed_updates=["message", "edited_message"],
            drop_pending_updates=True
        )
        logger.info("Polling iniciado correctamente")

        # Esperar señal de apagado
        await self._shutdown_event.wait()

        logger.info("Señal de apagado recibida")

    async def shutdown(self) -> None:
        """Apaga el bot graciosamente."""
        logger.info("Apagando bot...")

        if self.application:
            if self.application.updater and self.application.updater.running:
                await self.application.updater.stop()
            if self.application.running:
                await self.application.stop()
            await self.application.shutdown()

        logger.info("Bot apagado correctamente")

    def signal_handler(self, signum: int, frame) -> None:
        """Maneja señales del sistema."""
        logger.info(f"Señal {signum} recibida")
        self._shutdown_event.set()


async def main() -> int:
    """Función principal."""
    app = InvoiceBotApp()

    # Configurar manejadores de señales
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, app.signal_handler, sig, None)

    try:
        await app.initialize()
        await app.run_polling()
    except KeyboardInterrupt:
        logger.info("Interrupción por teclado")
    except Exception as e:
        logger.exception(f"Error fatal: {e}")
        return 1
    finally:
        await app.shutdown()

    return 0


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nBot detenido por el usuario")
        sys.exit(0)