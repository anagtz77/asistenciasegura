# Módulo login — Inicio de sesión y paneles por rol (E1)

Integrado por la maestra a partir del trabajo del grupo 503 (repositorio `asistenciasegura_new`),
adaptado al esquema `usuario`/`rol`, al contrato de sesión de `app/comun/auth.py` y a la Guía de estilos.

| Ruta | Quién entra | Qué hace |
|---|---|---|
| `/login` | Cualquiera | Correo y contraseña (hash), bloqueo de 5 min después de 3 intentos fallidos |
| `/logout` | Cualquiera | Cierra la sesión |
| `/panel` | Con sesión | Administrador y Orientadora: resumen del día. Alumno → `/mi-asistencia`. Padre → `/mis-hijos` |
| `/mi-asistencia` | Alumno | Su conteo por estatus y su historial |
| `/mis-hijos` | Padre de familia | Sus hijos vinculados (con uno solo, va directo al historial) |
| `/mis-hijos/<alumno_id>` | Padre de familia | Historial y avisos de WhatsApp de un hijo; si no es su hijo, 403 |

## Cómo probar
Cuentas de `datos_prueba.sql` (contraseña `Prueba123`): admin@prueba.mx, orientadora@prueba.mx,
alumno1@prueba.mx, alumno2@prueba.mx, padre1@prueba.mx, padre2@prueba.mx.
Las asistencias de prueba son del 26 al 30 de octubre de 2026: `/panel?fecha=2026-10-30`.
