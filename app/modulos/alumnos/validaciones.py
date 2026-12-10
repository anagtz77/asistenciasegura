# app/modulos/alumnos/validaciones.py  —  Módulo de la maestra: Alumnos
# En pantalla se llama "Número de control"; en la BD la columna sigue siendo alumno.matricula.
# Limpia y revisa los datos de un alumno y su tutor. Lo usan el formulario y la importación,
# así las dos formas de dar de alta aplican EXACTAMENTE las mismas reglas.
import re

PATRON_MATRICULA = re.compile(r"^[0-9A-Z]{5,20}$")
# CURP: 4 letras, fecha AAMMDD, sexo (H/M/X), 5 letras (estado + consonantes), 1 carácter y 1 dígito
PATRON_CURP = re.compile(r"^[A-Z]{4}\d{6}[HMX][A-Z]{5}[0-9A-Z]\d$")
PATRON_TELEFONO = re.compile(r"^\d{10}$")


def limpiar_texto(texto):
    """Quita espacios de más: '  Luis   Ángel ' -> 'Luis Ángel'."""
    return " ".join(str(texto or "").split())


def limpiar_clave(texto):
    """No. de control, CURP y grupo: sin espacios y en mayúsculas. Excel a veces manda 24261001.0"""
    texto = str(texto or "").strip().upper().replace(" ", "")
    if texto.endswith(".0") and texto[:-2].isdigit():
        texto = texto[:-2]
    return texto


def limpiar_telefono(texto):
    """'55 1234-5678', '(55)12345678', '5215512345678' -> '5512345678' (los 10 dígitos)."""
    texto = str(texto or "").strip()
    if texto.endswith(".0"):            # Excel guarda el número como 5512345678.0
        texto = texto[:-2]
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) == 13 and digitos.startswith("521"):
        digitos = digitos[3:]
    elif len(digitos) == 12 and digitos.startswith("52"):
        digitos = digitos[2:]
    return digitos


def telefono_para_bd(diez_digitos):
    """La BD guarda el formato que usa WhatsApp (E4): 521 + 10 dígitos."""
    return "521" + diez_digitos


def telefono_para_mostrar(telefono_bd):
    """'5215512345678' -> '5512345678' para ponerlo en el formulario."""
    return limpiar_telefono(telefono_bd)


def limpiar_datos(formulario):
    """Toma lo que llegó (del formulario o de un renglón del Excel) y lo deja limpio."""
    return {
        "matricula": limpiar_clave(formulario.get("matricula")),
        "nombre": limpiar_texto(formulario.get("nombre")),
        "apellidos": limpiar_texto(formulario.get("apellidos")),
        "curp": limpiar_clave(formulario.get("curp")),
        "tutor_nombre": limpiar_texto(formulario.get("tutor_nombre")),
        "tutor_telefono": limpiar_telefono(formulario.get("tutor_telefono")),
    }


def validar_datos(datos):
    """Revisa el FORMATO de cada campo. Regresa {campo: mensaje}; vacío si todo está bien.
    Lo que necesita la BD (No. de control o CURP repetidos, grupo que no existe) se revisa aparte."""
    errores = {}
    if not PATRON_MATRICULA.match(datos["matricula"]):
        errores["matricula"] = "El número de control lleva de 5 a 20 números o letras, sin espacios."
    if not datos["nombre"] or len(datos["nombre"]) > 60:
        errores["nombre"] = "Escriba el nombre (máximo 60 caracteres)."
    if not datos["apellidos"] or len(datos["apellidos"]) > 80:
        errores["apellidos"] = "Escriba los apellidos (máximo 80 caracteres)."
    if not PATRON_CURP.match(datos["curp"]):
        errores["curp"] = "La CURP son 18 caracteres, por ejemplo GOPM080512MMCNRR09."
    if not datos["tutor_nombre"] or len(datos["tutor_nombre"]) > 120:
        errores["tutor_nombre"] = "Escriba el nombre del padre, madre o tutor."
    if not PATRON_TELEFONO.match(datos["tutor_telefono"]):
        errores["tutor_telefono"] = "El WhatsApp son 10 dígitos, sin lada de país. Ejemplo: 5512345678."
    return errores
