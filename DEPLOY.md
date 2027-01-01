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

### 1.2 Uso del bot

No hacen falta grupos ni IDs: escríbele en un **chat privado** a tu bot y envíale la foto.
El bot te devolverá cada factura recortada con su número en la descripción. (En grupos
también funciona, pero el bot debe ser administrador o tener la privacidad desactivada.)

Anota:

- `BOT_TOKEN`: el token de BotFather.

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
4. Render mostrará el recurso `bot-facturas` y te pedirá el valor de `BOT_TOKEN`
   (está como `sync: false`). Cópialo de tu archivo `.env` local; no lo pegues en ningún chat.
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
   fly secrets set BOT_TOKEN=123456789:ABCdef...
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
2. Envía una foto con facturas en ese mismo chat privado.
3. El bot responderá `🔄 Procesando facturas...`, luego te enviará cada factura recortada
   con su número en la descripción y editará el estado con el resumen.
4. Envía `/stats` para ver los contadores.
5. Si algo falla, revisa los logs (`railway logs`, panel de Render o `fly logs`) y consulta
   la sección de problemas del `README.md`.

---

## 6. Problemas comunes en la nube

| Síntoma | Causa probable | Solución |
|---|---|---|
| `Conflict: terminated by other getUpdates request` | Hay otra instancia del bot corriendo con el mismo token (por ejemplo, `python main.py` en tu máquina) | Detén la otra instancia; solo puede haber una |
| El bot no ve las fotos del grupo | No es administrador y tiene el modo privacidad activo | Úsalo en chat privado, o hazlo administrador del grupo / desactiva la privacidad con `/setprivacy` en BotFather |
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
