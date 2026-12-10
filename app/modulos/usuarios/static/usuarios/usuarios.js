// app/modulos/usuarios/static/usuarios/usuarios.js  —  Equipo E6
// Solo ayuda a la vista. La seguridad se valida en el servidor (validaciones.py).

// 1) Formulario: muestra solo la lista de vínculo que corresponde al rol elegido
const selectRol = document.getElementById("rol_id");
function mostrarVinculo() {
  const opcion = selectRol.options[selectRol.selectedIndex];
  const rol = opcion ? opcion.dataset.rol : "";
  document.querySelectorAll(".usuarios-vinculo").forEach((bloque) => {
    bloque.hidden = bloque.dataset.para !== rol;
  });
}
if (selectRol && document.querySelector(".usuarios-vinculo")) {
  selectRol.addEventListener("change", mostrarVinculo);
  mostrarVinculo();          // al cargar: edición y formulario con errores
}

// 2) Listado: pide confirmación antes de enviar los formularios que llevan data-confirmar
document.querySelectorAll("form[data-confirmar]").forEach((form) => {
  form.addEventListener("submit", (evento) => {
    if (!window.confirm(form.dataset.confirmar)) evento.preventDefault();
  });
});
