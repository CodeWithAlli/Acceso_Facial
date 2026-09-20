# backend/routes/admin_auth.py
# Login de administrador (password o rostro) y registro de su propio rostro.

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from backend.db import guardar_vector_facial_admin
from backend.utils.vector_tools import vector_desde_base64, vector_a_json
from backend.auth import login_password, login_facial

bp = Blueprint('admin_auth', __name__, url_prefix='/api/admin')


@bp.route('/login', methods=['POST'])
def admin_login():
    data = request.get_json()
    token, nombre = login_password(data.get('usuario', ''), data.get('password', ''))
    if not token:
        return jsonify({'error': 'Usuario o contrasena incorrectos'}), 401
    return jsonify({'token': token, 'nombre': nombre})


@bp.route('/login-facial', methods=['POST'])
def admin_login_facial():
    data = request.get_json()
    vector = vector_desde_base64(data.get('imagen_base64', ''))
    if vector is None:
        return jsonify({'error': 'No se detecto un rostro valido'}), 400
    token, nombre = login_facial(vector)
    if not token:
        return jsonify({'error': 'Rostro no reconocido como administrador'}), 401
    return jsonify({'token': token, 'nombre': nombre})


@bp.route('/registrar-rostro', methods=['POST'])
@jwt_required()
def admin_registrar_rostro():
    """Un admin ya logueado (por password) agrega su rostro para poder loguearse asi despues."""
    admin_id = int(get_jwt_identity())
    data = request.get_json()
    vector = vector_desde_base64(data.get('imagen_base64', ''))
    if vector is None:
        return jsonify({'error': 'No se detecto un rostro valido'}), 400
    ok = guardar_vector_facial_admin(admin_id, vector_a_json(vector))
    return jsonify({'mensaje': 'Rostro guardado' if ok else 'Error al guardar'}), (200 if ok else 500)
