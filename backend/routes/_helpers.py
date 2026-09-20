# backend/routes/_helpers.py
# Funciones compartidas entre varios blueprints (no son endpoints en si).

import base64
import uuid
from datetime import datetime

from backend.config import config
from backend.utils.storage_supabase import subir_archivo


def guardar_imagen_base64(b64: str) -> str:
    """Sube la foto al bucket 'rostros' de Supabase Storage y retorna su URL publica."""
    datos  = base64.b64decode(b64.split(',')[-1])
    nombre = f'{uuid.uuid4().hex}.jpg'
    return subir_archivo('rostros', nombre, datos, 'image/jpeg')


def es_fuera_de_horario(usuario: dict, tipo_evento: str) -> bool:
    """Compara la hora actual contra el horario esperado del usuario (o el default)."""
    ahora = datetime.now().time()
    tolerancia = config.TOLERANCIA_MINUTOS

    if tipo_evento == 'ingreso':
        limite = usuario.get('hora_entrada_esperada') or datetime.strptime(config.HORA_ENTRADA_DEFAULT, '%H:%M').time()
        minutos_diferencia = (ahora.hour * 60 + ahora.minute) - (limite.hour * 60 + limite.minute)
        return minutos_diferencia > tolerancia
    else:  # salida
        limite = usuario.get('hora_salida_esperada') or datetime.strptime(config.HORA_SALIDA_DEFAULT, '%H:%M').time()
        minutos_diferencia = (limite.hour * 60 + limite.minute) - (ahora.hour * 60 + ahora.minute)
        return minutos_diferencia > tolerancia   # salio mas temprano de lo esperado
