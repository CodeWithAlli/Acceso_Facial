# backend/routes/asistencia.py
# El evento de marcacion (ingreso/salida automatico), el historial de
# eventos, y la edicion manual de un registro por parte del admin.

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from backend.db import (
    obtener_rostros_todos, obtener_usuario_por_id, accesos_de_hoy,
    registrar_acceso, editar_acceso_manual, eliminar_acceso, obtener_historial,
    listar_accesos_eliminados, obtener_configuracion
)
from backend.utils.vector_tools import vector_desde_base64, encontrar_mejor_coincidencia
from backend.utils.voice import (
    audio_bienvenida, audio_despedida, audio_ya_registrado, audio_acceso_denegado
)
from backend.auth import verificar_rostro_admin
from backend.routes._helpers import es_fuera_de_horario

bp = Blueprint('asistencia', __name__, url_prefix='/api')


@bp.route('/evento', methods=['POST'])
def evento_asistencia():
    """
    Recibe: { imagen_base64 }
    Reconoce el rostro y decide AUTOMATICAMENTE si es ingreso o salida:
      - Si hoy no tiene ingreso registrado  -> registra ingreso.
      - Si ya tiene ingreso pero no salida  -> registra salida.
      - Si ya tiene ambos (ingreso Y salida de hoy) -> no inserta de nuevo,
        avisa que ya completo su asistencia del dia.
    """
    data   = request.get_json()
    imagen = data.get('imagen_base64', '')
    if not imagen:
        return jsonify({'error': 'imagen_base64 es requerida'}), 400

    vector = vector_desde_base64(imagen)
    if vector is None:
        return jsonify({'acceso': False, 'mensaje': 'Sin rostro detectado'}), 200

    rostros = obtener_rostros_todos()
    uid, nombre, sim = encontrar_mejor_coincidencia(vector, rostros)

    if uid is None:
        audio_path = audio_acceso_denegado()
        return jsonify({
            'acceso': False,
            'similitud': round(sim, 4),
            'mensaje': 'Rostro no reconocido',
            'audio_url': audio_path  # ya es una URL publica absoluta de Supabase Storage
        })

    usuario = obtener_usuario_por_id(uid)
    cfg = obtener_configuracion()
    hoy = accesos_de_hoy(uid)

    if hoy['ingreso'] is None:
        fuera = es_fuera_de_horario(usuario, 'ingreso', cfg)
        registrar_acceso(uid, 'ingreso', fuera)
        audio_path = audio_bienvenida(uid, nombre)
        return jsonify({
            'acceso': True, 'evento': 'ingreso', 'usuario_id': uid, 'nombre': nombre,
            'fuera_de_horario': fuera, 'similitud': round(sim, 4),
            'audio_url': audio_path
        })

    if hoy['salida'] is None:
        fuera = es_fuera_de_horario(usuario, 'salida', cfg)
        registrar_acceso(uid, 'salida', fuera)
        audio_path = audio_despedida(uid, nombre)
        return jsonify({
            'acceso': True, 'evento': 'salida', 'usuario_id': uid, 'nombre': nombre,
            'fuera_de_horario': fuera, 'similitud': round(sim, 4),
            'audio_url': audio_path
        })

    # Ya tiene ingreso Y salida hoy: no se permite un tercer registro.
    audio_path = audio_ya_registrado(nombre)
    return jsonify({
        'acceso': True, 'evento': 'ya_completo', 'usuario_id': uid, 'nombre': nombre,
        'mensaje': f'{nombre} ya registro ingreso y salida hoy',
        'audio_url': audio_path
    })


@bp.route('/historial', methods=['GET'])
@jwt_required()
def historial():
    """
    GET /api/historial?limite=50            -> historial general
    GET /api/historial?usuario_id=3&limite=50 -> historial de una sola persona
    (el dashboard evalua a la persona buscada, no a todos a la vez)
    """
    limite     = request.args.get('limite', 50, type=int)
    usuario_id = request.args.get('usuario_id', type=int)
    datos = obtener_historial(usuario_id=usuario_id, limite=limite)
    for d in datos:
        if d.get('hora'):
            d['hora'] = str(d['hora'])
        if d.get('fecha'):
            d['fecha'] = str(d['fecha'])
    return jsonify(datos)


@bp.route('/accesos/<int:acceso_id>', methods=['PUT'])
@jwt_required()
def put_acceso(acceso_id):
    admin_id = int(get_jwt_identity())
    data = request.get_json()
    ok = editar_acceso_manual(acceso_id, data['hora'], admin_id)
    if not ok:
        return jsonify({'error': 'Registro no encontrado'}), 404
    return jsonify({'mensaje': 'Registro actualizado'})


@bp.route('/accesos/<int:acceso_id>', methods=['DELETE'])
@jwt_required()
def delete_acceso(acceso_id):
    """
    Elimina una marcacion mal registrada (ej. el empleado marco 2 veces por
    error). Requiere sesion de admin (JWT, sin importar si entro por
    password o rostro) Y ADEMAS una foto fresca del admin en este mismo
    request, para confirmar que quien borra es realmente un administrador
    frente a la camara en ese momento -- no basta con tener el token.

    Body: { imagen_base64 }
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json()
    imagen = data.get('imagen_base64', '')
    if not imagen:
        return jsonify({'error': 'imagen_base64 es requerida para confirmar la eliminacion'}), 400

    vector = vector_desde_base64(imagen)
    if vector is None:
        return jsonify({'error': 'No se detecto un rostro valido en la imagen'}), 400

    if not verificar_rostro_admin(admin_id, vector):
        return jsonify({'error': 'El rostro no coincide con el administrador de la sesion actual'}), 403

    ok = eliminar_acceso(acceso_id, admin_id)
    if not ok:
        return jsonify({'error': 'Registro no encontrado'}), 404
    return jsonify({'mensaje': 'Marcacion eliminada correctamente'})


@bp.route('/accesos/eliminados', methods=['GET'])
@jwt_required()
def get_accesos_eliminados():
    """
    Papelera de solo lectura: cualquier admin logueado ve exactamente lo
    mismo (no se filtra por quien tiene la sesion abierta). No existe un
    endpoint para restaurar ni editar desde aqui -- es solo para auditar.
    """
    limite = request.args.get('limite', 100, type=int)
    datos = listar_accesos_eliminados(limite=limite)
    for d in datos:
        if d.get('hora'):
            d['hora'] = str(d['hora'])
        if d.get('eliminado_en'):
            d['eliminado_en'] = str(d['eliminado_en'])
        if d.get('fecha'):
            d['fecha'] = str(d['fecha'])
    return jsonify(datos)
