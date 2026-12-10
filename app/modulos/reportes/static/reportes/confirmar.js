// app/modulos/reportes/static/reportes/confirmar.js  —  Equipo E5
// Pide confirmación antes de enviar los formularios que llevan data-confirmar.
document.querySelectorAll("form[data-confirmar]").forEach((form) => {
  form.addEventListener("submit", (evento) => {
    if (!window.confirm(form.dataset.confirmar)) evento.preventDefault();
  });
});