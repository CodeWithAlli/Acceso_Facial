# backend/routes/__init__.py
# Punto unico donde se registran todos los grupos de endpoints (blueprints).
# Si agregas un nuevo archivo de rutas, solo tienes que importarlo y
# registrarlo aqui -- backend/app.py no necesita tocarse.


def registrar_blueprints(app):
    from backend.routes.usuarios import bp as usuarios_bp
    from backend.routes.asistencia import bp as asistencia_bp
    from backend.routes.justificaciones import bp as justificaciones_bp
    from backend.routes.excepciones import bp as excepciones_bp
    from backend.routes.resumen import bp as resumen_bp
    from backend.routes.admin_auth import bp as admin_auth_bp
    from backend.routes.configuracion import bp as configuracion_bp

    app.register_blueprint(usuarios_bp)
    app.register_blueprint(asistencia_bp)
    app.register_blueprint(justificaciones_bp)
    app.register_blueprint(excepciones_bp)
    app.register_blueprint(resumen_bp)
    app.register_blueprint(admin_auth_bp)
    app.register_blueprint(configuracion_bp)
