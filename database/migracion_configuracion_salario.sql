-- database/migracion_configuracion_salario.sql
-- Hace el sistema reutilizable para OTRAS empresas sin tocar codigo:
-- horario y horas extra pasan de estar fijos en .env a ser editables
-- desde el panel de administrador. Tambien agrega sueldo individual por
-- trabajador (cada quien gana distinto segun su area) y el calculo legal
-- de horas extra (Peru: 25% primeras 2 horas, 35% desde la 3ra).
--
-- Ejecutar en: Supabase Dashboard > SQL Editor > New query > pegar todo > Run.

-- ============================================================
-- 1. CONFIGURACION GLOBAL (una sola fila, id=1 siempre)
-- ============================================================
CREATE TABLE configuracion (
    id                    SMALLINT PRIMARY KEY DEFAULT 1,
    hora_entrada_esperada TIME NOT NULL DEFAULT '08:00',
    hora_salida_esperada  TIME NOT NULL DEFAULT '17:00',
    tolerancia_minutos    INTEGER NOT NULL DEFAULT 10,
    -- Apagado por defecto: si una empresa no maneja horas extra, salir
    -- tarde simplemente no genera ningun calculo especial, se paga el
    -- dia normal. El admin lo activa explicitamente si su empresa si
    -- reconoce sobretiempo.
    permite_horas_extras  BOOLEAN NOT NULL DEFAULT FALSE,
    actualizado_por       BIGINT REFERENCES administradores(id),
    actualizado_en        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT configuracion_fila_unica CHECK (id = 1)
);

INSERT INTO configuracion (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

-- ============================================================
-- 2. SUELDO INDIVIDUAL POR TRABAJADOR
-- ============================================================
ALTER TABLE usuarios
    ADD COLUMN IF NOT EXISTS salario_mensual NUMERIC(10,2),
    ADD COLUMN IF NOT EXISTS periodo_pago TEXT NOT NULL DEFAULT 'mensual'
        CHECK (periodo_pago IN ('mensual', 'quincenal'));

-- ============================================================
-- 3. CAMPOS NUEVOS EN EL RESUMEN (horas extra + pago estimado)
-- ============================================================
ALTER TABLE resumen_periodo
    ADD COLUMN IF NOT EXISTS horas_extra_25    NUMERIC(6,2)  NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS horas_extra_35    NUMERIC(6,2)  NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS monto_horas_extra NUMERIC(10,2) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS pago_estimado     NUMERIC(10,2) NOT NULL DEFAULT 0;

-- Nota sobre "estudiante": la columna tipo_persona y las columnas
-- pierde_curso / porcentaje_inasistencia de resumen_periodo se DEJAN tal
-- cual en la base de datos (no se borran, por si ya tienes datos
-- guardados) pero el backend deja de usarlas activamente: desde esta
-- version, TODO se calcula como empleado (sueldo + descuento por falta +
-- horas extra). Si quieres, puedes quitar la opcion "Estudiante" del
-- formulario de registro en el frontend (ya viene hecho en index.html).
