# backend/app.py
# Punto de entrada del servidor Flask.
#
# La logica de cada grupo de endpoints vive en backend/routes/ (usuarios,
# asistencia, justificaciones, excepciones, resumen, admin_auth) para no
# tener todo en un solo archivo gigante. Este archivo solo arma la app y
# registra esos blueprints -- si agregas un nuevo grupo de endpoints, se
# registra en backend/routes/__init__.py, no aqui.

import os

from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from backend.config import config
from backend.routes import registrar_blueprints


def crear_app() -> Flask:
    app = Flask(__name__)
    CORS(app)

    app.config['JWT_SECRET_KEY'] = config.JWT_SECRET_KEY
    JWTManager(app)

    registrar_blueprints(app)
    return app


# Los tests (backend/tests/) importan esta variable directo:
# "from backend.app import app" -- se mantiene por compatibilidad.
app = crear_app()

if __name__ == '__main__':
    print('Servidor iniciado en http://localhost:5000')
    app.run(debug=True, port=int(os.getenv('FLASK_PORT', 5000)))
