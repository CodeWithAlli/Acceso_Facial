# backend/routes/configuracion.py
# Configuracion global del sistema, editable desde el panel de admin:
# horario esperado, tolerancia, y si la empresa reconoce horas extra.
# Esto es lo que hace que el mismo sistema se pueda reutilizar para otra
# empresa sin tocar codigo -- antes estaba fijo en .env.

from datetime import datetime

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from backend.db import obtener_configuracion, actualizar_configuracion

bp = Blueprint('configuracion', __name__, url_prefix='/api/configuracion')


@bp.route('', methods=['GET'])
@jwt_required()
def get_configuracion():
    cfg = obtener_configuracion()
    return jsonify({
        'hora_entrada_esperada': str(cfg['hora_entrada_esperada'])[:5],
        'hora_salida_esperada':  str(cfg['hora_salida_esperada'])[:5],
        'tolerancia_minutos':    cfg['tolerancia_minutos'],
        'permite_horas_extras':  cfg['permite_horas_extras']
    })


@bp.route('', methods=['PUT'])
@jwt_required()
def put_configuracion():
    """
    Body: { hora_entrada_esperada: 'HH:MM', hora_salida_esperada: 'HH:MM',
            tolerancia_minutos, permite_horas_extras }
    Accion sensible (cambia como se calcula el pago de TODOS los
    trabajadores) -- el frontend muestra el aviso legal antes de llamar
    a este endpoint.
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json()

    try:
        hora_entrada = datetime.strptime(data['hora_entrada_esperada'], '%H:%M').time()
        hora_salida  = datetime.strptime(data['hora_salida_esperada'], '%H:%M').time()
    except (KeyError, ValueError):
        return jsonify({'error': 'hora_entrada_esperada y hora_salida_esperada deben tener formato HH:MM'}), 400

    tolerancia = int(data.get('tolerancia_minutos', 10))
    permite_horas_extras = bool(data.get('permite_horas_extras', False))

    ok = actualizar_configuracion(hora_entrada, hora_salida, tolerancia, permite_horas_extras, admin_id)
    if not ok:
        return jsonify({'error': 'No se pudo actualizar la configuracion'}), 500
    return jsonify({'mensaje': 'Configuracion actualizada correctamente'})
