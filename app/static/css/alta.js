
/* ==========================================
   ASISTENCIASEGURA - EQUIPO 3
   Lectura de UID RFID
========================================== */

document.addEventListener("DOMContentLoaded", () => {

    const boton = document.getElementById("usar-ultima");
    const campoUID = document.getElementById("uid");
    const ayuda = document.getElementById("ayuda-uid");

    if (!boton || !campoUID) return;

    boton.addEventListener("click", async () => {

        const url = boton.dataset.url;

        if (!url) {
            mostrarMensaje("No se configuró la ruta de lectura.");
            return;
        }

        boton.disabled = true;
        boton.textContent = "Consultando...";

        try {

            const respuesta = await fetch(url, {
                method: "GET",
                headers: {
                    "Accept": "application/json"
                }
            });

            if (!respuesta.ok) {
                throw new Error("No se pudo consultar la última lectura.");
            }

            const datos = await respuesta.json();

            const evento = Array.isArray(datos)
                ? datos[datos.length - 1]
                : datos.evento || datos.ultima_lectura || datos;

            const uid = evento?.uid || evento?.UID;

            if (!uid) {
                throw new Error("No se encontró una lectura RFID.");
            }

            campoUID.value = limpiarUID(uid);

            mostrarMensaje("UID capturado correctamente.");

            campoUID.focus();

        } catch (error) {

            mostrarMensaje(error.message);

        } finally {

            boton.disabled = false;
            boton.textContent = "Usar última lectura";

        }

    });

    campoUID.addEventListener("input", () => {
        campoUID.value = limpiarUID(campoUID.value);
    });

    const formulario = campoUID.closest("form");

    if (formulario) {
        formulario.addEventListener("submit", (evento) => {

            campoUID.value = limpiarUID(campoUID.value);

            if (!/^[0-9A-F]{8,20}$/.test(campoUID.value)) {

                evento.preventDefault();

                mostrarMensaje(
                    "El UID debe tener entre 8 y 20 caracteres hexadecimales."
                );

                campoUID.focus();
            }

        });
    }

    function limpiarUID(uid) {
        return String(uid)
            .trim()
            .toUpperCase()
            .replace(/[:\-\s]/g, "");
    }

    function mostrarMensaje(mensaje) {

        if (ayuda) {
            ayuda.textContent = mensaje;
        } else {
            alert(mensaje);
        }

    }

});
