# Despliegue del bot en la nube

El bot usa **long polling** (no abre puertos ni necesita dominio), así que en la nube debe
ejecutarse como **worker** (proceso siempre encendido), no como servicio web.

Archivos de despliegue ya incluidos en el proyecto:

| Archivo | Para qué sirve |
|---|---|
| `Dockerfile` | Imagen con Python 3.12, Tesseract (`spa` + `eng`), OpenCV y el bot |
| `.dockerignore` | Evita subir `venv/`, `.env`, fotos y archivos basura a la imagen |
| `docker-compose.yml` | Probar la imagen en local antes de desplegar |
| `.railwayignore` | Evita subir archivos innecesarios con Railway CLI |
| `render.yaml` | Blueprint de Render (Background Worker con Docker) |
| `fly.toml` | Configuración de Fly.io (worker sin puertos públicos, 1 GB RAM) |

> **Importante:** en la nube las variables de entorno se configuran en el panel de cada
> plataforma. **No subas nunca tu archivo `.env`** (ya está en `.gitignore` y `.dockerignore`).

---

## 1. Consigue las credenciales

### 1.1 Token del bot (`BOT_TOKEN`)

1. Abre Telegram y habla con [@BotFather](https://t.me/BotFather).
2. Envía `/newbot`, elige un nombre y un usuario que termine en `bot`.
3. Copia el token (formato `123456789:ABCdef...`). Es un secreto: no lo compartas ni lo
   escribas en el chat.

### 1.2 Añade el bot a los dos grupos

1. Crea (o usa) el **grupo origen** (donde se envían las fotos) y el **grupo destino**
   (donde se reciben las facturas recortadas).
2. Añade el bot a ambos grupos.
3. Hazlo **administrador en los dos grupos**. Es lo más fiable: si el bot no es admin,
   Telegram puede ocultarle las fotos de los grupos (modo privacidad).

### 1.3 Obtén los IDs de los grupos (`SOURCE_GROUP_ID` y `TARGET_GROUP_ID`)

Los IDs de grupo empiezan por `-100`, por ejemplo `-1001234567890`.

**Opción A (recomendada): script incluido.** Con el bot añadido a los grupos y sin ninguna
instancia del bot ejecutándose:

```bash
./venv/bin/python obtener_ids.py TU_TOKEN
```

Envía `/start@NombreDeTuBot` en cada grupo (si el bot es admin, basta con añadirlo) y el
script mostrará el chat y su ID. Pulsa `Ctrl+C` para salir.

**Opción B:** añade [@RawDataBot](https://t.me/RawDataBot) o [@getidsbot](https://t.me/getidsbot)
al grupo, mira el ID que publica y vuelve a expulsarlo.

Anota:

- `BOT_TOKEN`: el token de BotFather.
- `SOURCE_GROUP_ID`: ID del grupo origen (si lo dejas en `0`, el bot acepta fotos de
  cualquier chat donde esté).
- `TARGET_GROUP_ID`: ID del grupo destino (obligatorio).

---

## 2. Opción recomendada: Railway

Railway construye directamente el `Dockerfile` y ejecuta el worker sin pedir puertos.

1. Instala la CLI y entra con tu cuenta:

   ```bash
   bash <(curl -fsSL railway.com/install.sh)
   # alternativa: npm i -g @railway/cli
   railway login
   ```

2. Crea el proyecto y el servicio en esta carpeta:

   ```bash
   cd "/home/rogo/Programming/Python/Trabajo Maria"
   railway init
   ```

3. Configura las variables (sustituye por tus valores reales):

   ```bash
   railway variable set BOT_TOKEN=123456789:ABCdef...
   railway variable set SOURCE_GROUP_ID=-1001234567890
   railway variable set TARGET_GROUP_ID=-1009876543210
   ```

   Opcionales (ya tienen valores por defecto):

   ```bash
   railway variable set OCR_LANGUAGES=spa+eng
   railway variable set OCR_CONFIDENCE_THRESHOLD=60
   railway variable set CROP_PADDING=20
   railway variable set MIN_INVOICE_SIZE=200x200
   ```

4. Despliega:

   ```bash
   railway up
   ```

   Verás los logs de construcción y el arranque. Para seguirlos después:

   ```bash
   railway logs
   ```

5. En el panel de Railway (`railway open`):
   - **No** generes un dominio público (`Settings → Networking → Public Networking` debe
     quedar desactivado).
   - En `Settings → Deploy`, deja la política de reinicio en **On Failure** (o **Always**).
   - Railway detecta el `Dockerfile` automáticamente.
   - Si cambias variables en el panel, haz **Redeploy** (o `railway up`).

Railway suele tener crédito de prueba y luego requiere plan de pago; consulta los precios
actuales antes de desplegar.

---

## 3. Opción Render (Background Worker)

El proyecto ya está subido al repositorio privado
[`RogoSanchez/facturas-karla-bot`](https://github.com/RogoSanchez/facturas-karla-bot) y
`render.yaml` está en la raíz. El worker usa el plan `0.5c-512mb`, que cuesta
**$7/mes** (los Background Workers de Render no tienen plan gratuito; el plan `free` solo
aplica a web services, Postgres y Key Value). Si necesitas más memoria, el plan `1c-2g`
cuesta $25/mes.

1. Entra en [Render](https://dashboard.render.com) con tu cuenta de GitHub (`RogoSanchez`)
   y añade un método de pago en **Billing** si te lo pide.
2. Pulsa **New → Blueprint**.
3. Conecta GitHub si aún no lo has hecho y da acceso al repositorio
   `facturas-karla-bot`. Selecciónalo y deja la rama `main` y el archivo `render.yaml`.
4. Render mostrará el recurso `bot-facturas` y te pedirá los valores de `BOT_TOKEN`,
   `SOURCE_GROUP_ID` y `TARGET_GROUP_ID` (están como `sync: false`). Cópialos de tu archivo
   `.env` local; no los pegues en ningún chat.
5. Pulsa **Deploy Blueprint** y espera a que termine la construcción de la imagen Docker
   (unos minutos; instala Tesseract y OpenCV).
6. En **Logs** del worker deben aparecer `Bot inicializado correctamente` e
   `Iniciando polling...`. Si hay un error, revisa la tabla de problemas comunes.

> Nota: también puedes usar la CLI de Render (`render login`, `render blueprints create`),
> pero el flujo del panel es el más sencillo para la primera vez.

---

## 4. Opción Fly.io

1. Instala `flyctl` y entra:

   ```bash
   curl -L https://fly.io/install.sh | sh
   fly auth login
   ```

2. Edita `fly.toml` y cambia `app = "bot-facturas-telegram"` por un nombre único (por
   ejemplo `bot-facturas-tunombre`). Opcionalmente cambia `primary_region` (`mad` = Madrid).

3. Guarda los secretos (no van en `fly.toml`):

   ```bash
   cd "/home/rogo/Programming/Python/Trabajo Maria"
   fly secrets set BOT_TOKEN=123456789:ABCdef... SOURCE_GROUP_ID=-1001234567890 TARGET_GROUP_ID=-1009876543210
   ```

4. Despliega y mira los logs:

   ```bash
   fly deploy
   fly logs
   fly status
   ```

   El `fly.toml` ya define el proceso `worker = "python -u main.py"`, sin servicios HTTP ni
   puertos públicos, con reinicio automático y 1 GB de RAM. Si quieres abaratar, cambia
   `memory = "1gb"` por `memory = "512mb"` y vuelve a desplegar (vigila que no se quede sin
   memoria con fotos grandes).

Fly.io tiene plan gratuito limitado; revisa los precios actuales.

---

## 5. Comprobación final

1. Abre un chat privado con el bot y envía `/start`: debe responder con la bienvenida.
2. En el **grupo origen**, envía una foto con facturas.
3. El bot responderá `🔄 Procesando facturas...` y luego el resumen; las facturas deben
   llegar al **grupo destino**.
4. Envía `/stats` para ver los contadores.
5. Si algo falla, revisa los logs (`railway logs`, panel de Render o `fly logs`) y consulta
   la sección de problemas del `README.md`.

---

## 6. Problemas comunes en la nube

| Síntoma | Causa probable | Solución |
|---|---|---|
| `Conflict: terminated by other getUpdates request` | Hay otra instancia del bot corriendo con el mismo token (por ejemplo, `python main.py` en tu máquina) | Detén la otra instancia; solo puede haber una |
| El bot no ve las fotos del grupo | No es administrador y tiene el modo privacidad activo | Hazlo administrador del grupo o desactiva la privacidad con `/setprivacy` en BotFather |
| No puede enviar al grupo destino | El bot no está en ese grupo o el ID es incorrecto | Añádelo al grupo y verifica `TARGET_GROUP_ID` (empieza por `-100`) |
| El proceso se reinicia o muere con fotos grandes | Falta memoria (OOM) | Sube a 1 GB de RAM en la plataforma |
| `BOT_TOKEN no está configurado` | Faltan variables en la plataforma | Configúralas en el panel y redeploy |
| La imagen no compila por Tesseract | Plataforma que no usa el `Dockerfile` | Fuerza el builder Docker / selecciona `runtime: docker` |

---

## 7. Probar la imagen en local (opcional)

Con Docker instalado y un `.env` real creado a partir de `.env.example`:

```bash
docker compose up --build -d
docker compose logs -f
```

Para detenerlo: `docker compose down`. Recuerda que no puede estar corriendo a la vez que la
instancia en la nube (mismo token).
