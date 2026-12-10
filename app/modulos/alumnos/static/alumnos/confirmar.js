// app/modulos/alumnos/static/alumnos/confirmar.js  —  Módulo de la maestra: Alumnos
// Pide confirmación antes de enviar los formularios que llevan data-confirmar.
document.querySelectorAll("form[data-confirmar]").forEach((form) => {
  form.addEventListener("submit", (evento) => {
    if (!window.confirm(form.dataset.confirmar)) evento.preventDefault();
  });
});