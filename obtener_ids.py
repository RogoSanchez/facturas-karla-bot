#!/usr/bin/env python3
"""Muestra los Chat ID de los chats/grupos donde está el bot.

Uso:
    python obtener_ids.py <BOT_TOKEN>

Pasos:
1. Añade el bot a los grupos (mejor como administrador).
2. Si no es administrador, envía /start@NombreDeTuBot en cada grupo.
3. Ejecuta este script y espera unos segundos (Ctrl+C para salir).

No requiere dependencias externas: usa solo la librería estándar.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def api_call(token: str, method: str, params: dict | None = None, timeout: int = 40) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.load(response)


def main() -> int:
    if len(sys.argv) != 2:
        print("Uso: python obtener_ids.py <BOT_TOKEN>")
        return 1

    token = sys.argv[1].strip()
    if not token:
        print("❌ El token está vacío")
        return 1

    try:
        me = api_call(token, "getMe", timeout=15)
    except urllib.error.HTTPError as e:
        print(f"❌ Token inválido o error de Telegram (HTTP {e.code})")
        return 1
    except Exception as e:
        print(f"❌ No se pudo conectar con Telegram: {e}")
        return 1

    if not me.get("ok"):
        print(f"❌ Telegram respondió: {me.get('description', me)}")
        return 1

    bot_username = me["result"].get("username", "")
    print(f"✅ Bot: @{bot_username}")
    print()
    print("Añade el bot a tus grupos y envía /start@" + bot_username + " en cada uno")
    print("(o hazlo administrador para que reciba todos los mensajes).")
    print("Esperando mensajes... pulsa Ctrl+C para salir.\n")

    offset = None
    seen: set[int] = set()

    try:
        while True:
            params = {"timeout": 25, "allowed_updates": json.dumps([
                "message", "edited_message", "channel_post", "my_chat_member"
            ])}
            if offset is not None:
                params["offset"] = offset

            try:
                data = api_call(token, "getUpdates", params)
            except urllib.error.HTTPError as e:
                if e.code == 409:
                    print("⚠️  El bot está ejecutándose en otro sitio (getUpdates da conflicto).")
                    print("   Detén esa instancia o usa @userinfobot para obtener los IDs.")
                    return 1
                print(f"⚠️  Error temporal de Telegram (HTTP {e.code}); reintentando...")
                time.sleep(3)
                continue
            except Exception as e:
                print(f"⚠️  Error temporal: {e}; reintentando...")
                time.sleep(3)
                continue

            for update in data.get("result", []):
                offset = update["update_id"] + 1
                event = (
                    update.get("message")
                    or update.get("edited_message")
                    or update.get("channel_post")
                    or update.get("my_chat_member")
                    or {}
                )
                chat = event.get("chat") or {}
                chat_id = chat.get("id")
                if chat_id is None:
                    continue

                name = (
                    chat.get("title")
                    or chat.get("username")
                    or chat.get("first_name")
                    or "sin nombre"
                )
                kind = chat.get("type", "?")
                if chat_id in seen:
                    continue
                seen.add(chat_id)
                print(f"📌 {kind}: {name} -> {chat_id}")

    except KeyboardInterrupt:
        print("\n👋 Saliendo.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
