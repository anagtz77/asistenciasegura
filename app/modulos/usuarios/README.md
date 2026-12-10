# Módulo usuarios — Usuarios y roles (E6)

Integrado por la maestra a partir del trabajo del grupo 503 (repositorio `asistenciasegura_new`),
adaptado al esquema `usuario`/`rol`/`tutor`, a los 4 roles de `app/comun/auth.py` y a la Guía de estilos.
Dirección, Subdirección y Control Escolar entran con el rol **Administrador** (mismos permisos, RF-ROL).

Todas las rutas son solo para Administrador.

| Ruta | Método | Qué hace |
|---|---|---|
| `/usuarios/` | GET | Listado con búsqueda y filtros por rol y estado |
| `/usuarios/nuevo` | GET, POST | Alta. Alumno → se liga a su alumno; Padre → se liga a su tutor |
| `/usuarios/<id>/editar` | GET, POST | Nombre, correo, rol y vínculo (sin contraseña) |
| `/usuarios/<id>/estado` | POST | Activa o desactiva (no la propia, ni el último Administrador) |
| `/usuarios/<id>/contrasena` | POST | Contraseña temporal, se muestra una sola vez |
| `/usuarios/permisos` | GET | Matriz informativa de qué rol entra a qué módulo |
