# app/modulos/alertas/whatsapp.py  —  Equipo E4
# Cliente MUY pequeño de la WhatsApp Cloud API de Meta. Usa solo la biblioteca estándar (urllib).
#
# Modos (WHATSAPP_MODO en el .env):
#   simulado  -> no se conecta a Meta; escribe el mensaje en la terminal. Para practicar en clase.
#   texto     -> mensaje libre. SOLO LLEGA si ese teléfono le escribió al número de prueba en las últimas 24 h.
#   plantilla -> plantilla aprobada (WHATSAPP_PLANTILLA). Llega siempre. "hello_world" ya viene aprobada.
import json
import urllib.error
import urllib.request

from flask import current_app

VERSION_GRAPH = "v23.0"   # la versión que muestra Meta en "API Setup"; cámbiala si allá dice otra

def enviar(telefono, texto, parametros=()):
    """Manda un mensaje. Devuelve (ok, detalle). NUNCA lanza excepciones: el que llama decide qué hacer."""
    cfg = current_app.config
    modo = cfg.get("WHATSAPP_MODO", "simulado")

    if modo == "simulado":
        current_app.logger.warning("[WhatsApp simulado] a %s: %s", telefono, texto)
        print(f"[WhatsApp simulado] a {telefono}: {texto}", flush=True)
        return True, "simulado"

    if not cfg.get("WHATSAPP_TOKEN") or not cfg.get("WHATSAPP_PHONE_ID"):
        return False, "Faltan WHATSAPP_TOKEN o WHATSAPP_PHONE_ID en el .env"

    cuerpo = {"messaging_product": "whatsapp", "to": telefono}
    if modo == "plantilla":
        plantilla = {"name": cfg["WHATSAPP_PLANTILLA"], "language": {"code": cfg["WHATSAPP_IDIOMA"]}}
        if parametros and cfg["WHATSAPP_PLANTILLA"] != "hello_world":   # hello_world no lleva variables
            plantilla["components"] = [{"type": "body",
                                        "parameters": [{"type": "text", "text": str(p)} for p in parametros]}]
        cuerpo.update(type="template", template=plantilla)
    else:
        cuerpo.update(type="text", text={"body": texto})

    peticion = urllib.request.Request(
        f"https://graph.facebook.com/{VERSION_GRAPH}/{cfg['WHATSAPP_PHONE_ID']}/messages",
        data=json.dumps(cuerpo).encode(), method="POST",
        headers={"Authorization": f"Bearer {cfg['WHATSAPP_TOKEN']}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=10) as respuesta:
            datos = json.loads(respuesta.read().decode())
        return True, datos["messages"][0]["id"]          # wamid.… = Meta lo aceptó
    except urllib.error.HTTPError as error:              # Meta contestó con un error (token vencido, número no permitido…)
        try:
            detalle = json.loads(error.read().decode())["error"]
            return False, f"{detalle.get('code')}: {detalle.get('message')}"
        except Exception:                                # noqa: BLE001
            return False, f"HTTP {error.code}"
    except Exception as error:                           # noqa: BLE001  sin internet, tiempo agotado…
        return False, f"Sin conexión con Meta: {error}"