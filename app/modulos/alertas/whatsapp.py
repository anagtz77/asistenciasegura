#enviar(telefono, texto, parametros=()) regresa (ok, detalle) y nunca lanza excepciones

#POST a https://graph.facebook.com/{VERSION_GRAPH}/{WHATSAPP_PHONE_ID}/messages con 
#Authorization: Bearer <token>, {"messaging_product": "whatsapp", "to": telefono} y type: 
#"text" o type: "template". Si la plantilla no es hello_world, los parámetros van en components.

#Con urllib.request de la biblioteca estándar, así no se agrega otra dependencia. Espera máximo 10 s. 

#Respuesta correcta: messages[0].id (empieza con wamid.). Si Meta responde con error (HTTPError), se lee 
#error.code y error.message para mostrarlos; si no hay internet, "Sin conexión con Meta". 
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

VERSION_GRAPH = "v23.0"  # la versión que muestra Meta en "API Setup"; cámbiala si allá dice otra

def _construir_payload(modo, telefono, texto, parametros, plantilla, idioma):
    base = {
        "messaging_product": "whatsapp",
        "to": str(telefono).strip(),
    }

    if modo == "texto":
        return {
            **base,
            "type": "text",
            "text": {"body": texto},
        }

    if modo == "plantilla":
        template = {
            "name": plantilla,
            "language": {"code": idioma},
        }
        if plantilla != "hello_world" and parametros:
            template["components"] = [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(p)} for p in parametros],
                }
            ]
        return {
            **base,
            "type": "template",
            "template": template,
        }

    raise ValueError(f"Modo de WhatsApp no soportado: {modo}")


def enviar(telefono, texto, parametros=()):
    """Manda un mensaje. Devuelve (ok, detalle). NUNCA lanza excepciones: el que llama decide qué hacer."""
    try:
        cfg = current_app.config
        modo = (cfg.get("WHATSAPP_MODO") or "simulado").strip().lower()

        if modo == "simulado":
            print(f"[WHATSAPP SIMULADO] para={telefono} | params={list(parametros)} | texto={texto}")
            return True, "simulado"

        token = cfg.get("WHATSAPP_TOKEN", "").strip()
        phone_id = str(cfg.get("WHATSAPP_PHONE_ID", "")).strip()
        plantilla = (cfg.get("WHATSAPP_PLANTILLA") or "hello_world").strip()
        idioma = (cfg.get("WHATSAPP_IDIOMA") or ("en_US" if plantilla == "hello_world" else "es_MX")).strip()

        if not token or not phone_id:
            return False, "Falta WHATSAPP_TOKEN o WHATSAPP_PHONE_ID en la configuración"

        payload = _construir_payload(modo, telefono, texto, parametros, plantilla, idioma)
        url = f"https://graph.facebook.com/{VERSION_GRAPH}/{phone_id}/messages"
        data = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as resp:
            cuerpo = resp.read().decode("utf-8", errors="replace")
            datos = json.loads(cuerpo) if cuerpo else {}
            mensajes = datos.get("messages") or []
            wamid = mensajes[0].get("id") if mensajes else ""
            if wamid:
                return True, wamid
            return False, "Respuesta de Meta sin messages[0].id"

    except urllib.error.HTTPError as err:
        cuerpo_err = err.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(cuerpo_err)
            meta_err = err_json.get("error") or {}
            codigo = meta_err.get("code", err.code)
            mensaje = meta_err.get("message") or err.reason
            return False, f"HTTPError {codigo}: {mensaje}"
        except Exception:
            return False, f"HTTPError {err.code}: {err.reason}"

    except urllib.error.URLError:
        return False, "Sin conexión con Meta"

    except Exception as exc:
        return False, f"Error inesperado: {exc}"