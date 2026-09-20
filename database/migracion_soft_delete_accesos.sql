-- database/migracion_soft_delete_accesos.sql
-- Cambia el borrado de marcaciones de FISICO a LOGICO (soft delete):
-- una marcacion eliminada deja de contar para todo (historial, resumen,
-- bloqueo de re-marcado), pero el registro sigue en la base de datos con
-- quien y cuando la borro, por si hace falta auditar un abuso despues.
--
-- Ejecutar en: Supabase Dashboard > SQL Editor > New query > pegar todo > Run.

ALTER TABLE accesos ADD COLUMN eliminado     BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE accesos ADD COLUMN eliminado_por BIGINT REFERENCES administradores(id);
ALTER TABLE accesos ADD COLUMN eliminado_en  TIMESTAMPTZ;

-- La restriccion original "UNIQUE (usuario_id, tipo_evento, fecha)" bloquearia
-- que la persona vuelva a marcar ese mismo tipo de evento ese dia INCLUSO
-- despues de que el admin borre el registro incorrecto (el registro sigue
-- fisicamente ahi, solo marcado como eliminado). Por eso se reemplaza por
-- un indice unico PARCIAL: solo exige unicidad entre los registros que
-- SIGUEN activos (eliminado = FALSE).
ALTER TABLE accesos DROP CONSTRAINT IF EXISTS accesos_usuario_id_tipo_evento_fecha_key;

CREATE UNIQUE INDEX accesos_unico_activo
    ON accesos (usuario_id, tipo_evento, fecha)
    WHERE eliminado = FALSE;
