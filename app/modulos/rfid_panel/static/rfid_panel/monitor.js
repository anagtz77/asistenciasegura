// app/modulos/rfid_panel/static/rfid_panel/monitor.js  —  Equipo E3
// Cada 2 segundos pide a la API de E2 los carriles y las lecturas nuevas, y al panel el resumen del día.
// Los textos se ponen con textContent / createElement (NUNCA innerHTML con datos):
// así un nombre con <script> no se ejecuta.
const INSIGNIA = {
  "Puntual": "insignia-puntual", "Retardo": "insignia-retardo", "Falta": "insignia-falta",
  "Falta justificada": "insignia-justificada", "Salida anticipada": "insignia-salida",
};
const ACCION = { entrada: "Entrada", salida: "Salida" };
const MAX_FILAS = 30;
const cajaCarriles = document.getElementById("carriles");
const cuerpo = document.getElementById("lecturas");
const resumen = document.getElementById("resumen");
const horaServidor = document.getElementById("hora-servidor");
let ultimoId = 0;

function nuevo(etiqueta, clase, texto) {
  const el = document.createElement(etiqueta);
  if (clase) el.className = clase;
  if (texto !== undefined) el.textContent = texto;
  return el;
}

function resultado(evento) {
  const celda = nuevo("td");
  if (evento.tipo === "entrada" || evento.tipo === "salida") {
    celda.append(nuevo("span", "insignia " + INSIGNIA[evento.estatus], evento.estatus), " ", ACCION[evento.tipo]);
  } else if (evento.tipo === "repetida") {
    celda.append(nuevo("span", "rfid-chip", "Repetida"), " no se guardó");
  } else {
    const texto = evento.tipo === "desconocida" ? "No registrada" : "Rechazada";
    celda.append(nuevo("span", "rfid-chip rfid-chip-error", texto), " " + (evento.mensaje || ""));
  }
  return celda;
}

// Si la sesión venció, Flask manda la página de login (HTML): eso no es JSON y se avisa.
async function pedirJSON(url) {
  const r = await fetch(url, { headers: { Accept: "application/json" } });
  if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) throw new Error("sesión vencida");
  return r.json();
}

async function actualizarCarriles() {
  const datos = await pedirJSON(cajaCarriles.dataset.url);
  horaServidor.textContent = "hora del servidor " + datos.hora;
  if (!datos.carriles.length) return;
  cajaCarriles.replaceChildren(...datos.carriles.map((c) => {
    const tarjeta = nuevo("div", "tarjeta rfid-carril" + (c.en_linea ? " en-linea" : ""));
    const texto = nuevo("div");
    texto.append(nuevo("div", "titulo-2", "Carril " + c.carril),
                 nuevo("div", "chico", (c.en_linea ? "En línea" : "Sin conexión") + " · hace " + c.hace_seg + " s"));
    tarjeta.append(nuevo("span", "rfid-foco"), texto);
    return tarjeta;
  }));
}

async function actualizarLecturas() {
  const datos = await pedirJSON(cuerpo.dataset.url + "?desde=" + ultimoId);
  if (!datos.eventos.length) return;
  const primeraCarga = ultimoId === 0;                      // en la primera carga no se resalta nada
  cuerpo.querySelector(".rfid-vacio")?.remove();
  cuerpo.querySelectorAll(".rfid-nueva").forEach((fila) => fila.classList.remove("rfid-nueva"));
  datos.eventos.slice().reverse().forEach((e) => {          // del más viejo al más nuevo: el último queda arriba
    const fila = nuevo("tr", primeraCarga ? "" : "rfid-nueva");
    fila.append(nuevo("td", "", e.hora), nuevo("td", "", e.carril),
                nuevo("td", "", e.alumno || e.id_lectura), resultado(e), nuevo("td", "", e.origen || ""));
    cuerpo.prepend(fila);
  });
  while (cuerpo.rows.length > MAX_FILAS) cuerpo.deleteRow(-1);
  ultimoId = datos.eventos[0].id;                           // eventos[0] es el más reciente
}

async function actualizarResumen() {
  const datos = await pedirJSON(resumen.dataset.url);
  resumen.querySelectorAll("[data-estatus]").forEach((cifra) => {
    cifra.textContent = datos.resumen[cifra.dataset.estatus] || 0;
  });
}

async function ciclo() {
  try {
    await Promise.all([actualizarCarriles(), actualizarLecturas(), actualizarResumen()]);
  } catch (error) {
    horaServidor.textContent = "sin conexión con el servidor (¿sesión vencida?)";
  }
}
ciclo();
setInterval(ciclo, 2000);
