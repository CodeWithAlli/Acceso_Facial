# backend/routes/excepciones.py
# Vacaciones y descanso medico: se PLANIFICAN antes (a diferencia de una
# justificacion, que corrige una falta ya ocurrida). Mientras dura el
# rango, la persona no necesita marcar su rostro y esos dias no cuentan
# como falta (ver backend/routes/resumen.py).

from datetime import datetime

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from backend.config import config
from backend.db import crear_excepcion, listar_excepciones, dias_descanso_medico_previos

bp = Blueprint('excepciones', __name__, url_prefix='/api')


@bp.route('/excepciones', methods=['POST'])
@jwt_required()
def post_excepcion():
    """
    Requiere header Authorization: Bearer <token>.
    Body: { usuario_id, tipo: 'vacaciones'|'descanso_medico',
            fecha_inicio: 'YYYY-MM-DD', fecha_fin: 'YYYY-MM-DD', motivo }

    Para 'descanso_medico' se calcula automaticamente cuantos dias de ESTA
    excepcion caen dentro del tope de 20 dias/año (pagados directo por el
    empleador) y cuantos caen despues (pagados igual, pero van a reembolso
    EsSalud via CITT), sumando lo que este usuario ya acumulo ese año.
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json()

    usuario_id   = data.get('usuario_id')
    tipo         = data.get('tipo', '').strip()
    fecha_inicio = data.get('fecha_inicio')
    fecha_fin    = data.get('fecha_fin')
    motivo       = data.get('motivo', '').strip()

    if not usuario_id or not fecha_inicio or not fecha_fin:
        return jsonify({'error': 'usuario_id, fecha_inicio y fecha_fin son requeridos'}), 400
    if tipo not in ('vacaciones', 'descanso_medico'):
        return jsonify({'error': "tipo debe ser 'vacaciones' o 'descanso_medico'"}), 400

    inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
    fin    = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
    if fin < inicio:
        return jsonify({'error': 'fecha_fin no puede ser anterior a fecha_inicio'}), 400

    dias_tramo_empleador = None
    dias_tramo_essalud   = None
    aviso_essalud        = None

    if tipo == 'descanso_medico':
        dias_esta_excepcion = (fin - inicio).days + 1
        dias_previos = dias_descanso_medico_previos(usuario_id, inicio.year, inicio)

        tope = config.TOPE_DIAS_DESCANSO_MEDICO_EMPLEADOR  # 20 por defecto
        dias_tramo_empleador = max(0, min(dias_esta_excepcion, tope - dias_previos))
        dias_tramo_essalud   = dias_esta_excepcion - dias_tramo_empleador

        if dias_tramo_essalud > 0:
            aviso_essalud = (
                f'{dias_tramo_essalud} dia(s) de esta excepcion superan el tope de '
                f'{tope} dias/año pagados directo por la empresa. Se siguen pagando '
                f'igual, pero corresponde tramitar el reembolso ante EsSalud con el '
                f'CITT del trabajador.'
            )

    eid = crear_excepcion(
        usuario_id, tipo, inicio, fin, motivo, admin_id,
        dias_tramo_empleador, dias_tramo_essalud
    )
    if eid is None:
        return jsonify({'error': 'No se pudo guardar la excepcion'}), 500

    respuesta = {'mensaje': 'Excepcion registrada correctamente', 'excepcion_id': eid}
    if tipo == 'descanso_medico':
        respuesta.update({
            'dias_tramo_empleador': dias_tramo_empleador,
            'dias_tramo_essalud': dias_tramo_essalud,
            'aviso_essalud': aviso_essalud
        })
    return jsonify(respuesta), 201


@bp.route('/excepciones/<int:usuario_id>', methods=['GET'])
def get_excepciones(usuario_id):
    desde = request.args.get('desde')
    hasta = request.args.get('hasta')
    return jsonify(listar_excepciones(usuario_id, desde, hasta))
