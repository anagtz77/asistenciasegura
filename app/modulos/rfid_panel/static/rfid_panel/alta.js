// app/modulos/rfid_panel/static/rfid_panel/alta.js  —  Equipo E3
// Botón "Usar la última tarjeta leída": pide a la API de E2 los eventos y toma la última
// tarjeta NO registrada. Así nadie tiene que copiar el UID a mano.
const boton = document.getElementById("usar-ultima");
const campo = document.getElementById("uid");
const ayuda = document.getElementById("ayuda-uid");

if (boton) {
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    try {
      const respuesta = await fetch(boton.dataset.url, { headers: { Accept: "application/json" } });
      const datos = await respuesta.json();
      const ultima = datos.ultima_desconocida;
      if (ultima) {
        campo.value = ultima.id_lectura;
        ayuda.textContent = `Tarjeta leída en el carril ${ultima.carril} a las ${ultima.hora}. Revise que sea la correcta y guarde.`;
      } else {
        ayuda.textContent = "Todavía no se ha leído ninguna tarjeta nueva. Pásela por el lector y vuelva a intentar.";
      }
    } catch (error) {
      ayuda.textContent = "No se pudo consultar el lector. Escriba el UID a mano.";
    } finally {
      boton.disabled = false;
    }
  });
}