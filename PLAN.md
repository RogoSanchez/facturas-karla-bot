# Plan de Implementación - Bot de Telegram para Facturas

## Objetivo
Crear un bot de Telegram que:
1. Reciba fotos con múltiples facturas
2. Use OCR para detectar números de 8 dígitos (números de factura)
3. Recorte/separe cada factura individual
4. Devuelva cada factura recortada como mensaje con su número en la descripción

## Arquitectura

### Componentes principales:
1. **Telegram Bot Handler** - Maneja mensajes, descarga fotos
2. **OCR Processor** - Extrae texto y detecta números de 8 dígitos
3. **Image Processor** - Recorta/separa facturas basado en detección
4. **Sender** - Devuelve las imágenes procesadas al chat con el número en la descripción

### Flujo de trabajo:
```
Usuario envía foto → Bot descarga → OCR detecta números de 8 dígitos
                    → Image Processor recorta facturas
                    → Bot devuelve cada recorte al mismo chat con su número
```

## Dependencias necesarias:
- `python-telegram-bot` - API de Telegram
- `pytesseract` + `tesseract-ocr` - OCR
- `opencv-python` - Procesamiento de imágenes
- `Pillow` - Manipulación de imágenes
- `python-dotenv` - Configuración

## Estructura de archivos:
```
trabajo_maria/
├── .env                    # Variables de entorno (tokens, IDs)
├── config.py              # Configuración centralizada
├── main.py                # Punto de entrada
├── bot/
│   ├── __init__.py
│   ├── handlers.py        # Handlers de Telegram
│   └── sender.py          # Envío de recortes al chat
├── ocr/
│   ├── __init__.py
│   └── processor.py       # Procesamiento OCR
├── image/
│   ├── __init__.py
│   └── processor.py       # Procesamiento de imágenes
└── utils/
    ├── __init__.py
    └── helpers.py         # Funciones auxiliares
```

## Configuración requerida (.env):
- `BOT_TOKEN` - Token del bot de Telegram
- `TESSERACT_PATH` - Ruta a tesseract (opcional, si no está en PATH)

## Detección de números de 8 dígitos:
- Patrón regex: `\b\d{8}\b`
- Buscar en resultados de OCR
- Asociar cada número a una región de la imagen

## Estrategia de recorte:
1. OCR con datos de posición (bounding boxes)
2. Agrupar detecciones cercanas en "facturas"
3. Recortar regiones con padding
4. Guardar/enviar cada recorte