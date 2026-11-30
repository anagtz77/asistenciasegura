-- bd/migraciones/001_e3_tarjeta_prestamo.sql  🔒  (archivo de la maestra)
-- Tarjetas MIFARE de préstamo: E3 se las presta POR EL DÍA al alumno que olvidó su credencial.
-- Reemplaza a 001_e3_credencial_qr.sql (el respaldo con QR ya no se usa).
-- Orden: bd/schema.sql → esta migración → bd/datos_prueba.sql

SET NAMES utf8mb4;

-- El lote de tarjetas de préstamo (P-01, P-02, ...). DUEÑO: E3. E2 solo la LEE.
--   alumno_id NULL           → la tarjeta está libre
--   fecha_prestamo = hoy     → prestada hoy: el carril la acepta a nombre de ese alumno
--   fecha_prestamo < hoy     → no se devolvió: el carril ya NO la acepta (pendiente de devolver)
--   activa = 0               → se perdió o se rompió
CREATE TABLE tarjeta_prestamo (
  prestamo_id     INT AUTO_INCREMENT PRIMARY KEY,
  etiqueta        VARCHAR(10) NOT NULL UNIQUE,        -- lo que va escrito en la tarjeta: 'P-01'
  uid_rfid        VARCHAR(20) NOT NULL UNIQUE,        -- UID en hexadecimal, MAYÚSCULAS
  alumno_id       INT NULL,
  fecha_prestamo  DATE NULL,
  activa          TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uq_un_prestamo_por_dia (alumno_id, fecha_prestamo),   -- un préstamo por alumno por día
  CONSTRAINT fk_prestamo_alumno FOREIGN KEY (alumno_id) REFERENCES alumno(alumno_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Las asistencias con tarjeta de préstamo se guardan con origen 'Préstamo'
ALTER TABLE registro_asistencia
  MODIFY origen ENUM('RFID','QR','Manual','Sistema','Préstamo') NOT NULL DEFAULT 'RFID';
