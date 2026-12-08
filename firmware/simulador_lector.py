# firmware/simulador_lector.py
# Equipo E1 - Simulador del lector RFID

import argparse
import json
import urllib.error
import urllib.request

parser = argparse.ArgumentParser(
    description="Simulador del lector RFID de AsistenciaSegura"
)

parser.add_argument("uid", nargs="?", help="UID de la tarjeta en hexadecimal")
parser.add_argument("--carril", type=int, default=1)
parser.add_argument("--url", default="http://127.0.0.1:5000/api")
parser.add_argument(
    "--clave",
    default="clave-de-prueba-esp32",
    help="CLAVE_DISPOSITIVO del .env"
)
parser.add_argument(
    "--latido",
    action="store_true",
    help="Manda solo el latido del carril"
)

args = parser.parse_args()

if args.latido or not args.uid:
    ruta = "/latido"
    cuerpo = {"carril": args.carril}
else:
    ruta = "/lecturas"
    cuerpo = {"uid": args.uid, "carril": args.carril}

peticion = urllib.request.Request(
    args.url + ruta,
    data=json.dumps(cuerpo).encode(),
    method="POST",
    headers={
        "Content-Type": "application/json",
        "X-Clave-Dispositivo": args.clave
    }
)

try:
    with urllib.request.urlopen(peticion, timeout=15) as respuesta:
        codigo = respuesta.status
        texto = respuesta.read().decode()

except urllib.error.HTTPError as error:
    codigo = error.code
    texto = error.read().decode()

except urllib.error.URLError as error:
    raise SystemExit(
        f"Sin conexión con el servidor: {error.reason}"
    )

try:
    print(codigo, json.dumps(json.loads(texto), ensure_ascii=False))
except ValueError:
    print(codigo, texto)