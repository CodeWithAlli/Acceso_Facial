-- database/migracion_excepciones.sql
-- Agrega el soporte de VACACIONES y DESCANSO MEDICO al sistema de asistencia.
-- Ejecutar en: Supabase Dashboard > SQL Editor > New query > pegar todo > Run.
--
-- Por que una tabla separada de "justificaciones" y no un tipo mas ahi:
-- una justificacion es reactiva (se aplica DESPUES de una falta ya ocurrida),
-- mientras que una excepcion de asistencia se planifica ANTES (el trabajador
-- avisa que va a estar de vacaciones o con descanso medico un rango de dias).
-- Ademas, el descanso medico necesita un calculo especial que una
-- justificacion simple no tiene: los primeros 20 dias del ano calendario
-- (por vinculo laboral) los paga directamente el empleador, y del dia 21
-- en adelante el empleador los sigue pagando pero tramita el reembolso a
-- EsSalud con el CITT. Ese conteo acumulado por ano se calcula en el backend
-- (ver backend/db.py -> dias_descanso_medico_previos).

CREATE TABLE excepciones_asistencia (
    id                    BIGSERIAL PRIMARY KEY,
    usuario_id            BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tipo                  TEXT NOT NULL CHECK (tipo IN ('vacaciones', 'descanso_medico')),
    fecha_inicio          DATE NOT NULL,
    fecha_fin             DATE NOT NULL,
    motivo                TEXT,
    -- Solo se llenan cuando tipo = 'descanso_medico':
    dias_tramo_empleador  INTEGER,   -- dias de ESTA excepcion pagados directo por el empleador (dentro del tope de 20 dias/ano)
    dias_tramo_essalud    INTEGER,   -- dias de ESTA excepcion que se pagan igual, pero van a reembolso EsSalud (CITT)
    creado_por            BIGINT NOT NULL REFERENCES administradores(id),
    creado_en             TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT fecha_fin_valida CHECK (fecha_fin >= fecha_inicio)
);

CREATE INDEX idx_excepciones_usuario_fechas
    ON excepciones_asistencia (usuario_id, fecha_inicio, fecha_fin);

ALTER TABLE excepciones_asistencia ENABLE ROW LEVEL SECURITY;
-- (mismo criterio que las demas tablas: el backend Flask se conecta con la
-- connection string directa de Postgres, no con la anon key de Supabase)
