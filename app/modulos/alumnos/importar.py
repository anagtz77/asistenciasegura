# app/modulos/alumnos/importar.py  —  Módulo de la maestra: Alumnos
# Lee el archivo que sube Control Escolar (Excel .xlsx o .csv), revisa cada renglón
# y arma la plantilla vacía para descargar. No escribe en la BD: eso lo hace consultas_alumnos.
import csv
import io
import re
import unicodedata

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from . import consultas_alumnos as q
from .validaciones import limpiar_clave, limpiar_datos, validar_datos

# Columnas de la plantilla, en orden: (encabezado, ancho, ejemplo)
COLUMNAS = (
    ("no_control", 14, "24261013"),
    ("nombre", 18, "Mariana"),
    ("apellidos", 24, "Gómez Pineda"),
    ("curp", 22, "GOPM080512MMCNRR09"),
    ("grupo", 9, "501"),
    ("tutor_nombre", 26, "Rocío Pineda Luna"),
    ("tutor_whatsapp", 16, "5512345678"),
)
ENCABEZADOS = [c[0] for c in COLUMNAS]
# Otras formas de escribir el encabezado del número de control (por si usan un Excel propio)
SINONIMOS = {"no_de_control": "no_control", "num_control": "no_control", "num_de_control": "no_control",
             "numero_de_control": "no_control", "numero_control": "no_control", "matricula": "no_control"}
MAXIMO_RENGLONES = 1500                 # el plantel tiene ~512 alumnos; con esto sobra
MAXIMO_BYTES = 3 * 1024 * 1024          # 3 MB

# Lo que dice cada campo en los mensajes de error
NOMBRE_CAMPO = {"matricula": "No. de control", "nombre": "Nombre", "apellidos": "Apellidos", "curp": "CURP",
                "grupo": "Grupo", "tutor_nombre": "Tutor", "tutor_telefono": "WhatsApp del tutor"}


class ArchivoInvalido(Exception):
    """El archivo completo no se puede usar (formato, columnas, tamaño). El mensaje es para el usuario."""


def _normalizar(encabezado):
    """'  Tutor WhatsApp ' / 'No. de Control' -> 'tutor_whatsapp' / 'no_control'."""
    texto = unicodedata.normalize("NFD", str(encabezado or "").strip().lower())
    texto = "".join(letra for letra in texto if unicodedata.category(letra) != "Mn")   # quita acentos
    texto = "_".join(re.sub(r"[^a-z0-9]+", " ", texto).split())
    return SINONIMOS.get(texto, texto)


def _renglones_xlsx(contenido):
    try:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    except Exception as error:  # noqa: BLE001  (openpyxl lanza varios tipos)
        raise ArchivoInvalido("No se pudo abrir el Excel. Guárdelo como .xlsx e inténtelo de nuevo.") from error
    hoja = libro.worksheets[0]
    return [["" if celda is None else celda for celda in fila] for fila in hoja.iter_rows(values_only=True)]


def _renglones_csv(contenido):
    for codificacion in ("utf-8-sig", "cp1252"):      # Excel en Windows guarda el CSV en cp1252
        try:
            texto = contenido.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ArchivoInvalido("No se pudo leer el CSV. Guárdelo como 'CSV UTF-8' desde Excel.")
    primera_linea = texto.splitlines()[0] if texto else ""
    separador = ";" if primera_linea.count(";") > primera_linea.count(",") else ","
    return list(csv.reader(io.StringIO(texto), delimiter=separador))


def leer_archivo(archivo):
    """Regresa una lista de diccionarios {encabezado: valor}, uno por renglón con datos,
    junto con su número de renglón en el archivo (para decirle al usuario dónde está el error)."""
    if not archivo or not archivo.filename:
        raise ArchivoInvalido("Seleccione un archivo.")
    nombre = archivo.filename.lower()
    contenido = archivo.read(MAXIMO_BYTES + 1)
    if len(contenido) > MAXIMO_BYTES:
        raise ArchivoInvalido("El archivo pesa más de 3 MB. Revise que sea solo la lista de alumnos.")
    if nombre.endswith(".xlsx"):
        renglones = _renglones_xlsx(contenido)
    elif nombre.endswith(".csv"):
        renglones = _renglones_csv(contenido)
    else:
        raise ArchivoInvalido("El archivo debe ser .xlsx (Excel) o .csv.")

    if not renglones:
        raise ArchivoInvalido("El archivo está vacío.")
    encabezados = [_normalizar(e) for e in renglones[0]]
    faltan = [e for e in ENCABEZADOS if e not in encabezados]
    if faltan:
        raise ArchivoInvalido("Faltan estas columnas en el primer renglón: " + ", ".join(faltan)
                              + ". Use la plantilla para no equivocarse.")

    filas = []
    for numero, renglon in enumerate(renglones[1:], start=2):
        valores = {encabezados[i]: renglon[i] for i in range(min(len(encabezados), len(renglon)))}
        if all(str(valores.get(e, "")).strip() == "" for e in ENCABEZADOS):
            continue                                   # renglón vacío: se ignora
        filas.append((numero, valores))
    if not filas:
        raise ArchivoInvalido("El archivo no trae alumnos: solo tiene los encabezados.")
    if len(filas) > MAXIMO_RENGLONES:
        raise ArchivoInvalido(f"El archivo trae {len(filas)} renglones; el máximo es {MAXIMO_RENGLONES}.")
    return filas


def revisar(filas):
    """Revisa cada renglón contra las reglas de formato y contra la BD.
    Regresa (listos, errores):
      listos  -> datos limpios + grupo_id, para importar_alumnos()
      errores -> [{"renglon": 5, "alumno": "...", "mensajes": ["CURP: ...", ...]}]"""
    grupos = q.grupos_por_clave()
    matriculas_bd, curps_bd = q.matriculas_y_curps_existentes()
    vistas_matricula, vistas_curp = {}, {}            # para detectar repetidos DENTRO del archivo
    listos, errores = [], []

    for numero, valores in filas:
        datos = limpiar_datos({**valores, "matricula": valores.get("no_control"),
                               "tutor_telefono": valores.get("tutor_whatsapp")})
        problemas = validar_datos(datos)
        mensajes = [f"{NOMBRE_CAMPO[campo]}: {texto}" for campo, texto in problemas.items()]

        clave_grupo = limpiar_clave(valores.get("grupo"))
        grupo_id = grupos.get(clave_grupo)
        if not grupo_id:
            mensajes.append(f"Grupo: no existe el grupo «{clave_grupo or '(vacío)'}» en el sistema.")

        if "matricula" not in problemas:
            if datos["matricula"] in matriculas_bd:
                mensajes.append("No. de control: ese alumno ya está registrado en el sistema.")
            elif datos["matricula"] in vistas_matricula:
                mensajes.append(f"No. de control: está repetido en el renglón {vistas_matricula[datos['matricula']]}.")
            vistas_matricula.setdefault(datos["matricula"], numero)
        if "curp" not in problemas:
            if datos["curp"] in curps_bd:
                mensajes.append("CURP: ya la tiene otro alumno registrado.")
            elif datos["curp"] in vistas_curp:
                mensajes.append(f"CURP: está repetida en el renglón {vistas_curp[datos['curp']]}.")
            vistas_curp.setdefault(datos["curp"], numero)

        if mensajes:
            nombre = f"{datos['nombre']} {datos['apellidos']}".strip() or "(sin nombre)"
            errores.append({"renglon": numero, "alumno": nombre, "mensajes": mensajes})
        else:
            listos.append({**datos, "grupo_id": grupo_id, "grupo": clave_grupo})
    return listos, errores


def plantilla_xlsx(claves_grupo):
    """Arma en memoria el Excel vacío con los encabezados y una hoja 'Instrucciones'
    (con un renglón de ejemplo, para que no se importe por error). La columna grupo trae una lista desplegable con los grupos que existen."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Alumnos"
    hoja.append(ENCABEZADOS)
    for indice, (_, ancho, _) in enumerate(COLUMNAS, start=1):
        celda = hoja.cell(row=1, column=indice)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="7A1F3D")
        hoja.column_dimensions[celda.column_letter].width = ancho
    for fila in range(2, MAXIMO_RENGLONES + 2):        # No. de control, CURP, grupo y WhatsApp como TEXTO
        for columna in ("A", "D", "E", "G"):
            hoja[f"{columna}{fila}"].number_format = "@"
    if claves_grupo:
        lista = DataValidation(type="list", formula1='"' + ",".join(claves_grupo) + '"', allow_blank=True)
        lista.error = "Elija un grupo de la lista."
        hoja.add_data_validation(lista)
        lista.add(f"E2:E{MAXIMO_RENGLONES + 1}")
    hoja.freeze_panes = "A2"

    ayuda = libro.create_sheet("Instrucciones")
    for linea in (
        "Cómo llenar la plantilla",
        "",
        "1. En la hoja Alumnos escriba un alumno por renglón, a partir del renglón 2.",
        "2. No cambie ni borre los encabezados del renglón 1.",
        "3. no_control: el número de control, de 5 a 20 números o letras, sin espacios.",
        "4. curp: los 18 caracteres de la CURP.",
        "5. grupo: elíjalo de la lista. Si falta un grupo, primero debe darse de alta en el sistema.",
        "6. tutor_whatsapp: los 10 dígitos del celular, sin +52 ni espacios.",
        "7. Si dos hermanos tienen el mismo tutor, escriba el mismo WhatsApp: el sistema lo reconoce.",
        "8. Guarde como .xlsx y súbalo en Alumnos → Importar.",
        "",
        "Si un solo renglón tiene error, no se importa NINGUNO: el sistema le dice cuáles corregir.",
    ):
        ayuda.append([linea])
    ayuda.append([])
    ayuda.append(["Ejemplo de un renglón bien llenado:"])
    ayuda.append(ENCABEZADOS)
    ayuda.append([c[2] for c in COLUMNAS])
    ayuda["A1"].font = Font(bold=True, size=14)
    for indice, (_, ancho, _) in enumerate(COLUMNAS, start=1):
        ayuda.cell(row=ayuda.max_row - 1, column=indice).font = Font(bold=True)
        ayuda.column_dimensions[ayuda.cell(row=1, column=indice).column_letter].width = max(ancho, 14)

    salida = io.BytesIO()
    libro.save(salida)
    salida.seek(0)
    return salida
