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


def es_fuera_de_horario(usuario: dict, tipo_evento: str, cfg: dict) -> bool:
    """
    Compara la hora actual contra el horario esperado del usuario (si tiene
    uno propio distinto) o, si no, el de la configuracion global editable
    desde el panel de admin (cfg = db.obtener_configuracion()). Ya no
    depende de valores fijos en .env, para que el mismo sistema sirva para
    otra empresa con solo cambiar la configuracion desde la pantalla.
    """
    ahora = datetime.now().time()
    tolerancia = cfg['tolerancia_minutos']

    if tipo_evento == 'ingreso':
        limite = usuario.get('hora_entrada_esperada') or cfg['hora_entrada_esperada']
        minutos_diferencia = (ahora.hour * 60 + ahora.minute) - (limite.hour * 60 + limite.minute)
        return minutos_diferencia > tolerancia
    else:  # salida
        limite = usuario.get('hora_salida_esperada') or cfg['hora_salida_esperada']
        minutos_diferencia = (limite.hour * 60 + limite.minute) - (ahora.hour * 60 + ahora.minute)
        return minutos_diferencia > tolerancia   # salio mas temprano de lo esperado
