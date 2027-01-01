# Bot de Telegram para Facturas 🤖📄

Bot que recibe fotos con múltiples facturas, detecta números de 8 dígitos mediante OCR, recorta cada factura y la envía a otro grupo de Telegram.

## Características

- 🔍 **Detección OCR**: Usa Tesseract para leer texto en imágenes
- 🔢 **Patrón 8 dígitos**: Busca números de factura típicos (8 dígitos consecutivos)
- ✂️ **Recorte inteligente**: Si hay una sola factura envía la foto completa; si hay varias, recorta el marco de cada factura entera
- 📤 **Reenvío automático**: Envía cada factura recortada al grupo destino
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

### 4. IDs de Grupos
Para obtener el ID de un grupo:
1. Añade el bot al grupo
2. Envía un mensaje en el grupo
3. Reenvía ese mensaje a [@userinfobot](https://t.me/userinfobot)
4. Te responderá con el `Chat ID` (empieza por `-100`)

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

# Grupo donde se reciben fotos (opcional, 0 = cualquiera)
SOURCE_GROUP_ID=-1001234567890

# Grupo donde se envían facturas recortadas (obligatorio)
TARGET_GROUP_ID=-1009876543210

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

El bot estará escuchando. Envía fotos al grupo origen (o al bot en privado) y procesará las facturas.

## Despliegue en la nube

El proyecto incluye `Dockerfile`, `render.yaml`, `fly.toml` y `.railwayignore` para
desplegarlo como worker en Railway, Render o Fly.io. Sigue la guía paso a paso en
[`DEPLOY.md`](DEPLOY.md).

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
│   └── forwarder.py     # Envío a grupo destino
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

### El bot no responde en grupos
- El bot debe ser **admin** en el grupo origen
- Verifica que `SOURCE_GROUP_ID` sea correcto (incluye el `-100`)
- Los bots no ven mensajes de otros bots por defecto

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