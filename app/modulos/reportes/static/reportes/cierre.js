// app/modulos/reportes/static/reportes/cierre.js  —  Equipo E5
// Formulario del cierre del día: al elegir un turno solo se ven las casillas de los grupos de ese turno.
const turno = document.getElementById("turno-c");
const casillas = document.querySelectorAll(".reportes-casilla");

function mostrarGrupos() {
  casillas.forEach((casilla) => {
    const visible = !turno.value || casilla.dataset.turno === turno.value;
    casilla.hidden = !visible;
    if (!visible) casilla.querySelector("input").checked = false;   // no mandar grupos de otro turno
  });
}
if (turno) {
  turno.addEventListener("change", mostrarGrupos);
  mostrarGrupos();
}
