# backend/routes/resumen.py
# Calculo del resumen del periodo (mes): dias habiles, asistidos, faltas,
# justificadas, excepciones, tardanzas, y la penalizacion segun tipo de
# persona (descuento en soles para empleado, % de inasistencia para
# estudiante).

import calendar
from datetime import date

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from backend.config import config
from backend.db import (
    obtener_usuario_por_id, obtener_historial, listar_justificaciones,
    guardar_resumen_periodo, dias_excepcion_habiles_en_rango
)

bp = Blueprint('resumen', __name__, url_prefix='/api')


@bp.route('/resumen', methods=['POST'])
@jwt_required()
def post_resumen():
    """
    Body: { usuario_id, periodo: 'YYYY-MM', monto_por_falta }
    Calcula dias habiles del mes (lunes a viernes), dias asistidos,
    faltas, faltas ya justificadas, tardanzas, y lo guarda.

    La forma de "penalizar" las faltas depende de tipo_persona:
      - empleado:   descuento de dinero = faltas_con_descuento * monto_por_falta
      - estudiante: NO se descuenta dinero. Se calcula el % de inasistencia
                     (faltas no justificadas / dias habiles) y si supera
                     config.UMBRAL_INASISTENCIA_ESTUDIANTE, pierde_curso = True.
                     monto_por_falta se ignora para estudiantes aunque el
                     frontend lo mande.
    Las tardanzas NO restan nota ni generan descuento en ningun caso,
    solo quedan contabilizadas para que el admin las vea.

    Los dias cubiertos por una excepcion (vacaciones/descanso medico) NO
    cuentan como falta (ver backend/db.py -> dias_excepcion_habiles_en_rango).
    """
    data = request.get_json()
    usuario_id      = data['usuario_id']
    periodo         = data['periodo']            # 'YYYY-MM'
    monto_por_falta = float(data.get('monto_por_falta', 0))

    usuario = obtener_usuario_por_id(usuario_id)
    if not usuario:
        return jsonify({'error': 'Usuario no encontrado'}), 404

    anio, mes = map(int, periodo.split('-'))
    _, ultimo_dia = calendar.monthrange(anio, mes)
    desde = date(anio, mes, 1)
    hasta = date(anio, mes, ultimo_dia)

    dias_habiles = sum(
        1 for d in range(1, ultimo_dia + 1)
        if date(anio, mes, d).weekday() < 5   # 0-4 = lunes a viernes
    )

    historial = obtener_historial(usuario_id=usuario_id, limite=1000)
    ingresos_del_mes = {
        str(h['fecha']) for h in historial
        if h['tipo_evento'] == 'ingreso' and desde <= h['fecha'] <= hasta
    }
    tardanzas = sum(
        1 for h in historial
        if h['tipo_evento'] == 'ingreso' and h['fuera_de_horario'] and desde <= h['fecha'] <= hasta
    )

    dias_asistidos = len(ingresos_del_mes)
    dias_excepcion = dias_excepcion_habiles_en_rango(usuario_id, desde, hasta)
    faltas = max(dias_habiles - dias_asistidos - dias_excepcion, 0)

    justificaciones = listar_justificaciones(usuario_id, desde, hasta)
    faltas_justificadas = sum(1 for j in justificaciones if j['tipo'] == 'falta')

    # Faltas que NO tienen justificacion: son las que realmente penalizan,
    # sea como descuento (empleado) o como % de inasistencia (estudiante).
    faltas_sin_justificar = max(faltas - faltas_justificadas, 0)

    es_empleado = usuario['tipo_persona'] == 'empleado'

    descuento_calculado      = 0.0
    porcentaje_inasistencia  = 0.0
    pierde_curso             = False

    if es_empleado:
        descuento_calculado = round(faltas_sin_justificar * monto_por_falta, 2)
    else:
        porcentaje_inasistencia = round((faltas_sin_justificar / dias_habiles) * 100, 1) if dias_habiles else 0.0
        pierde_curso = (porcentaje_inasistencia / 100) > config.UMBRAL_INASISTENCIA_ESTUDIANTE

    guardar_resumen_periodo(
        usuario_id, periodo, dias_habiles, dias_asistidos, faltas,
        faltas_justificadas, tardanzas, monto_por_falta, descuento_calculado,
        pierde_curso, porcentaje_inasistencia
    )

    return jsonify({
        'tipo_persona': usuario['tipo_persona'],
        'periodo': periodo, 'dias_habiles': dias_habiles, 'dias_asistidos': dias_asistidos,
        'dias_excepcion': dias_excepcion,
        'faltas': faltas, 'faltas_justificadas': faltas_justificadas,
        'faltas_con_descuento': faltas_sin_justificar, 'tardanzas': tardanzas,
        # Solo aplica a empleados (queda en 0 para estudiantes):
        'descuento_calculado': descuento_calculado,
        # Solo aplica a estudiantes (queda en 0/False para empleados):
        'porcentaje_inasistencia': porcentaje_inasistencia,
        'umbral_inasistencia_pct': round(config.UMBRAL_INASISTENCIA_ESTUDIANTE * 100, 1),
        'pierde_curso': pierde_curso
    })
