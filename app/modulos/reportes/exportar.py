# app/modulos/reportes/exportar.py
# Equipo E5: Convierte el diccionario del reporte en PDF o Excel.
from io import BytesIO
from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from app.comun.tiempo import ahora
from .calculos import ESTATUS, LETRA, enmascarar, hhmm, texto_porcentaje

GUINDA = (94, 22, 48)
GRIS = (239, 233, 227)
COLORES_XLSX = {
    "Puntual": "E3F1E8",
    "Retardo": "FDF0D9",
    "Falta": "FBE4E2",
    "Falta justificada": "E2ECF6",
    "Salida anticipada": "EEE6F5",
}


def _latin1(texto):
    return str(texto).replace("–", "-").replace("•", "*").encode("latin-1", "replace").decode("latin-1")


class _PDF(FPDF):
    titulo = ""
    subtitulo = ""

    def header(self):
        self.set_fill_color(*GUINDA)
        self.set_font("Helvetica", "B", 13)
        self.rect(0, 0, self.w, 18, "F")
        self.set_text_color(255, 255, 255)
        self.set_xy(10, 4)
        self.cell(0, 6, _latin1("AsistenciaSegura · CECYTEM Villa del Carbón"))
        self.set_font("Helvetica", "", 9)
        self.set_xy(10, 10)
        self.cell(0, 5, _latin1(self.subtitulo))
        self.set_text_color(43, 27, 34)
        self.set_xy(10, 24)
        self.set_font("Helvetica", "B", 15)
        self.cell(0, 8, _latin1(self.titulo), new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(107, 90, 96)
        self.cell(0, 6, _latin1(f"Generado el {ahora().strftime('%d/%m/%Y %H:%M')} · Página {self.page_no()}/{{nb}}"), align="R")


def _dibujar_encabezado_tabla(pdf, encabezados, anchos, alineacion):
    pdf.set_fill_color(*GUINDA)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8)
    for enc, ancho, alin in zip(encabezados, anchos, alineacion):
        pdf.cell(ancho, 7, _latin1(enc), border=0, align=alin, fill=True)
    pdf.ln()


def _tabla_pdf(pdf, encabezados, filas, anchos, alineacion=None):
    if alineacion is None:
        alineacion = ["L"] * len(encabezados)

    _dibujar_encabezado_tabla(pdf, encabezados, anchos, alineacion)

    for idx, fila in enumerate(filas):
        if pdf.get_y() + 7 > pdf.page_break_trigger:
            pdf.add_page()
            _dibujar_encabezado_tabla(pdf, encabezados, anchos, alineacion)

        relleno = True if idx % 2 == 1 else False
        pdf.set_fill_color(*GRIS)          # renglones alternos en gris claro (si no, se quedan guinda)
        pdf.set_text_color(43, 27, 34)
        pdf.set_font("Helvetica", "", 8)
        for val, ancho, alin in zip(fila, anchos, alineacion):
            pdf.cell(ancho, 6.5, _latin1(val), border=0, align=alin, fill=relleno)
        pdf.ln()


def _nuevo_pdf(titulo, subtitulo, horizontal):
    pdf = _PDF(orientation="L" if horizontal else "P", unit="mm", format="Letter")
    pdf.titulo, pdf.subtitulo = titulo, subtitulo
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    return pdf


def _rango(r):
    return f"Del {r['desde'].strftime('%d/%m/%Y')} al {r['hasta'].strftime('%d/%m/%Y')}"


def pdf_grupo(r):
    g = r["grupo"]
    subtitulo = f"{g['carrera']} · Turno {g['turno']} · {_rango(r)}"
    pdf = _nuevo_pdf(f"Reporte de asistencia · Grupo {g['nombre']}", subtitulo, horizontal=True)

    tot = r["totales"]
    pdf.set_font("Helvetica", "", 9)
    resumen_txt = f"Asistencia del grupo: {texto_porcentaje(tot['porcentaje'])}   ·   Retardos: {tot['Retardo']}   ·   Faltas: {tot['Falta']}"
    pdf.cell(0, 6, _latin1(resumen_txt), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    encabezados = ["Matrícula", "Alumno", "Puntual", "Retardo", "Falta", "Justificada", "Salida ant.", "% asistencia", ""]
    anchos = [24, 68, 20, 20, 20, 24, 24, 28, 31]
    alineacion = ["L", "L", "C", "C", "C", "C", "C", "C", "C"]

    filas = []
    for f in r["filas"]:
        filas.append([
            f["matricula"],
            f["nombre_completo"],
            f["Puntual"],
            f["Retardo"],
            f["Falta"],
            f["Falta justificada"],
            f["Salida anticipada"],
            texto_porcentaje(f["porcentaje"]),
            "EN RIESGO" if f["en_riesgo"] else "",
        ])

    _tabla_pdf(pdf, encabezados, filas, anchos, alineacion)
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(0, 6, _latin1(f"Alumnos en riesgo (3 faltas o más): {len(r['alumnos_riesgo'])}"), new_x="LMARGIN", new_y="NEXT")

    if r["columnas_dias"]:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, _latin1("Detalle por día (P Puntual · R Retardo · F Falta · J Justificada · S Salida anticipada)"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

        enc_dias = ["Alumno"] + [c["etiqueta"] for c in r["columnas_dias"]]
        ancho_dia = min(16, max(10, int(190 / len(r["columnas_dias"]))))
        anchos_dias = [68] + [ancho_dia] * len(r["columnas_dias"])
        alin_dias = ["L"] + ["C"] * len(r["columnas_dias"])

        filas_dias = [[f["nombre_completo"]] + [d["letra"] for d in f["dias"]] for f in r["filas"]]
        _tabla_pdf(pdf, enc_dias, filas_dias, anchos_dias, alin_dias)

    return bytes(pdf.output())


def pdf_alumno(r):
    a = r["alumno"]
    nombre = f"{a['nombre']} {a['apellidos']}"
    subtitulo = f"Matrícula {a['matricula']} · Grupo {a['grupo']} · {a['carrera']} · {_rango(r)}"
    pdf = _nuevo_pdf(f"Reporte individual · {nombre}", subtitulo, horizontal=False)

    c = r["conteo"]
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, _latin1(f"Tutor: {r['tutor']} ({enmascarar(a.get('telefono_whatsapp'))})"), new_x="LMARGIN", new_y="NEXT")
    stats = f"Asistencia: {texto_porcentaje(r['porcentaje'])}  ·  Puntual {c['Puntual']}  ·  Retardo {c['Retardo']}  ·  Falta {c['Falta']}  ·  Justificada {c['Falta justificada']}  ·  Salida anticipada {c['Salida anticipada']}"
    pdf.cell(0, 6, _latin1(stats), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    enc_hist = ["Fecha", "Día", "Entrada", "Salida", "Estatus", "Origen"]
    anchos_hist = [28, 18, 24, 24, 56, 45]
    alin_hist = ["L", "C", "C", "C", "L", "L"]
    filas_hist = [
        [h["fecha"].strftime("%d/%m/%Y"), h["dia_nombre"], hhmm(h["hora_entrada"]), hhmm(h["hora_salida"]), h["estatus"], h["origen"] or "-"]
        for h in r["historial"]
    ]
    _tabla_pdf(pdf, enc_hist, filas_hist, anchos_hist, alin_hist)

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _latin1("Avisos de WhatsApp al tutor"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    if r["avisos"]:
        enc_av = ["Fecha y hora", "Tipo", "Envío"]
        anchos_av = [65, 65, 65]
        filas_av = [
            [av["fecha_hora_envio"].strftime("%d/%m/%Y %H:%M") if av["fecha_hora_envio"] else "-", av["tipo"], av["estatus_envio"]]
            for av in r["avisos"]
        ]
        _tabla_pdf(pdf, enc_av, filas_av, anchos_av, ["L", "L", "L"])
    else:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6, _latin1("Sin avisos registrados en el periodo."), new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


_DELGADO = Side(style="thin", color="DDD3CB")
_BORDE = Border(left=_DELGADO, right=_DELGADO, top=_DELGADO, bottom=_DELGADO)


def _hoja(ws, titulo, subtitulo, encabezados, filas, anchos, colorear_col=None):
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    ws["A1"] = titulo
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="5E1630")
    ws["A2"] = subtitulo
    ws["A2"].font = Font(name="Calibri", size=10, color="6B5A60")

    fila_enc = 4
    fill_guinda = PatternFill(start_color="5E1630", end_color="5E1630", fill_type="solid")
    font_enc = Font(name="Calibri", size=10, bold=True, color="FFFFFF")

    for col_idx, enc in enumerate(encabezados, start=1):
        celda = ws.cell(row=fila_enc, column=col_idx, value=enc)
        celda.fill = fill_guinda
        celda.font = font_enc
        celda.alignment = Alignment(horizontal="center" if col_idx > 2 else "left", vertical="center")
        celda.border = _BORDE

    ws.freeze_panes = f"A{fila_enc + 1}"

    for r_idx, fila in enumerate(filas, start=fila_enc + 1):
        es_total = (fila[0] == "TOTAL")
        for c_idx, val in enumerate(fila, start=1):
            celda = ws.cell(row=r_idx, column=c_idx, value=val)
            celda.border = _BORDE
            celda.font = Font(name="Calibri", size=10, bold=es_total)
            celda.alignment = Alignment(horizontal="center" if c_idx > 2 else "left", vertical="center")

            if isinstance(val, float):
                celda.number_format = "0.0%"

            if colorear_col and c_idx in colorear_col and val in COLORES_XLSX:
                hex_color = COLORES_XLSX[val]
                celda.fill = PatternFill(start_color=hex_color, end_color=hex_color, fill_type="solid")

    for col_idx, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = ancho


def excel_grupo(r):
    wb = Workbook()
    ws_res = wb.active
    ws_res.title = "Resumen"

    g = r["grupo"]
    titulo = f"Reporte de asistencia · Grupo {g['nombre']}"
    subtitulo = f"{g['carrera']} · Turno {g['turno']} · {_rango(r)}"

    enc_res = ["Matrícula", "Alumno", "Puntual", "Retardo", "Falta", "Falta justificada", "Salida anticipada", "% asistencia", "En riesgo"]
    anchos_res = [15, 34, 12, 12, 12, 18, 18, 15, 13]

    filas_res = []
    for f in r["filas"]:
        pct_num = (f["porcentaje"] / 100.0) if f["porcentaje"] is not None else "-"
        filas_res.append([f["matricula"], f["nombre_completo"], f["Puntual"], f["Retardo"], f["Falta"], f["Falta justificada"], f["Salida anticipada"], pct_num, "Sí" if f["en_riesgo"] else ""])

    tot = r["totales"]
    pct_tot = (tot["porcentaje"] / 100.0) if tot["porcentaje"] is not None else "-"
    filas_res.append(["TOTAL", "", tot["Puntual"], tot["Retardo"], tot["Falta"], tot["Falta justificada"], tot["Salida anticipada"], pct_tot, ""])

    _hoja(ws_res, titulo, subtitulo, enc_res, filas_res, anchos_res)

    if r["columnas_dias"]:
        ws_dias = wb.create_sheet(title="Detalle por día")
        enc_dias = ["Matrícula", "Alumno"] + [c["etiqueta"] for c in r["columnas_dias"]]
        anchos_dias = [15, 34] + [18] * len(r["columnas_dias"])
        cols_colorear = set(range(3, 3 + len(r["columnas_dias"])))

        filas_dias = [[f["matricula"], f["nombre_completo"]] + [d["estatus"] or "-" for d in f["dias"]] for f in r["filas"]]
        _hoja(ws_dias, titulo, subtitulo, enc_dias, filas_dias, anchos_dias, colorear_col=cols_colorear)

    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


def excel_alumno(r):
    wb = Workbook()
    ws = wb.active
    ws.title = "Historial"

    a = r["alumno"]
    nombre = f"{a['nombre']} {a['apellidos']}"
    titulo = f"Reporte individual · {nombre}"
    subtitulo = f"Matrícula {a['matricula']} · Grupo {a['grupo']} · Tutor: {r['tutor']} ({enmascarar(a.get('telefono_whatsapp'))}) · {_rango(r)}"

    enc = ["Fecha", "Día", "Entrada", "Salida", "Estatus", "Origen"]
    anchos = [15, 10, 12, 12, 22, 15]
    filas = [[h["fecha"].strftime("%d/%m/%Y"), h["dia_nombre"], hhmm(h["hora_entrada"]), hhmm(h["hora_salida"]), h["estatus"], h["origen"] or "-"] for h in r["historial"]]
    _hoja(ws, titulo, subtitulo, enc, filas, anchos, colorear_col={5})

    ws_av = wb.create_sheet(title="Avisos WhatsApp")
    enc_av = ["Fecha y hora", "Tipo", "Envío", "Mensaje"]
    anchos_av = [20, 20, 15, 65]
    filas_av = [[av["fecha_hora_envio"].strftime("%d/%m/%Y %H:%M") if av["fecha_hora_envio"] else "-", av["tipo"], av["estatus_envio"], av["mensaje"]] for av in r["avisos"]]
    _hoja(ws_av, f"Avisos de WhatsApp · {nombre}", subtitulo, enc_av, filas_av, anchos_av)

    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


# ---------------------------------------------------------------- Cierre del día

def _subtitulo_cierre(r):
    return f"{r['dia_nombre'].capitalize()} {r['fecha'].strftime('%d/%m/%Y')} · {r['alcance']}"


def _filas_grupos_cierre(r, como_numero):
    """Renglones de la tabla por grupo (con TOTAL al final). como_numero: % como 0.95 (Excel) o texto (PDF)."""
    def pct(valor):
        if valor is None:
            return "-"
        return valor / 100.0 if como_numero else texto_porcentaje(valor)

    filas = []
    for g in r["grupos"]:
        filas.append([g["grupo"], g["carrera"], g["esperados"], *[g[e] for e in ESTATUS],
                      g["Sin registro"], pct(g["porcentaje"])])
    t = r["totales"]
    filas.append(["TOTAL", "", t["esperados"], *[t[e] for e in ESTATUS], t["Sin registro"], pct(t["porcentaje"])])
    return filas


def pdf_cierre(r):
    pdf = _nuevo_pdf("Cierre del día", _subtitulo_cierre(r), horizontal=True)
    t = r["totales"]
    pdf.set_font("Helvetica", "", 9)
    resumen = (f"Asistencia: {texto_porcentaje(t['porcentaje'])} ({t['presentes']} de {t['esperados']} con clase)   ·   "
               f"Retardos: {t['Retardo']}   ·   Salidas anticipadas: {t['Salida anticipada']}   ·   "
               f"Faltas: {t['Falta']}   ·   Justificadas: {t['Falta justificada']}")
    pdf.cell(0, 6, _latin1(resumen), new_x="LMARGIN", new_y="NEXT")
    if r["sin_registro"]:
        pdf.set_text_color(160, 90, 0)
        pdf.cell(0, 6, _latin1(f"Sin registro: {len(r['sin_registro'])} alumno(s) que tenían clase no pasaron su credencial "
                               "(el turno no estaba cerrado)."), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(43, 27, 34)
    pdf.ln(2)

    encabezados = ["Grupo", "Carrera", "Con clase", "Puntual", "Retardo", "Falta", "Justificada", "Salida ant.", "Sin registro", "% asist."]
    anchos = [18, 58, 20, 20, 20, 18, 22, 22, 24, 22]
    alineacion = ["L", "L"] + ["C"] * 8
    _tabla_pdf(pdf, encabezados, _filas_grupos_cierre(r, como_numero=False), anchos, alineacion)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _latin1(f"Incidencias ({len(r['incidencias'])})"), new_x="LMARGIN", new_y="NEXT")
    if r["incidencias"]:
        filas = [[a["matricula"], a["nombre_completo"], a["grupo"], a["estatus"], hhmm(a["hora_entrada"]), hhmm(a["hora_salida"])]
                 for a in r["incidencias"]]
        _tabla_pdf(pdf, ["No. de control", "Alumno", "Grupo", "Incidencia", "Entrada", "Salida"], filas,
                   [30, 90, 20, 50, 26, 26], ["L", "L", "L", "L", "C", "C"])
    else:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 6, _latin1("Sin retardos, salidas anticipadas ni faltas."), new_x="LMARGIN", new_y="NEXT")

    if r["sin_registro"]:
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, _latin1(f"Sin registro ({len(r['sin_registro'])})"), new_x="LMARGIN", new_y="NEXT")
        filas = [[a["matricula"], a["nombre_completo"], a["grupo"]] for a in r["sin_registro"]]
        _tabla_pdf(pdf, ["No. de control", "Alumno", "Grupo"], filas, [30, 90, 20], ["L", "L", "L"])

    pdf.ln(4)
    pdf.set_font("Helvetica", "", 8.5)
    avisos = " · ".join(f"{k} {v}" for k, v in sorted(r["avisos"].items())) or "ninguno"
    pdf.cell(0, 6, _latin1(f"Avisos de WhatsApp a tutores ese día: {avisos}."), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def excel_cierre(r):
    wb = Workbook()
    titulo, subtitulo = "Cierre del día", _subtitulo_cierre(r)

    ws = wb.active
    ws.title = "Por grupo"
    enc = ["Grupo", "Carrera", "Con clase", "Puntual", "Retardo", "Falta", "Falta justificada", "Salida anticipada", "Sin registro", "% asistencia"]
    _hoja(ws, titulo, subtitulo, enc, _filas_grupos_cierre(r, como_numero=True), [10, 28, 11, 11, 11, 11, 17, 18, 13, 14])

    ws_inc = wb.create_sheet(title="Incidencias")
    filas = [[a["matricula"], a["nombre_completo"], a["grupo"], a["estatus"], hhmm(a["hora_entrada"]), hhmm(a["hora_salida"])]
             for a in r["incidencias"]]
    _hoja(ws_inc, f"{titulo} · Incidencias", subtitulo, ["No. de control", "Alumno", "Grupo", "Incidencia", "Entrada", "Salida"],
          filas, [16, 34, 10, 20, 11, 11], colorear_col={4})

    if r["sin_registro"]:
        ws_sin = wb.create_sheet(title="Sin registro")
        filas = [[a["matricula"], a["nombre_completo"], a["grupo"]] for a in r["sin_registro"]]
        _hoja(ws_sin, f"{titulo} · Sin registro", subtitulo, ["No. de control", "Alumno", "Grupo"], filas, [16, 34, 10])

    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()
