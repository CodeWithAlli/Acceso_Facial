# backend/routes/resumen.py
# Calculo del resumen de un periodo (mensual o quincenal): faltas,
# descuento, y horas extra segun la formula legal peruana.
#
# Ya no se ingresa un "monto_por_falta" a mano -- sale del salario_mensual
# propio de cada trabajador (cada quien gana distinto segun su area).
# Tampoco se distingue "estudiante": todo se calcula como empleado.
#
# Formula legal de horas extra en Peru (D.S. 007-2002-TR):
#   valor_hora = (salario_mensual / 30) / horas_de_la_jornada
#   primeras 2 horas extra del dia -> valor_hora x 1.25
#   desde la 3ra hora extra en adelante -> valor_hora x 1.35
# Solo se calcula si el admin activo "permite_horas_extras" en la
# configuracion global; si esta apagado, salir tarde no genera ningun
# calculo especial -- se paga el dia normal, como pedido.

import calendar
from datetime import date, datetime, timedelta

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from backend.db import (
    obtener_usuario_por_id, obtener_historial, listar_justificaciones,
    guardar_resumen_periodo, dias_excepcion_habiles_en_rango, obtener_configuracion
)

bp = Blueprint('resumen', __name__, url_prefix='/api')


def _rango_del_periodo(periodo: str):
    """
    Acepta 'YYYY-MM' (mes completo) o 'YYYY-MM-Q1' / 'YYYY-MM-Q2'
    (quincena: dia 1-15 / dia 16-fin de mes).
    Retorna (desde, hasta, dias_habiles, es_quincena).
    """
    partes = periodo.split('-')
    anio, mes = int(partes[0]), int(partes[1])
    _, ultimo_dia = calendar.monthrange(anio, mes)
    es_quincena = len(partes) == 3

    if es_quincena and partes[2].upper() == 'Q1':
        desde, hasta = date(anio, mes, 1), date(anio, mes, 15)
    elif es_quincena and partes[2].upper() == 'Q2':
        desde, hasta = date(anio, mes, 16), date(anio, mes, ultimo_dia)
    else:
        desde, hasta, es_quincena = date(anio, mes, 1), date(anio, mes, ultimo_dia), False

    dias_habiles = sum(
        1 for d in range((hasta - desde).days + 1)
        if (desde + timedelta(days=d)).weekday() < 5
    )
    return desde, hasta, dias_habiles, es_quincena


@bp.route('/resumen', methods=['POST'])
@jwt_required()
def post_resumen():
    """
    Body: { usuario_id, periodo }
    periodo: 'YYYY-MM' para mensual, o 'YYYY-MM-Q1' / 'YYYY-MM-Q2' para
    quincenal -- debe coincidir con el periodo_pago guardado del usuario,
    pero no se valida estrictamente aqui (el frontend ya elige el selector
    correcto segun el usuario).
    """
    data = request.get_json()
    usuario_id = data['usuario_id']
    periodo    = data['periodo']

    usuario = obtener_usuario_por_id(usuario_id)
    if not usuario:
        return jsonify({'error': 'Usuario no encontrado'}), 404

    cfg = obtener_configuracion()
    desde, hasta, dias_habiles, es_quincena = _rango_del_periodo(periodo)

    historial = obtener_historial(usuario_id=usuario_id, limite=1000)
    eventos_del_rango = [h for h in historial if desde <= h['fecha'] <= hasta]

    # Agrupar por fecha para poder emparejar ingreso/salida de un mismo dia
    por_fecha = {}
    for h in eventos_del_rango:
        por_fecha.setdefault(str(h['fecha']), {})[h['tipo_evento']] = h

    dias_asistidos = sum(1 for ev in por_fecha.values() if 'ingreso' in ev)
    tardanzas = sum(
        1 for ev in por_fecha.values()
        if 'ingreso' in ev and ev['ingreso']['fuera_de_horario']
    )

    dias_excepcion = dias_excepcion_habiles_en_rango(usuario_id, desde, hasta)
    faltas = max(dias_habiles - dias_asistidos - dias_excepcion, 0)

    justificaciones = listar_justificaciones(usuario_id, desde, hasta)
    faltas_justificadas = sum(1 for j in justificaciones if j['tipo'] == 'falta')
    faltas_sin_justificar = max(faltas - faltas_justificadas, 0)

    # --- Sueldo base de ESTE trabajador ---
    salario_mensual = float(usuario.get('salario_mensual') or 0)
    valor_dia = salario_mensual / 30 if salario_mensual else 0

    hora_entrada = usuario.get('hora_entrada_esperada') or cfg['hora_entrada_esperada']
    hora_salida  = usuario.get('hora_salida_esperada') or cfg['hora_salida_esperada']
    jornada_horas = max(
        (datetime.combine(date.today(), hora_salida) -
         datetime.combine(date.today(), hora_entrada)).seconds / 3600,
        1  # evita division por cero si el horario quedo mal configurado
    )
    valor_hora = valor_dia / jornada_horas if jornada_horas else 0

    descuento_calculado = round(faltas_sin_justificar * valor_dia, 2)

    # --- Horas extra: solo si el admin las activo globalmente ---
    horas_extra_25 = 0.0
    horas_extra_35 = 0.0
    monto_horas_extra = 0.0

    if cfg['permite_horas_extras']:
        tolerancia = timedelta(minutes=cfg['tolerancia_minutos'])
        for ev in por_fecha.values():
            if 'ingreso' not in ev or 'salida' not in ev:
                continue
            salida_dt = ev['salida']['hora']
            limite_normal = datetime.combine(salida_dt.date(), hora_salida) + tolerancia
            if salida_dt <= limite_normal:
                continue  # salio a tiempo o antes -- no es hora extra

            horas_extra_dia = (salida_dt - limite_normal).total_seconds() / 3600
            horas_extra_25 += min(horas_extra_dia, 2)
            horas_extra_35 += max(horas_extra_dia - 2, 0)

        horas_extra_25 = round(horas_extra_25, 2)
        horas_extra_35 = round(horas_extra_35, 2)
        monto_horas_extra = round(
            horas_extra_25 * valor_hora * 1.25 + horas_extra_35 * valor_hora * 1.35, 2
        )

    # --- Pago estimado del periodo ---
    sueldo_del_periodo = (salario_mensual / 2) if es_quincena else salario_mensual
    pago_estimado = round(sueldo_del_periodo - descuento_calculado + monto_horas_extra, 2)

    guardar_resumen_periodo(
        usuario_id, periodo, dias_habiles, dias_asistidos, faltas,
        faltas_justificadas, tardanzas, round(valor_dia, 2), descuento_calculado,
        False, 0.0,
        horas_extra_25, horas_extra_35, monto_horas_extra, pago_estimado
    )

    return jsonify({
        'periodo': periodo, 'es_quincena': es_quincena,
        'dias_habiles': dias_habiles, 'dias_asistidos': dias_asistidos,
        'dias_excepcion': dias_excepcion,
        'faltas': faltas, 'faltas_justificadas': faltas_justificadas,
        'faltas_con_descuento': faltas_sin_justificar, 'tardanzas': tardanzas,
        'salario_mensual': salario_mensual,
        'valor_dia': round(valor_dia, 2),
        'descuento_calculado': descuento_calculado,
        'horas_extra_activas': cfg['permite_horas_extras'],
        'horas_extra_25': horas_extra_25,
        'horas_extra_35': horas_extra_35,
        'monto_horas_extra': monto_horas_extra,
        'sueldo_del_periodo': round(sueldo_del_periodo, 2),
        'pago_estimado': pago_estimado
    })
