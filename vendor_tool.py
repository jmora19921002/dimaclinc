"""
HERRAMIENTA DEL VENDOR — DimaClinic License Manager
===================================================
Aplicación independiente (NO forma parte del sistema del cliente).

El vendor la ejecuta en SU equipo y se conecta a la base de datos del cliente
(SQLite local o PostgreSQL remoto) para:

  1. Generar claves de licencia firmadas (cliente, plan, vigencia, máquina).
  2. Crear / restablecer el usuario 'soporte' (rol administrador) con una
     contraseña aleatoria que solo el vendor conoce (se muestra una sola vez).

Uso:
    python vendor_tool.py            -> http://127.0.0.1:5001

Configuración:
    La URL de la BD se ingresa en la interfaz o vía variable de entorno
    VENDOR_DB_URL. Ejemplos:
      sqlite:///C:/ruta/al/servidor/instance/medisoft.db
      postgresql://user:pass@host:5432/dimaclinic

Requisito: la BD del cliente debe existir (el sistema ya debe haberse ejecutado
al menos una vez para crear las tablas).
"""
import os
import re
import secrets
import sys
from datetime import date, timedelta

from flask import Flask, render_template_string, request, redirect, url_for, flash
from sqlalchemy import create_engine, text
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from licencia_core import generar_clave, parsear_clave, machine_fingerprint  # noqa: E402

app = Flask(__name__)
app.secret_key = os.environ.get('VENDOR_SECRET', secrets.token_hex(16))

DEFAULT_DB_URL = os.environ.get(
    'VENDOR_DB_URL',
    'sqlite:///' + os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'instance', 'medisoft.db'))

PLANES = ['trial', 'basico', 'profesional', 'empresarial']

PAGE = """<!DOCTYPE html>
<html lang="es"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DimaClinic — Vendor License Manager</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css" rel="stylesheet">
<style>body{background:#0f172a;color:#e2e8f0}.card{background:#1e293b;border:1px solid #334155}
.form-control,.form-select{background:#0f172a;color:#e2e8f0;border-color:#334155}
.btn-primary{background:#2563eb}.text-muted{color:#94a3b8!important}
code{color:#7dd3fc}</style></head><body>
<div class="container py-4" style="max-width:860px">
<h3 class="mb-1"><i class="fas fa-certificate text-warning me-2"></i>DimaClinic — Vendor License Manager</h3>
<p class="text-muted">Solo para uso del desarrollador. Genera licencias y gestiona el usuario soporte.</p>
{% with messages = get_flashed_messages(with_categories=true) %}
  {% for cat,msg in messages %}<div class="alert alert-{{cat}} alert-dismissible fade show">{{msg}}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>{% endfor %}
{% endwith %}

<div class="card p-3 mb-3">
  <form method="post" action="{{url_for('conectar')}}" class="row g-2 align-items-end">
    <div class="col-md-9"><label class="form-label">Base de datos del cliente</label>
      <input name="db_url" class="form-control font-monospace" value="{{db_url}}" required></div>
    <div class="col-md-3"><button class="btn btn-outline-light w-100"><i class="fas fa-plug me-1"></i>Conectar / Probar</button></div>
  </form>
  {% if conectado %}<div class="text-success mt-2 small"><i class="fas fa-check-circle me-1"></i>Conectado. {{info}}</div>{% endif %}
</div>

<div class="row g-3">
<div class="col-md-6">
<div class="card p-3 h-100">
  <h5><i class="fas fa-key text-warning me-2"></i>Generar Licencia</h5>
  <form method="post" action="{{url_for('generar')}}">
    <input type="hidden" name="db_url" value="{{db_url}}">
    <div class="mb-2"><label class="form-label">Cliente</label>
      <input name="cliente" class="form-control" placeholder="Ej: Clinica Sonrisas CA" required></div>
    <div class="row g-2 mb-2">
      <div class="col-6"><label class="form-label">Plan</label>
        <select name="plan" class="form-select">{% for p in planes %}<option value="{{p}}">{{p}}</option>{% endfor %}</select></div>
      <div class="col-6"><label class="form-label">Vigencia</label>
        <select name="modo_vigencia" class="form-select" onchange="document.getElementById('dias').style.display=this.value=='dias'?'':'none';document.getElementById('fec').style.display=this.value=='fecha'?'':'none'">
          <option value="dias">Días desde hoy</option><option value="fecha">Fecha exacta</option></select></div>
    </div>
    <div class="mb-2" id="dias"><label class="form-label">Días</label>
      <input name="dias" type="number" class="form-control" value="365" min="1"></div>
    <div class="mb-2" id="fec" style="display:none"><label class="form-label">Vencimiento</label>
      <input name="vencimiento" type="date" class="form-control"></div>
    <div class="mb-3"><label class="form-label">ID de máquina (opcional)</label>
      <input name="maquina" class="form-control font-monospace" placeholder="Vacío = se vincula al activar">
      <small class="text-muted">El cliente lo ve en su sistema → Soporte y Sistema → Licencia.</small></div>
    <button class="btn btn-primary w-100"><i class="fas fa-magic me-1"></i>Generar Clave</button>
  </form>
  {% if clave %}
  <div class="alert alert-warning mt-3 mb-0">
    <strong>Clave generada (entréguela al cliente):</strong><br>
    <code class="d-block mt-2 text-break" style="font-size:.8rem">{{clave}}</code>
    <button class="btn btn-sm btn-outline-light mt-2" onclick="navigator.clipboard.writeText('{{clave}}')"><i class="fas fa-copy me-1"></i>Copiar</button>
  </div>{% endif %}
</div>
</div>

<div class="col-md-6">
<div class="card p-3 h-100">
  <h5><i class="fas fa-user-shield text-info me-2"></i>Usuario Soporte</h5>
  <p class="text-muted small mb-2">Crea (o restablece) el usuario <code>soporte</code> con rol administrador.
  La contraseña se genera aleatoria y <strong>solo se muestra esta vez</strong>.</p>
  <form method="post" action="{{url_for('soporte')}}">
    <input type="hidden" name="db_url" value="{{db_url}}">
    <div class="mb-2"><label class="form-label">Email</label>
      <input name="email" type="email" class="form-control" value="soporte@dimaclinic.local"></div>
    <button class="btn btn-info w-100"><i class="fas fa-user-plus me-1"></i>Crear / Restablecer soporte</button>
  </form>
  {% if credenciales %}
  <div class="alert alert-success mt-3 mb-0">
    <strong>Credenciales de soporte (guárdelas, no se volverán a mostrar):</strong><br>
    Usuario: <code>{{credenciales[0]}}</code><br>
    Contraseña: <code>{{credenciales[1]}}</code>
  </div>{% endif %}
  <hr class="border-secondary">
  <h6 class="text-muted">Info de la instalación</h6>
  <ul class="small text-muted mb-0">
    <li>Usuarios en BD: <strong class="text-light">{{n_usuarios}}</strong></li>
    <li>Licencias registradas: <strong class="text-light">{{n_licencias}}</strong></li>
    <li>Secreto de firma: <strong class="text-light">{{secret_estado}}</strong></li>
  </ul>
</div>
</div>
</div>
</div>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
</body></html>"""


def _engine(db_url):
    if not db_url:
        raise ValueError('DB URL vacía')
    # sqlite:///ruta  -> absolutizar relativa al directorio del script
    if db_url.startswith('sqlite:///') and not db_url.startswith('sqlite:////'):
        path = db_url[len('sqlite:///'):]
        if not os.path.isabs(path) and ':' not in path[:2]:
            db_url = 'sqlite:///' + os.path.join(
                os.path.dirname(os.path.abspath(__file__)), path)
    return create_engine(db_url)


def _asegurar_secreto(engine):
    """Devuelve el secreto de firma; lo crea si no existe."""
    with engine.begin() as conn:
        conn.execute(text(
            'CREATE TABLE IF NOT EXISTS licencia_config '
            '(id INTEGER PRIMARY KEY, secret VARCHAR(128) NOT NULL)'))
        row = conn.execute(
            text('SELECT secret FROM licencia_config WHERE id = 1')).fetchone()
        if row:
            return row[0], 'ya existía'
        secret = secrets.token_hex(32)
        conn.execute(text(
            'INSERT INTO licencia_config (id, secret) VALUES (1, :s)'),
            {'s': secret})
        return secret, 'generado ahora'


def _info_instalacion(engine):
    info = {}
    try:
        with engine.connect() as conn:
            info['n_usuarios'] = conn.execute(
                text('SELECT COUNT(*) FROM usuario')).scalar() or 0
            info['n_licencias'] = conn.execute(
                text('SELECT COUNT(*) FROM licencia_sistema')).scalar() or 0
    except Exception:
        info['n_usuarios'] = info['n_licencias'] = '—'
    return info


def _render(**kw):
    return render_template_string(
        PAGE, planes=PLANES, db_url=kw.pop('db_url', DEFAULT_DB_URL), **kw)


@app.route('/')
def index():
    return _render()


@app.route('/conectar', methods=['POST'])
def conectar():
    db_url = request.form.get('db_url', DEFAULT_DB_URL).strip()
    try:
        engine = _engine(db_url)
        with engine.connect() as conn:
            conn.execute(text('SELECT 1'))
        secret, secret_estado = _asegurar_secreto(engine)
        info = _info_instalacion(engine)
        flash('Conexión exitosa a la base de datos.', 'success')
        return _render(db_url=db_url, conectado=True,
                       info=f"{info['n_usuarios']} usuarios, {info['n_licencias']} licencias",
                       n_usuarios=info['n_usuarios'],
                       n_licencias=info['n_licencias'],
                       secret_estado=secret_estado)
    except Exception as e:
        flash(f'No se pudo conectar: {e}', 'danger')
        return _render(db_url=db_url)


@app.route('/generar', methods=['POST'])
def generar():
    db_url = request.form.get('db_url', DEFAULT_DB_URL).strip()
    cliente = request.form.get('cliente', '').strip()
    plan = request.form.get('plan', 'estandar')
    if plan not in PLANES:
        plan = 'estandar'
    modo = request.form.get('modo_vigencia', 'dias')
    try:
        if modo == 'fecha' and request.form.get('vencimiento'):
            venc = date.fromisoformat(request.form['vencimiento'])
            kwargs = {'fecha_vencimiento': venc}
        else:
            dias = max(1, int(request.form.get('dias') or 365))
            kwargs = {'fecha_vencimiento': date.today() + timedelta(days=dias)}
    except Exception:
        flash('Fecha/días de vigencia inválidos.', 'danger')
        return redirect(url_for('index'))
    maquina = request.form.get('maquina', '').strip().upper() or None
    try:
        engine = _engine(db_url)
        secret, _ = _asegurar_secreto(engine)
        info = _info_instalacion(engine)
        clave = generar_clave(cliente=cliente, plan=plan, machine=maquina,
                              secret=secret, **kwargs)
        return _render(db_url=db_url, conectado=True, clave=clave,
                       n_usuarios=info['n_usuarios'],
                       n_licencias=info['n_licencias'],
                       secret_estado='ok')
    except Exception as e:
        flash(f'Error al generar licencia: {e}', 'danger')
        return _render(db_url=db_url)


@app.route('/soporte', methods=['POST'])
def soporte():
    db_url = request.form.get('db_url', DEFAULT_DB_URL).strip()
    email = request.form.get('email', '').strip() or 'soporte@dimaclinic.local'
    username = 'soporte'
    password = secrets.token_urlsafe(12)
    try:
        engine = _engine(db_url)
        secret, _ = _asegurar_secreto(engine)
        pw_hash = generate_password_hash(password)
        with engine.begin() as conn:
            # La tabla usuario debe existir (el sistema ya corrió una vez)
            existe = conn.execute(text(
                'SELECT id FROM usuario WHERE username = :u'),
                {'u': username}).fetchone()
            if existe:
                conn.execute(text(
                    'UPDATE usuario SET password_hash = :p, email = :e, '
                    'rol = \'administrador\', activo = TRUE WHERE id = :i'),
                    {'p': pw_hash, 'e': email, 'i': existe[0]})
                accion = 'restablecido'
            else:
                # Columnas según modelo Usuario de app.py
                conn.execute(text(
                    'INSERT INTO usuario (username, email, password_hash, rol, '
                    'nombre_completo, activo, fecha_registro) VALUES '
                    '(:u, :e, :p, \'administrador\', \'Soporte DimaClinic\', '
                    'TRUE, CURRENT_TIMESTAMP)'),
                    {'u': username, 'e': email, 'p': pw_hash})
                accion = 'creado'
        info = _info_instalacion(engine)
        flash(f'Usuario soporte {accion} correctamente.', 'success')
        return _render(db_url=db_url, conectado=True,
                       credenciales=(username, password),
                       n_usuarios=info['n_usuarios'],
                       n_licencias=info['n_licencias'],
                       secret_estado='ok')
    except Exception as e:
        flash(f'Error con el usuario soporte: {e}', 'danger')
        return _render(db_url=db_url)


@app.route('/verificar', methods=['POST'])
def verificar():
    """Verifica una clave contra el secreto de la BD conectada."""
    db_url = request.form.get('db_url', DEFAULT_DB_URL).strip()
    clave = request.form.get('clave', '').strip()
    try:
        engine = _engine(db_url)
        secret, _ = _asegurar_secreto(engine)
        payload, error = parsear_clave(clave, secret)
        if error:
            flash(error, 'danger')
        else:
            flash(f"Clave VÁLIDA — cliente: {payload.get('c')}, plan: {payload.get('p')}, "
                  f"vence: {payload.get('v')}", 'success')
    except Exception as e:
        flash(f'Error: {e}', 'danger')
    return redirect(url_for('index'))


if __name__ == '__main__':
    print('=' * 60)
    print(' DimaClinic Vendor License Manager')
    print(' Solo para uso del desarrollador')
    print('=' * 60)
    print(f' BD por defecto: {DEFAULT_DB_URL}')
    print(' Abriendo http://127.0.0.1:5001 ...')
    app.run(host='127.0.0.1', port=5001, debug=False)
