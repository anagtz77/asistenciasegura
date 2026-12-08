// app/modulos/rfid_panel/static/rfid_panel/confirmar.js  —  Equipo E3
// Pide confirmación antes de enviar los formularios que llevan data-confirmar.
document.querySelectorAll("form[data-confirmar]").forEach((form) => {
  form.addEventListener("submit", (evento) => {
    if (!window.confirm(form.dataset.confirmar)) evento.preventDefault();
  });
});