# backend/routes/usuarios.py
# Alta de personas, busqueda para el dashboard, y consulta individual.

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from backend.db import (
    crear_usuario, buscar_usuarios, listar_usuarios, obtener_usuario_por_id,
    guardar_rostro
)
from backend.utils.vector_tools import vector_desde_base64, vector_a_json
from backend.routes._helpers import guardar_imagen_base64

bp = Blueprint('usuarios', __name__, url_prefix='/api')


@bp.route('/usuarios', methods=['GET'])
def get_usuarios():
    return jsonify(listar_usuarios())


@bp.route('/usuarios/<int:uid>', methods=['GET'])
def get_usuario(uid):
    usuario = obtener_usuario_por_id(uid)
    if not usuario:
        return jsonify({'error': 'Usuario no encontrado'}), 404
    return jsonify(usuario)


@bp.route('/personas', methods=['GET'])
@jwt_required()
def get_buscar_personas():
    """
    Busqueda para el dashboard del administrador: el dashboard evalua a UNA
    persona a la vez, no a todos. Busca por nombre completo o por DNI.
    Uso: GET /api/personas?buscar=Ana  o  GET /api/personas?buscar=45678912
    """
    termino = request.args.get('buscar', '').strip()
    if not termino:
        return jsonify({'error': 'Falta el parametro buscar'}), 400
    return jsonify(buscar_usuarios(termino))


@bp.route('/registro', methods=['POST'])
def registro():
    """
    Recibe: { nombre_completo, dni, tipo_persona: 'empleado'|'estudiante', imagen_base64 }
    Crea el usuario, guarda la imagen y calcula + guarda el embedding facial
    UNA sola vez (no se vuelve a calcular en cada autenticacion futura).
    """
    data = request.get_json()
    nombre_completo = data.get('nombre_completo', '').strip()
    dni             = data.get('dni', '').strip()
    tipo_persona    = data.get('tipo_persona', '').strip()
    imagen          = data.get('imagen_base64', '')

    if not nombre_completo or not dni or not imagen:
        return jsonify({'error': 'nombre_completo, dni e imagen_base64 son requeridos'}), 400
    if tipo_persona not in ('empleado', 'estudiante'):
        return jsonify({'error': "tipo_persona debe ser 'empleado' o 'estudiante'"}), 400

    vector = vector_desde_base64(imagen)
    if vector is None:
        return jsonify({'error': 'No se detecto un rostro valido en la imagen'}), 400

    uid = crear_usuario(nombre_completo, dni, tipo_persona)
    if uid is None:
        return jsonify({'error': f'Ya existe una persona registrada con el DNI {dni}'}), 409

    ruta = guardar_imagen_base64(imagen)
    guardar_rostro(uid, ruta, vector_a_json(vector))

    return jsonify({
        'mensaje': f'{nombre_completo} registrado correctamente',
        'usuario_id': uid
    }), 201
