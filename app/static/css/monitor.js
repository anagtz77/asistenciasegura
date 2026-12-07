
/* ==========================================
   ASISTENCIASEGURA - EQUIPO 3
   Monitor de carriles y asistencia
========================================== */

document.addEventListener("DOMContentLoaded", () => {

    const estado = document.getElementById("estado-conexion");
    const carriles = document.getElementById("carriles");
    const resumen = document.getElementById("resumen");
    const lecturas = document.getElementById("lecturas");

    if (!estado || !carriles || !resumen || !lecturas) {
        return;
    }

    const urlCarriles = carriles.dataset.url;
    const urlResumen = resumen.dataset.url;
    const urlLecturas = lecturas.dataset.url;

    let actualizando = false;

    // ==========================================
    // CONSULTAR SERVIDOR
    // ==========================================

    async function consultar(url) {

        if (!url) {
            throw new Error("No se configuró una dirección de consulta.");
        }

        const respuesta = await fetch(url, {
            method: "GET",
            headers: {
                "Accept": "application/json"
            },
            cache: "no-store"
        });

        if (!respuesta.ok) {
            throw new Error("Error al consultar el servidor.");
        }

        return await respuesta.json();
    }

    // ==========================================
    // OBTENER LISTAS
    // ==========================================

    function obtenerLista(datos) {

        if (Array.isArray(datos)) return datos;

        if (!datos || typeof datos !== "object") {
            return [];
        }

        const posibles = [
            "carriles",
            "eventos",
            "lecturas",
            "resultados",
            "registros"
        ];

        for (const campo of posibles) {

            if (Array.isArray(datos[campo])) {
                return datos[campo];
            }

        }

        return [];
    }

    // ==========================================
    // MOSTRAR CARRILES
    // ==========================================

    function mostrarCarriles(datos) {

        const lista = obtenerLista(datos);

        carriles.replaceChildren();

        if (lista.length === 0) {

            const tarjeta = document.createElement("article");
            tarjeta.className = "rfid-card";
            tarjeta.textContent = "No hay información de carriles.";

            carriles.appendChild(tarjeta);
            return;
        }

        lista.forEach((item, indice) => {

            const tarjeta = document.createElement("article");
            tarjeta.className = "rfid-card";

            const titulo = document.createElement("h3");

            titulo.textContent =
                item.nombre ||
                item.carril ||
                `Carril ${indice + 1}`;

            const detalle = document.createElement("p");

            detalle.textContent =
                item.estado ||
                item.estatus ||
                item.mensaje ||
                "Sin información";

            tarjeta.append(titulo, detalle);
            carriles.appendChild(tarjeta);

        });

    }

    // ==========================================
    // MOSTRAR RESUMEN
    // ==========================================

    function mostrarResumen(datos) {

        const valores = datos.resumen || datos;

        const equivalencias = {
            "Puntual": "puntuales",
            "Retardo": "retardos",
            "Falta": "faltas",
            "Falta justificada": "justificadas",
            "Salida anticipada": "salidas_anticipadas"
        };

        resumen.querySelectorAll("[data-estatus]").forEach(elemento => {

            const tipo = elemento.dataset.estatus;
            const campo = equivalencias[tipo];

            elemento.textContent =
                campo ? (valores[campo] ?? 0) : 0;

        });

    }

    // ==========================================
    // MOSTRAR LECTURAS RECIENTES
    // ==========================================

    function mostrarLecturas(datos) {

        const lista = obtenerLista(datos);

        lecturas.replaceChildren();

        if (lista.length === 0) {

            const fila = document.createElement("tr");
            const celda = document.createElement("td");

            celda.colSpan = 5;
            celda.textContent = "No hay lecturas recientes.";

            fila.appendChild(celda);
            lecturas.appendChild(fila);

            return;
        }

        lista.slice(0, 20).forEach(item => {

            const fila = document.createElement("tr");

            const valores = [
                item.hora_entrada ||
                item.hora ||
                item.fecha ||
                "—",

                item.carril ||
                item.origen ||
                "—",

                item.alumno ||
                (
                    `${item.nombre || ""} ${item.apellidos || ""}`.trim()
                ) ||
                "—",

                item.resultado ||
                item.estatus ||
                "—",

                item.origen ||
                "—"
            ];

            valores.forEach(valor => {

                const celda = document.createElement("td");

                celda.textContent = String(valor);

                fila.appendChild(celda);

            });

            lecturas.appendChild(fila);

        });

    }

    // ==========================================
    // ACTUALIZAR MONITOR
    // ==========================================

    async function actualizarMonitor() {

        if (actualizando) {
            return;
        }

        actualizando = true;

        try {

            const [
                datosCarriles,
                datosResumen,
                datosLecturas
            ] = await Promise.all([

                consultar(urlCarriles),
                consultar(urlResumen),
                consultar(urlLecturas)

            ]);

            mostrarCarriles(datosCarriles);
            mostrarResumen(datosResumen);
            mostrarLecturas(datosLecturas);

            estado.textContent =
                "Conectado · Última actualización: " +
                new Date().toLocaleTimeString("es-MX");

        } catch (error) {

            console.error("Error del monitor:", error);

            estado.textContent =
                "Sin conexión: " + error.message;

        } finally {

            actualizando = false;

        }

    }

    // ==========================================
    // INICIAR MONITOR
    // ==========================================

    actualizarMonitor();

    setInterval(actualizarMonitor, 5000);

});

