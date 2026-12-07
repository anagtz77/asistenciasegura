
/* ==========================================
   ASISTENCIASEGURA - EQUIPO 3
   Confirmación de acciones
========================================== */

document.addEventListener("DOMContentLoaded", () => {

    const formularios = document.querySelectorAll(
        "form[data-confirmar]"
    );

    formularios.forEach((formulario) => {

        formulario.addEventListener("submit", (evento) => {

            const mensaje = formulario.dataset.confirmar;

            if (!mensaje) return;

            const confirmar = window.confirm(mensaje);

            if (!confirmar) {
                evento.preventDefault();
            }

        });

    });

});
