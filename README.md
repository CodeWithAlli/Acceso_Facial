# Sistema de Acceso Facial - Asistencia (Supabase)

Sistema de control de asistencia por reconocimiento facial para empresa o
colegio. Marca ingreso y salida automaticamente (una vez cada uno por dia),
calcula faltas y descuentos, permite registrar vacaciones/descanso medico,
y justificar inasistencias desde un panel de administrador.

Existe ademas un cliente Android (WebView) en un repositorio aparte, que
simplemente abre este mismo frontend dentro de una app nativa para
instalarla como kiosco en una tablet.

## Requisitos previos
- Python 3.10+
- Cuenta de Supabase (gratis) con un proyecto creado
- **Node/npm NO es necesario para nada de este proyecto** — el frontend es
  HTML/JS plano, sin build ni dependencias de Node.

## 1. Base de datos (Supabase)
Entra a tu proyecto en https://supabase.com/dashboard > **SQL Editor > New query**,
y corre estos scripts EN ESTE ORDEN (cada uno con su propio "Run"):

1. `database/supabase_schema.sql` — crea las tablas base
2. `database/supabase_seed.sql` — crea un admin de prueba (usuario `admin`,
   clave `admin123` — cambiala luego)
3. `database/migracion_estudiantes.sql` — agrega el soporte de estudiantes
4. `database/migracion_excepciones.sql` — agrega vacaciones / descanso medico
5. `database/migracion_soft_delete_accesos.sql` — borrado logico de marcaciones + papelera
6. `database/migracion_configuracion_salario.sql` — configuracion global (horario/horas extra) y sueldo individual por trabajador

Luego ve a **Project Settings > Database > Connection string > URI** y copia
esa URL para el `.env`.

## 2. Backend
```bash
cd backend
python -m venv venv
venv/Scripts/activate          # en Windows
pip install -r requirements.txt
```

Crea un archivo `.env` en la **raiz del proyecto** (no dentro de `backend/`)
con al menos `DATABASE_URL` (ver `backend/config.py` para la lista completa
de variables opcionales: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`,
`JWT_SECRET_KEY`, umbrales de reconocimiento, etc).

### Descargar los modelos de reconocimiento facial
Estos 2 archivos no vienen incluidos por su peso (van a `backend/models/`,
y `.gitignore` los excluye del repo). Instrucciones exactas en
`backend/models/DESCARGAR_MODELOS.txt` (o corre `descargar_modelos.sh` si
estas en Mac/Linux).

### Levantar el servidor
Desde la **raiz del proyecto** (un nivel arriba de `backend/`):
```bash
cd ..
python -m backend.app
```
Debe quedar escuchando en `http://localhost:5000`

## 3. Frontend
Levanta el frontend con el servidor simple de Python
```bash
cd frontend
python -m http.server 5500
```
Abre en el navegador: http://localhost:5500

## Flujo de uso
1. **Registrar persona**: en la pagina principal, escribe nombre completo,
   DNI y tipo (empleado/estudiante), y presiona "Capturar y Registrar".
2. **Marcar asistencia**: la persona simplemente se para frente a la camara
   — el sistema detecta el rostro, espera a que este estable, y marca
   automaticamente ingreso (primera vez del dia) o salida (segunda vez).
   Un tercer intento el mismo dia no se registra de nuevo.
3. **Panel de administrador** (`login.html`): con password o con rostro.
   Desde el dashboard se puede buscar a una persona (por nombre o DNI),
   ver su historial, calcular el resumen de faltas/descuento del mes,
   justificar una falta/tardanza ya ocurrida, o registrar vacaciones/
   descanso medico con anticipacion (esos dias no exigen marcacion y no
   cuentan como falta).

## Estructura del proyecto
```
backend/
  app.py                 arma la app Flask y registra los blueprints (rutas)
  auth.py                login de administrador (password o rostro)
  db.py                  acceso a Supabase (Postgres)
  config.py              variables de configuracion (lee el .env)
  routes/                cada archivo agrupa endpoints de un mismo tema
    usuarios.py             alta de personas, busqueda, asignar sueldo
    asistencia.py           marcacion automatica, historial, editar/eliminar (logico)
    justificaciones.py      justificar falta/tardanza ya ocurrida
    excepciones.py          vacaciones / descanso medico (planificadas)
    resumen.py               faltas, descuento y horas extra del periodo (mes o quincena)
    admin_auth.py            login del administrador
    configuracion.py         horario esperado y si la empresa paga horas extra
    _helpers.py              funciones compartidas entre los anteriores
  utils/
    vector_tools.py        reconocimiento facial (YuNet + SFace)
    voice.py                audios de bienvenida/despedida (gTTS)
    storage_supabase.py    subida de fotos/audios a Supabase Storage
  models/                 modelos .onnx (se descargan aparte, no van al repo)
  tests/                  pruebas con pytest
database/
  supabase_schema.sql        tablas base
  supabase_seed.sql          admin de prueba
  migracion_estudiantes.sql  soporte de estudiantes
  migracion_excepciones.sql  vacaciones / descanso medico
  migracion_soft_delete_accesos.sql  borrado logico + papelera
  migracion_configuracion_salario.sql  configuracion global + sueldo por trabajador
frontend/
  index.html              camara + registro + marcado automatico
  login.html              login del administrador
  dashboard.html          busqueda de persona, historial, resumen, excepciones
  scripts/core/           logica compartida (camara, auth, config, utils)
  scripts/dashboard/      logica propia del panel de administrador
  styles/main.css
docs/
  documentacion del proyecto (ver Word entregado aparte)
render.yaml               configuracion de deploy del backend en Render
```

## Notas importantes
- El backend habla con Supabase directo (Postgres), el frontend nunca toca
  Supabase directamente, siempre pasa por la API Flask.
- El umbral de similitud facial (`SIMILARITY_THRESHOLD` en `.env`) se debe
  ajustar con pruebas reales en tu ambiente (iluminacion, camara).
- Para agregar un nuevo grupo de endpoints: crea el archivo en
  `backend/routes/`, y registralo en `backend/routes/__init__.py`. No hace
  falta tocar `backend/app.py`.

## Antes de compartir o comprimir el proyecto
Si vas a mandar el proyecto por zip (para revision, respaldo, o a otra
persona), borra estas carpetas antes de comprimir — el proyecto pasa de
pesar cientos de megabytes a solo unos pocos kilobytes, y se recrean solas
al volver a instalar:

- **`backend/venv/`** — entorno virtual de Python, especifico de tu compu.
  Se recrea con `python -m venv venv`.
- **`backend/models/*.onnx`** — modelos de IA, pesados. Se vuelven a
  descargar con las instrucciones de `DESCARGAR_MODELOS.txt`.
- **`backend/__pycache__/`** y cualquier `__pycache__/` interno — archivos
  temporales que Python regenera solo.
- **`backend/uploads/fotos/`** — fotos de prueba, si las hay (deja la
  carpeta vacia si el codigo la necesita).
- Archivos ocultos del sistema (`.DS_Store`, `.vscode/`, etc).
- **`package-lock.json`** si aparece uno por error — este proyecto no usa
  Node, ese archivo no deberia existir aqui.
