# Bot de Telegram para Facturas 🤖📄

Bot que recibe fotos con múltiples facturas, detecta números de 8 dígitos mediante OCR, recorta cada factura y te las devuelve como mensajes con el número en la descripción.

## Características

- 🔍 **Detección OCR**: Usa Tesseract para leer texto en imágenes
- 🔢 **Patrón 8 dígitos**: Busca números de factura típicos (8 dígitos consecutivos)
- ✂️ **Recorte inteligente**: Si hay una sola factura envía la foto completa; si hay varias, recorta el marco de cada factura entera
- 📤 **Respuesta directa**: Devuelve cada factura recortada al mismo chat, con su número en la descripción
- 📊 **Estadísticas**: Comando `/stats` para ver contadores
- 🖼️ **Soporta fotos y documentos**: Funciona con imágenes enviadas como foto o como archivo

## Requisitos Previos

### 1. Python 3.12+
```bash
python3 --version
```

### 2. Tesseract OCR
**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng
```

**Arch Linux / CachyOS:**
```bash
sudo pacman -S tesseract tesseract-data-spa tesseract-data-eng
```

**macOS:**
```bash
brew install tesseract tesseract-lang
```

**Windows:**
Descargar instalador de: https://github.com/UB-Mannheim/tesseract/wiki

### 3. Token de Bot de Telegram
1. Habla con [@BotFather](https://t.me/BotFather)
2. Crea un bot nuevo: `/newbot`
3. Copia el token que te dé

### 4. Uso
No necesitas grupos ni IDs: habla directamente con el bot en un chat privado y envíale la foto.

## Instalación

```bash
# Clonar/entrar al directorio
cd /home/rogo/Programming/Python/Trabajo\ Maria

# Crear entorno virtual
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# Instalar dependencias
pip install -r requirements.txt

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tus valores
```

## Configuración (.env)

```env
# Token del bot (obligatorio)
BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ

# Ruta a tesseract (solo si no está en PATH)
# TESSERACT_PATH=/usr/bin/tesseract

# Idiomas OCR (spa+eng = español + inglés)
OCR_LANGUAGES=spa+eng

# Umbral confianza OCR (0-100)
OCR_CONFIDENCE_THRESHOLD=60

# Padding al recortar (píxeles)
CROP_PADDING=20

# Tamaño mínimo de factura (anchoxalto)
MIN_INVOICE_SIZE=200x200
```

## Uso

```bash
# Activar entorno virtual
source venv/bin/activate

# Ejecutar bot
python main.py
```

El bot estará escuchando. Envía una foto al bot en privado y te devolverá cada factura recortada con su número en la descripción.

## Despliegue en la nube

El proyecto incluye `Dockerfile`, `start.sh`, `render.yaml`, `fly.toml` y `.railwayignore`
para desplegarlo como worker en HOKAS (gratis), Railway, Render o Fly.io. Sigue la guía paso
a paso en [`DEPLOY.md`](DEPLOY.md).

## Comandos del Bot

| Comando | Descripción |
|---------|-------------|
| `/start` | Mensaje de bienvenida e instrucciones |
| `/help` | Ayuda detallada |
| `/stats` | Estadísticas de uso |

## Estructura del Proyecto

```
trabajo_maria/
├── main.py              # Punto de entrada
├── config.py            # Configuración centralizada
├── requirements.txt     # Dependencias Python
├── .env.example         # Plantilla de configuración
├── .env                 # Tu configuración (no commitear)
├── bot/
│   ├── __init__.py
│   ├── handlers.py      # Handlers de Telegram
│   └── sender.py        # Envío de facturas recortadas al chat
├── ocr/
│   ├── __init__.py
│   └── processor.py     # Procesamiento OCR
├── image/
│   ├── __init__.py
│   └── processor.py     # Recorte de imágenes
└── utils/
    ├── __init__.py
    └── helpers.py       # Funciones auxiliares
```

## Solución de Problemas

### "No se detectaron números de 8 dígitos"
- Asegúrate de que la foto esté bien iluminada y enfocada
- Los números deben ser claramente legibles
- Prueba bajando `OCR_CONFIDENCE_THRESHOLD` a 40-50
- Verifica que `OCR_LANGUAGES` incluya el idioma correcto

### Error de Tesseract
```bash
# Verificar instalación
tesseract --version
tesseract --list-langs  # Debe mostrar spa y eng
```

### El bot no responde
- Escríbele en un **chat privado** (busca `@facturasKarlaBot`) y envía la foto ahí
- Si lo usas en un grupo, el bot debe ser **admin** o tener el modo privacidad desactivado
  (`/setprivacy` en BotFather); los bots no ven mensajes de otros bots por defecto
- Revisa los logs: debe aparecer `Recibida foto de ... bytes de chat ...`

### Facturas se recortan mal
- Ajusta `CROP_PADDING` (más padding = recorte más grande)
- Ajusta `MIN_INVOICE_SIZE` si las facturas son muy pequeñas/grandes
- Las facturas deben estar separadas sobre un fondo que contraste con el papel
- Si no se encuentra el contorno de cada hoja, se reparte la imagen por mitades entre los números detectados

## Desarrollo

### Ejecutar tests
```bash
python -m unittest discover -s tests -v
```

Los tests no requieren Tesseract ni conexión a Telegram (usan mocks y una imagen sintética).

### Formateo de código
```bash
black .
ruff check .
```

## Licencia

MIT - Úsalo libremente para tu trabajo.

---

**Nota**: Este bot procesa imágenes localmente. No sube fotos a servicios externos. El OCR se ejecuta en tu máquina con Tesseract.