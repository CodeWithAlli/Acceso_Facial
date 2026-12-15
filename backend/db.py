# backend/db.py
# Conexion a Supabase (Postgres) y funciones para todas las tablas.
#
# Migrado desde MySQL: se usa psycopg2 en vez de mysql-connector, y las
# consultas usan sintaxis Postgres (RETURNING en vez de lastrowid, TRUE/
# FALSE en vez de 1/0, etc). La forma de llamar a estas funciones desde
# app.py no cambio casi nada.

import psycopg2
import psycopg2.extras
from datetime import datetime
from backend.config import config


def get_connection():
    """Retorna una conexion activa a Supabase (Postgres)."""
    try:
        conn = psycopg2.connect(config.DATABASE_URL)
        return conn
    except Exception as e:
        print(f"[DB ERROR] {e}")
        return None


# ================================================================
# ADMINISTRADORES
# ================================================================

def obtener_admin_por_usuario(usuario: str):
    conn = get_connection()
    if not conn: return None
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('SELECT * FROM administradores WHERE usuario = %s AND activo = TRUE', (usuario,))
        return cur.fetchone()
    finally:
        conn.close()


def obtener_configuracion() -> dict:
    """
    Configuracion global editable desde el panel de admin: horario
    esperado, tolerancia, y si la empresa reconoce horas extra o no.
    Reemplaza los valores fijos que antes vivian en .env/config.py, para
    que el mismo sistema sirva para otra empresa con solo cambiar esto
    desde la pantalla, sin tocar codigo ni redeploy.
    Siempre existe la fila id=1 (la crea la migracion); si por algun
    motivo no existe, se cae a los defaults de Config como ultimo recurso.
    """
    conn = get_connection()
    if not conn:
        return {
            'hora_entrada_esperada': datetime.strptime(config.HORA_ENTRADA_DEFAULT, '%H:%M').time(),
            'hora_salida_esperada':  datetime.strptime(config.HORA_SALIDA_DEFAULT, '%H:%M').time(),
            'tolerancia_minutos': config.TOLERANCIA_MINUTOS,
            'permite_horas_extras': False
        }
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('SELECT * FROM configuracion WHERE id = 1')
        fila = cur.fetchone()
        return fila if fila else {
            'hora_entrada_esperada': datetime.strptime(config.HORA_ENTRADA_DEFAULT, '%H:%M').time(),
            'hora_salida_esperada':  datetime.strptime(config.HORA_SALIDA_DEFAULT, '%H:%M').time(),
            'tolerancia_minutos': config.TOLERANCIA_MINUTOS,
            'permite_horas_extras': False
        }
    finally:
        conn.close()


def actualizar_configuracion(hora_entrada, hora_salida, tolerancia_minutos: int,
                              permite_horas_extras: bool, admin_id: int) -> bool:
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute('''
            UPDATE configuracion
            SET hora_entrada_esperada = %s, hora_salida_esperada = %s,
                tolerancia_minutos = %s, permite_horas_extras = %s,
                actualizado_por = %s, actualizado_en = now()
            WHERE id = 1
        ''', (hora_entrada, hora_salida, tolerancia_minutos, permite_horas_extras, admin_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def obtener_admin_por_id(admin_id: int):
    """Para la re-verificacion facial antes de una accion destructiva (ver auth.verificar_rostro_admin)."""
    conn = get_connection()
    if not conn: return None
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('SELECT * FROM administradores WHERE id = %s AND activo = TRUE', (admin_id,))
        return cur.fetchone()
    finally:
        conn.close()


def obtener_admins_con_vector_facial() -> list:
    """Para el login facial del admin: trae solo los que tienen rostro registrado."""
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('SELECT id, nombre, vector_facial FROM administradores WHERE vector_facial IS NOT NULL AND activo = TRUE')
        return cur.fetchall()
    finally:
        conn.close()


def guardar_vector_facial_admin(admin_id: int, vector_facial_json: str) -> bool:
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute(
            'UPDATE administradores SET vector_facial = %s::jsonb WHERE id = %s',
            (vector_facial_json, admin_id)
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ================================================================
# USUARIOS (empleados / estudiantes)
# ================================================================

def crear_usuario(nombre_completo: str, dni: str, tipo_persona: str):
    """Crea un usuario y retorna su ID. None si el DNI ya existe."""
    conn = get_connection()
    if not conn: return None
    try:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO usuarios (nombre_completo, dni, tipo_persona) VALUES (%s, %s, %s) RETURNING id',
            (nombre_completo, dni, tipo_persona)
        )
        uid = cur.fetchone()[0]
        conn.commit()
        return uid
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        return None
    finally:
        conn.close()


def obtener_usuario_por_id(uid: int):
    conn = get_connection()
    if not conn: return None
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('SELECT * FROM usuarios WHERE id = %s', (uid,))
        return cur.fetchone()
    finally:
        conn.close()


def actualizar_salario(usuario_id: int, salario_mensual: float, periodo_pago: str) -> bool:
    """
    Solo lo debe poder llamar un administrador (se verifica con @jwt_required
    en el endpoint, ver backend/routes/usuarios.py). Cada trabajador tiene
    su propio sueldo -- no hay un monto generico para todos, porque
    distintas areas/cargos ganan distinto.
    """
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute('''
            UPDATE usuarios
            SET salario_mensual = %s, periodo_pago = %s
            WHERE id = %s
        ''', (salario_mensual, periodo_pago, usuario_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def buscar_usuarios(termino: str) -> list:
    """
    Busqueda para el dashboard del administrador: por nombre completo O
    por DNI (para que la busqueda del admin sea rapida, como pediste).
    """
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('''
            SELECT * FROM usuarios
            WHERE nombre_completo ILIKE %s OR dni ILIKE %s
            ORDER BY nombre_completo
        ''', (f'%{termino}%', f'%{termino}%'))
        return cur.fetchall()
    finally:
        conn.close()


def listar_usuarios() -> list:
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('SELECT * FROM usuarios ORDER BY creado_en DESC')
        return cur.fetchall()
    finally:
        conn.close()


# ================================================================
# ROSTROS
# ================================================================

def guardar_rostro(usuario_id: int, imagen_path: str, vector_facial_json: str) -> bool:
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO rostros (usuario_id, imagen_path, vector_facial) VALUES (%s, %s, %s::jsonb)',
            (usuario_id, imagen_path, vector_facial_json)
        )
        conn.commit()
        return True
    finally:
        conn.close()


def obtener_rostros_todos() -> list:
    """Todos los embeddings ya calculados, listos para comparar (sin releer imagenes)."""
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('''
            SELECT r.usuario_id, r.vector_facial, u.nombre_completo AS nombre, u.dni
            FROM rostros r
            JOIN usuarios u ON r.usuario_id = u.id
            WHERE u.activo = TRUE
        ''')
        return cur.fetchall()
    finally:
        conn.close()


# ================================================================
# ACCESOS (ingreso / salida, 1 de cada uno por dia)
# ================================================================

def accesos_de_hoy(usuario_id: int) -> dict:
    """Retorna {'ingreso': row|None, 'salida': row|None} para hoy."""
    conn = get_connection()
    if not conn: return {'ingreso': None, 'salida': None}
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('''
            SELECT * FROM accesos
            WHERE usuario_id = %s AND fecha = CURRENT_DATE AND eliminado = FALSE
        ''', (usuario_id,))
        filas = cur.fetchall()
        resultado = {'ingreso': None, 'salida': None}
        for f in filas:
            resultado[f['tipo_evento']] = f
        return resultado
    finally:
        conn.close()


def registrar_acceso(usuario_id: int, tipo_evento: str, fuera_de_horario: bool = False):
    """
    tipo_evento: 'ingreso' o 'salida'.
    La restriccion UNIQUE (usuario_id, tipo_evento, fecha) de la tabla
    impide que se inserte un segundo registro del mismo tipo el mismo dia.
    """
    conn = get_connection()
    if not conn: return None
    try:
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO accesos (usuario_id, tipo_evento, fuera_de_horario)
            VALUES (%s, %s, %s)
            RETURNING id, hora
        ''', (usuario_id, tipo_evento, fuera_de_horario))
        fila = cur.fetchone()
        conn.commit()
        return {'id': fila[0], 'hora': fila[1]}
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        return None
    finally:
        conn.close()


def editar_acceso_manual(acceso_id: int, nueva_hora, admin_id: int) -> bool:
    """El administrador corrige manualmente un ingreso/salida (requiere login)."""
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute('''
            UPDATE accesos
            SET hora = %s, editado_manualmente = TRUE, editado_por = %s
            WHERE id = %s
        ''', (nueva_hora, admin_id, acceso_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def listar_accesos_eliminados(limite: int = 100) -> list:
    """
    Papelera de marcaciones eliminadas: solo lectura, para cualquier admin
    (no se filtra por quien tiene la sesion abierta ahora -- todos ven lo
    mismo). Sirve para auditar despues si alguien esta borrando
    marcaciones para su propio beneficio.
    """
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('''
            SELECT a.id, a.tipo_evento, a.fecha, a.hora, a.eliminado_en,
                   u.nombre_completo, u.dni,
                   adm.nombre AS eliminado_por_nombre
            FROM accesos a
            JOIN usuarios u ON a.usuario_id = u.id
            LEFT JOIN administradores adm ON a.eliminado_por = adm.id
            WHERE a.eliminado = TRUE
            ORDER BY a.eliminado_en DESC
            LIMIT %s
        ''', (limite,))
        return cur.fetchall()
    finally:
        conn.close()


def eliminar_acceso(acceso_id: int, admin_id: int) -> bool:
    """
    Borrado LOGICO de una marcacion mal registrada -- por ejemplo, el
    empleado presiono dos veces por error y quedo un evento incorrecto.
    No se borra fisicamente: se marca eliminado = TRUE junto con quien y
    cuando lo hizo, para poder auditar despues si alguien esta borrando
    marcaciones para beneficio propio. El indice unico parcial en
    accesos (ver database/migracion_soft_delete_accesos.sql) permite que
    la persona vuelva a marcar ese mismo tipo de evento ese dia una vez
    que el registro incorrecto queda eliminado.
    Requiere re-verificacion facial del admin antes de llamar a esta
    funcion (ver backend/routes/asistencia.py).
    """
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute('''
            UPDATE accesos
            SET eliminado = TRUE, eliminado_por = %s, eliminado_en = now()
            WHERE id = %s AND eliminado = FALSE
        ''', (admin_id, acceso_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def obtener_historial(usuario_id: int = None, limite: int = 50) -> list:
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        if usuario_id:
            cur.execute('''
                SELECT a.*, u.nombre_completo, u.dni
                FROM accesos a JOIN usuarios u ON a.usuario_id = u.id
                WHERE a.usuario_id = %s AND a.eliminado = FALSE
                ORDER BY a.hora DESC LIMIT %s
            ''', (usuario_id, limite))
        else:
            cur.execute('''
                SELECT a.*, u.nombre_completo, u.dni
                FROM accesos a JOIN usuarios u ON a.usuario_id = u.id
                WHERE a.eliminado = FALSE
                ORDER BY a.hora DESC LIMIT %s
            ''', (limite,))
        return cur.fetchall()
    finally:
        conn.close()


# ================================================================
# JUSTIFICACIONES
# ================================================================

def crear_justificacion(usuario_id: int, fecha, tipo: str, motivo: str, admin_id: int) -> bool:
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO justificaciones (usuario_id, fecha, tipo, motivo, aprobado_por)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (usuario_id, fecha) DO UPDATE
                SET tipo = EXCLUDED.tipo, motivo = EXCLUDED.motivo, aprobado_por = EXCLUDED.aprobado_por
        ''', (usuario_id, fecha, tipo, motivo, admin_id))
        conn.commit()
        return True
    finally:
        conn.close()


def listar_justificaciones(usuario_id: int, desde, hasta) -> list:
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute('''
            SELECT * FROM justificaciones
            WHERE usuario_id = %s AND fecha BETWEEN %s AND %s
        ''', (usuario_id, desde, hasta))
        return cur.fetchall()
    finally:
        conn.close()


# ================================================================
# EXCEPCIONES DE ASISTENCIA (vacaciones / descanso medico)
# ================================================================

def dias_descanso_medico_previos(usuario_id: int, anio: int, antes_de) -> int:
    """
    Suma los dias de descanso medico que este usuario YA tuvo en el año
    'anio', en excepciones cuya fecha_inicio sea ANTERIOR a 'antes_de'.
    Se usa para saber si una nueva excepcion de descanso medico sigue
    dentro del tope de 20 dias/año pagados directo por el empleador, o si
    ya debe ir a tramo de reembolso EsSalud.
    """
    conn = get_connection()
    if not conn: return 0
    try:
        cur = conn.cursor()
        cur.execute('''
            SELECT COALESCE(SUM((fecha_fin - fecha_inicio) + 1), 0)
            FROM excepciones_asistencia
            WHERE usuario_id = %s
              AND tipo = 'descanso_medico'
              AND EXTRACT(YEAR FROM fecha_inicio) = %s
              AND fecha_inicio < %s
        ''', (usuario_id, anio, antes_de))
        return int(cur.fetchone()[0])
    finally:
        conn.close()


def crear_excepcion(usuario_id: int, tipo: str, fecha_inicio, fecha_fin, motivo: str,
                     admin_id: int, dias_tramo_empleador=None, dias_tramo_essalud=None):
    """
    Crea una excepcion de asistencia (vacaciones o descanso medico).
    Para 'descanso_medico', dias_tramo_empleador/dias_tramo_essalud ya
    deben venir calculados (ver app.py) segun el tope acumulado del año.
    Retorna el id creado, o None si hubo error.
    """
    conn = get_connection()
    if not conn: return None
    try:
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO excepciones_asistencia
                (usuario_id, tipo, fecha_inicio, fecha_fin, motivo, creado_por,
                 dias_tramo_empleador, dias_tramo_essalud)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        ''', (usuario_id, tipo, fecha_inicio, fecha_fin, motivo, admin_id,
              dias_tramo_empleador, dias_tramo_essalud))
        eid = cur.fetchone()[0]
        conn.commit()
        return eid
    finally:
        conn.close()


def listar_excepciones(usuario_id: int, desde=None, hasta=None) -> list:
    """Excepciones de un usuario, opcionalmente filtradas por rango de fechas que se solapen."""
    conn = get_connection()
    if not conn: return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        if desde and hasta:
            cur.execute('''
                SELECT * FROM excepciones_asistencia
                WHERE usuario_id = %s AND fecha_inicio <= %s AND fecha_fin >= %s
                ORDER BY fecha_inicio DESC
            ''', (usuario_id, hasta, desde))
        else:
            cur.execute('''
                SELECT * FROM excepciones_asistencia
                WHERE usuario_id = %s
                ORDER BY fecha_inicio DESC
            ''', (usuario_id,))
        return cur.fetchall()
    finally:
        conn.close()


def dias_excepcion_habiles_en_rango(usuario_id: int, desde, hasta) -> int:
    """
    Cuenta cuantos dias HABILES (lunes a viernes) dentro de [desde, hasta]
    estan cubiertos por alguna excepcion (vacaciones o descanso medico) de
    este usuario. Se usa en el calculo del resumen del periodo para que
    esos dias no se cuenten como falta.
    """
    conn = get_connection()
    if not conn: return 0
    try:
        cur = conn.cursor()
        cur.execute('''
            SELECT generate_series(
                       GREATEST(fecha_inicio, %s),
                       LEAST(fecha_fin, %s),
                       interval '1 day'
                   )::date AS dia
            FROM excepciones_asistencia
            WHERE usuario_id = %s AND fecha_inicio <= %s AND fecha_fin >= %s
        ''', (desde, hasta, usuario_id, hasta, desde))
        dias = {fila[0] for fila in cur.fetchall()}  # set: evita contar 2 veces un dia si hay excepciones solapadas
        return sum(1 for d in dias if d.weekday() < 5)
    finally:
        conn.close()


# ================================================================
# RESUMEN / DESCUENTOS
# ================================================================

def guardar_resumen_periodo(usuario_id, periodo, dias_habiles, dias_asistidos,
                             faltas, faltas_justificadas, tardanzas,
                             monto_por_falta, descuento_calculado,
                             pierde_curso=False, porcentaje_inasistencia=0.0,
                             horas_extra_25=0.0, horas_extra_35=0.0,
                             monto_horas_extra=0.0, pago_estimado=0.0) -> bool:
    conn = get_connection()
    if not conn: return False
    try:
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO resumen_periodo
                (usuario_id, periodo, dias_habiles, dias_asistidos, faltas,
                 faltas_justificadas, tardanzas, monto_por_falta, descuento_calculado,
                 pierde_curso, porcentaje_inasistencia,
                 horas_extra_25, horas_extra_35, monto_horas_extra, pago_estimado)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (usuario_id, periodo) DO UPDATE SET
                dias_habiles = EXCLUDED.dias_habiles,
                dias_asistidos = EXCLUDED.dias_asistidos,
                faltas = EXCLUDED.faltas,
                faltas_justificadas = EXCLUDED.faltas_justificadas,
                tardanzas = EXCLUDED.tardanzas,
                monto_por_falta = EXCLUDED.monto_por_falta,
                descuento_calculado = EXCLUDED.descuento_calculado,
                pierde_curso = EXCLUDED.pierde_curso,
                porcentaje_inasistencia = EXCLUDED.porcentaje_inasistencia,
                horas_extra_25 = EXCLUDED.horas_extra_25,
                horas_extra_35 = EXCLUDED.horas_extra_35,
                monto_horas_extra = EXCLUDED.monto_horas_extra,
                pago_estimado = EXCLUDED.pago_estimado
        ''', (usuario_id, periodo, dias_habiles, dias_asistidos, faltas,
              faltas_justificadas, tardanzas, monto_por_falta, descuento_calculado,
              pierde_curso, porcentaje_inasistencia,
              horas_extra_25, horas_extra_35, monto_horas_extra, pago_estimado))
        conn.commit()
        return True
    finally:
        conn.close()
