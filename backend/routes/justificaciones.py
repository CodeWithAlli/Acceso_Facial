# backend/routes/justificaciones.py
# Justificar una falta/tardanza/salida temprana YA OCURRIDA (requiere admin).

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from backend.db import crear_justificacion, listar_justificaciones

bp = Blueprint('justificaciones', __name__, url_prefix='/api')


@bp.route('/justificaciones', methods=['POST'])
@jwt_required()
def post_justificacion():
    """
    Requiere header Authorization: Bearer <token>.
    Body: { usuario_id, fecha: 'YYYY-MM-DD', tipo: 'falta'|'tardanza'|'salida_temprana', motivo }
    Una falta/tardanza justificada no genera descuento ni queda como
    nota negativa en el resumen del periodo.
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json()
    ok = crear_justificacion(
        data['usuario_id'], data['fecha'], data['tipo'], data['motivo'], admin_id
    )
    return jsonify({'mensaje': 'Justificacion guardada' if ok else 'Error al guardar'}), (201 if ok else 500)


@bp.route('/justificaciones/<int:usuario_id>', methods=['GET'])
def get_justificaciones(usuario_id):
    desde = request.args.get('desde')
    hasta = request.args.get('hasta')
    return jsonify(listar_justificaciones(usuario_id, desde, hasta))
