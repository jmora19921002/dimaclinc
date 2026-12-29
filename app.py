
import sys as _sys
if __name__ == '__main__':
    # Evita la importación circular con routes/clinico.py cuando app.py se
    # ejecuta directamente: el módulo corre como __main__ y `from app import`
    # re-ejecutaría todo el archivo. Al aliasar el módulo, clinico.py recibe
    # este MISMO objeto ya completo.
    _sys.modules['app'] = _sys.modules[__name__]

from flask import jsonify
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, abort, send_file
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from flask import render_template_string
from xhtml2pdf import pisa
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email.utils import formatdate
from email import encoders
import tempfile
import json
from flask_sqlalchemy import SQLAlchemy
from flask_socketio import SocketIO, emit
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from functools import wraps
def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            if current_user.rol not in roles:
                flash('Acceso denegado: permisos insuficientes.', 'danger')
                return abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Nuevo decorador para permisos granulares
def permission_required(modulo, accion):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            
            # Verificar si el usuario tiene el permiso específico
            tiene_permiso = False
            # Para administradores, permitir todo
            if current_user.rol == 'administrador':
                tiene_permiso = True
            else:
                # Verificar permisos específicos del usuario
                permiso_usuario = PermisoUsuario.query.join(Permiso).filter(
                    PermisoUsuario.usuario_id == current_user.id,
                    Permiso.modulo == modulo,
                    Permiso.accion == accion
                ).first()
                
                if permiso_usuario:
                    if accion == 'crear' and permiso_usuario.puede_crear:
                        tiene_permiso = True
                    elif accion == 'leer' and permiso_usuario.puede_leer:
                        tiene_permiso = True
                    elif accion == 'actualizar' and permiso_usuario.puede_actualizar:
                        tiene_permiso = True
                    elif accion == 'eliminar' and permiso_usuario.puede_eliminar:
                        tiene_permiso = True
            
            if not tiene_permiso:
                flash('Acceso denegado: permisos insuficientes.', 'danger')
                return abort(403)
                
            return f(*args, **kwargs)
        return decorated_function
    return decorator
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, date
import os

from config import config, guardar_motor_bd
import os

# Cuando la app es un ejecutable PyInstaller (exe), templates/ y static/ viven
# en la carpeta interna (_MEIPASS); en desarrollo se usan las rutas normales.
_BASE_RECURSOS = (getattr(_sys, '_MEIPASS', None) or os.path.dirname(os.path.abspath(__file__))
                  if getattr(_sys, 'frozen', False)
                  else os.path.dirname(os.path.abspath(__file__)))
app = Flask(__name__,
            template_folder=os.path.join(_BASE_RECURSOS, 'templates'),
            static_folder=os.path.join(_BASE_RECURSOS, 'static'))
app.config.from_object(config[os.environ.get('FLASK_ENV', 'development')])
db = SQLAlchemy(app)

# Configurar SocketIO con timeouts y parámetros seguros
socketio = SocketIO(app, 
                    cors_allowed_origins="*",
                    async_mode='threading',
                    ping_timeout=10,
                    ping_interval=5,
                    logger=False,
                    engineio_logger=False)

# Healthcheck ligero para el loader estático (sin BD ni autenticación).
# Permite que la pantalla de espera en GitHub Pages/Static Site detecte
# cuándo la instancia gratuita de Render terminó de despertar.
@app.route('/ping', methods=['GET', 'HEAD'])
def ping():
    response = jsonify({"status": "ok"})
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response

# Modelo para Bioanalista
class Bioanalista(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rif = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(50))  # Tipo de bioanalista
    direccion = db.Column(db.Text)
    email = db.Column(db.String(120), unique=True, nullable=False)
    telefono = db.Column(db.String(20))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    activo = db.Column(db.Boolean, default=True)  # Estado activo/inactivo
    # Campos adicionales para información completa
    cedula = db.Column(db.String(20))
    fecha_nacimiento = db.Column(db.Date)
    genero = db.Column(db.String(10))
    telefono_secundario = db.Column(db.String(20))
    licencia = db.Column(db.String(50))
    universidad = db.Column(db.String(100))
    anio_graduacion = db.Column(db.Integer)
    experiencia_anos = db.Column(db.Integer)
    horario = db.Column(db.String(200))
    areas_especializacion = db.Column(db.Text)
    certificaciones = db.Column(db.Text)
    fecha_contratacion = db.Column(db.Date)
    tipo_contrato = db.Column(db.String(50))
    turno = db.Column(db.String(50))
    sueldo = db.Column(db.Float)
    observaciones = db.Column(db.Text)
    # Relación con análisis realizados
    analisis_realizados = db.relationship('AnalisisBioanalista', backref='bioanalista', lazy=True)

# Modelo para Radiólogo
class Radiologo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rif = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(50))  # Tipo de radiólogo
    direccion = db.Column(db.Text)
    email = db.Column(db.String(120), unique=True, nullable=False)
    telefono = db.Column(db.String(20))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    activo = db.Column(db.Boolean, default=True)  # Estado activo/inactivo
    # Campos adicionales para información completa
    cedula = db.Column(db.String(20))
    fecha_nacimiento = db.Column(db.Date)
    genero = db.Column(db.String(10))
    telefono_secundario = db.Column(db.String(20))
    licencia = db.Column(db.String(50))
    universidad = db.Column(db.String(100))
    anio_graduacion = db.Column(db.Integer)
    experiencia_anos = db.Column(db.Integer)
    horario = db.Column(db.String(200))
    areas_especializacion = db.Column(db.Text)
    certificaciones = db.Column(db.Text)
    fecha_contratacion = db.Column(db.Date)
    tipo_contrato = db.Column(db.String(50))
    turno = db.Column(db.String(50))
    sueldo = db.Column(db.Float)
    observaciones = db.Column(db.Text)

# Modelo para Análisis realizados por Bioanalistas
class AnalisisBioanalista(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bioanalista_id = db.Column(db.Integer, db.ForeignKey('bioanalista.id'), nullable=False)
    examen_id = db.Column(db.Integer, db.ForeignKey('examen.id'), nullable=False)
    fecha_analisis = db.Column(db.DateTime, default=datetime.utcnow)
    resultados = db.Column(db.Text)
    observaciones = db.Column(db.Text)
    # Relación con examen
    examen = db.relationship('Examen', backref='analisis_bioanalista')

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Rutas de chat privado y lista de usuarios (después de inicialización de Flask)
@app.route('/chat/usuarios')
@login_required
def chat_usuarios():
    usuarios = Usuario.query.filter(Usuario.username != current_user.username).all()
    return jsonify([{'username': u.username, 'nombre': u.nombre_completo} for u in usuarios])

@app.route('/chat/<destinatario>')
@login_required
def chat_privado(destinatario):
    mensajes = MensajeChat.query.filter(
        ((MensajeChat.remitente == current_user.username) & (MensajeChat.destinatario == destinatario)) |
        ((MensajeChat.remitente == destinatario) & (MensajeChat.destinatario == current_user.username))
    ).order_by(MensajeChat.fecha.asc()).all()
    return render_template('chat_privado.html', username=current_user.username, destinatario=destinatario, mensajes=mensajes)

# Flask-Login user loader
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Usuario, int(user_id))

# Modelos de la base de datos

# Modelos para Administración

# --- PDF y envío de correo ---
def generar_pdf_receta(nombre_paciente, medicamentos, instrucciones):
    # Renderizar HTML de receta (puedes personalizar este HTML para que sea igual al de impresión)
    from datetime import datetime
    empresa = None
    try:
        from app import Empresa
        empresa = Empresa.query.first()
    except Exception:
        pass
    fecha = datetime.now().strftime('%d/%m/%Y')
    empresa_html = ''
    if empresa:
        empresa_html = f"""
            <div class='empresa'>
                {empresa.razon_social}<br>
                RIF: {empresa.rif}<br>
                {empresa.direccion}
            </div>
        """
    else:
        empresa_html = "<div class='empresa'>RECETA MÉDICA</div>"
    # Medicamentos como lista
    if medicamentos:
        meds_html = ''.join(f'<li>{m.strip()}</li>' for m in medicamentos.split(',') if m.strip())
    else:
        meds_html = '<li>No especificados</li>'
    html = f'''
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; }}
            .receta-container {{ max-width: 700px; margin: auto; border: 2px solid #000; padding: 30px; }}
            .titulo {{ text-align: center; font-size: 22px; font-weight: bold; margin-bottom: 20px; }}
            .empresa {{ text-align: center; font-size: 16px; margin-bottom: 10px; }}
            .datos-paciente {{ margin-bottom: 20px; }}
            .seccion {{ margin-bottom: 18px; }}
            .medicamentos-lista {{ margin-left: 20px; }}
            .firma {{ margin-top: 40px; text-align: right; }}
            .firma-linea {{ margin-top: 40px; border-top: 1px solid #000; width: 250px; float: right; }}
        </style>
    </head>
    <body>
        <div class="receta-container">
            {empresa_html}
            <div class="titulo">Receta Médica</div>
            <div class="datos-paciente">
                <strong>Paciente:</strong> {nombre_paciente}<br>
                <strong>Fecha:</strong> {fecha}
            </div>
            <div class="seccion">
                <strong>Medicamentos:</strong>
                <ul class="medicamentos-lista">
                    {meds_html}
                </ul>
            </div>
            <div class="seccion">
                <strong>Instrucciones:</strong><br>
                {instrucciones.replace('\n', '<br>')}
            </div>
            <div class="firma">
                <div class="firma-linea"></div>
                <div>Firma y Sello</div>
            </div>
        </div>
    </body>
    </html>
    '''
    temp = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
    with open(temp.name, "w+b") as pdf_file:
        pisa.CreatePDF(html, dest=pdf_file)
    return temp.name

def enviar_email_con_pdf(destinatario, asunto, cuerpo, pdf_path):
    empresa = Empresa.query.first()
    if not empresa or not empresa.correo_emisor or not empresa.correo_password or not empresa.smtp_server or not empresa.smtp_port:
        raise Exception('No hay configuración de correo emisor en la base de datos.')
    remitente = (empresa.correo_emisor or '').strip()
    password = (empresa.correo_password or '').strip()
    smtp_server = (empresa.smtp_server or '').strip()
    smtp_port = int(empresa.smtp_port or 587)
    destinatario = (destinatario or '').strip()
    print(f"Remitente: {remitente}, Destinatario: {destinatario}, SMTP: {smtp_server}, Puerto: {smtp_port}")
    if not remitente or not destinatario:
        print(f"[DEBUG] remitente='{remitente}' destinatario='{destinatario}'")
        raise Exception(f'El correo emisor o destinatario está vacío o mal escrito. remitente="{remitente}" destinatario="{destinatario}"')
    msg = MIMEMultipart()
    msg['From'] = remitente
    msg['To'] = destinatario
    msg['Date'] = formatdate(localtime=True)
    msg['Subject'] = asunto
    msg.attach(MIMEText(cuerpo, 'plain', 'utf-8'))
    with open(pdf_path, 'rb') as f:
        part = MIMEBase('application', 'pdf')
        part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', 'attachment', filename='receta.pdf')
        msg.attach(part)
    smtp = smtplib.SMTP(smtp_server, smtp_port)
    smtp.ehlo()
    smtp.starttls()
    smtp.ehlo()
    smtp.login(remitente, password)
    smtp.sendmail(remitente, [destinatario], msg.as_string())
    smtp.quit()

@app.route('/validar_correo', methods=['POST'])
@login_required
def validar_correo():
    data = request.get_json()
    correo = data.get('correo')
    password = data.get('password')
    smtp = data.get('smtp')
    port = int(data.get('port'))
    try:
        server = smtplib.SMTP(smtp, port, timeout=10)
        server.starttls()
        server.login(correo, password)
        server.quit()
        return jsonify(ok=True, msg='¡Conexión y autenticación exitosa!')
    except Exception as e:
        return jsonify(ok=False, msg=f'Error: {str(e)}')


@app.route('/orden_laboratorio', methods=['POST'])
@login_required
def orden_laboratorio():
    try:
        data = request.get_json()
        consulta_id = data.get('consulta_id')
        examenes = data.get('examenes', [])
        if not consulta_id or not examenes:
            return jsonify({'success': False, 'error': 'Datos incompletos'}), 400

        # Buscar la consulta
        consulta = Consulta.query.get(consulta_id)
        if not consulta:
            return jsonify({'success': False, 'error': 'Consulta no encontrada'}), 404

        # Crear la orden de laboratorio usando el modelo Examen personalizado
        for ex in examenes:
            nuevo_examen = Examen(
                paciente_id=consulta.paciente_id,
                medico_solicitante_id=consulta.medico_id,
                fecha_solicitud=datetime.utcnow(),
                motivo=ex.get('descripcion', ''),
                tipo_examen=ex.get('tipo', ''),
                valores_resultados="",
                estado="solicitado",
                observaciones=""
            )
            db.session.add(nuevo_examen)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/enviar_receta/<int:paciente_id>', methods=['POST'])
@login_required
def enviar_receta(paciente_id):
    from flask import jsonify
    nombre_paciente = request.form.get('nombre_paciente', 'Paciente')
    instrucciones = request.form.get('instrucciones', '')
    destinatario = request.form.get('email', 'destino@correo.com')
    tratamientos_json = request.form.get('tratamientos_json', None)
    detalles_html = ''
    if tratamientos_json:
        import json
        try:
            tratamientos = json.loads(tratamientos_json)
            detalles_html = '<ul class="medicamentos-lista">'
            for tr in tratamientos:
                nombre = tr.get('medicamento', tr.get('nombre', ''))
                dosis = tr.get('dosis', '')
                frecuencia = tr.get('frecuencia', '')
                duracion = tr.get('duracion', '')
                # Ejemplo: Paracetamol 500mg, 1 tableta cada 8 horas por 5 días
                linea = f"<li>{nombre} {dosis}, {frecuencia} por {duracion}</li>"
                detalles_html += linea
            detalles_html += '</ul>'
        except Exception:
            detalles_html = '<ul><li>Error al procesar tratamientos</li></ul>'
    pdf_path = generar_pdf_receta_detallada(nombre_paciente, detalles_html, instrucciones)
    try:
        enviar_email_con_pdf(destinatario, 'Receta Médica', 'Adjunto su receta en PDF.', pdf_path)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(success=True)
        else:
            flash('Receta enviada por correo electrónico.', 'success')
    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(success=False, error=str(e))
        else:
            flash(f'Error al enviar la receta: {e}', 'danger')
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify(success=False, error='Error desconocido')
    return redirect(url_for('nueva_consulta'))
@app.route('/enviar_orden_examenes/<int:paciente_id>', methods=['POST'])
@login_required
def enviar_orden_examenes(paciente_id):
    from flask import jsonify
    nombre_paciente = request.form.get('nombre_paciente', 'Paciente')
    instrucciones = request.form.get('instrucciones', '')
    destinatario = request.form.get('email', 'destino@correo.com')
    examenes_json = request.form.get('examenes_json', None)
    detalles_html = ''
    if examenes_json:
        import json
        try:
            examenes = json.loads(examenes_json)
            detalles_html = '<ul>'
            for ex in examenes:
                detalles_html += f'<li><b>Tipo de Examen:</b> {ex.get("tipo", "")} '
                if ex.get('valores'):
                    detalles_html += f'| <b>Valores:</b> {ex.get("valores", "")}'
                detalles_html += '</li>'
            detalles_html += '</ul>'
        except Exception:
            detalles_html = '<i>Error al procesar exámenes</i>'
    pdf_path = generar_pdf_orden_examenes(nombre_paciente, detalles_html, instrucciones)
    try:
        enviar_email_con_pdf(destinatario, 'Orden de Exámenes', 'Adjunto su orden de exámenes en PDF.', pdf_path)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(success=True)
        else:
            flash('Orden de exámenes enviada por correo electrónico.', 'success')
    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(success=False, error=str(e))
        else:
            flash(f'Error al enviar el correo: {str(e)}', 'danger')
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify(success=False, error='Error desconocido')
    return redirect(url_for('nueva_consulta'))

# Nueva función para PDF de orden de exámenes
def generar_pdf_orden_examenes(nombre_paciente, detalles_html, instrucciones):
    from datetime import datetime
    empresa = None
    try:
        from app import Empresa
        empresa = Empresa.query.first()
    except Exception:
        pass
    fecha = datetime.now().strftime('%d/%m/%Y')
    empresa_html = ''
    if empresa:
        empresa_html = f"""
            <div class='empresa'>
                {empresa.razon_social}<br>
                RIF: {empresa.rif}<br>
                {empresa.direccion}
            </div>
        """
    else:
        empresa_html = "<div class='empresa'>ORDEN DE EXÁMENES</div>"
    html = f'''
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; }}
            .orden-container {{ max-width: 700px; margin: auto; border: 2px solid #000; padding: 30px; }}
            .titulo {{ text-align: center; font-size: 22px; font-weight: bold; margin-bottom: 20px; }}
            .empresa {{ text-align: center; font-size: 16px; margin-bottom: 10px; }}
            .datos-paciente {{ margin-bottom: 20px; }}
            .seccion {{ margin-bottom: 18px; }}
            .examenes-lista {{ margin-left: 20px; }}
            .firma {{ margin-top: 40px; text-align: right; }}
            .firma-linea {{ margin-top: 40px; border-top: 1px solid #000; width: 250px; float: right; }}
        </style>
    </head>
    <body>
        <div class="orden-container">
            {empresa_html}
            <div class="titulo">Orden de Exámenes</div>
            <div class="datos-paciente">
                <strong>Paciente:</strong> {nombre_paciente}<br>
                <strong>Fecha:</strong> {fecha}
            </div>
            <div class="seccion">
                <strong>Exámenes Solicitados:</strong>
                {detalles_html}
            </div>
            <div class="seccion">
                <strong>Instrucciones:</strong><br>
                {instrucciones.replace('\n', '<br>')}
            </div>
            <div class="firma">
                <div class="firma-linea"></div>
                <div>Médico</div>
            </div>
        </div>
    </body>
    </html>
    '''
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp:
        pisa.CreatePDF(html, dest=temp)
        return temp.name

# Nueva función para PDF detallado
def generar_pdf_receta_detallada(nombre_paciente, detalles_html, instrucciones):
    from datetime import datetime
    empresa = None
    try:
        from app import Empresa
        empresa = Empresa.query.first()
    except Exception:
        pass
    fecha = datetime.now().strftime('%d/%m/%Y')
    empresa_html = ''
    if empresa:
        empresa_html = f"""
            <div class='empresa'>
                {empresa.razon_social}<br>
                RIF: {empresa.rif}<br>
                {empresa.direccion}
            </div>
        """
    else:
        empresa_html = "<div class='empresa'>RECETA MÉDICA</div>"
    html = f'''
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; }}
            .receta-container {{ max-width: 700px; margin: auto; border: 2px solid #000; padding: 30px; }}
            .titulo {{ text-align: center; font-size: 22px; font-weight: bold; margin-bottom: 20px; }}
            .empresa {{ text-align: center; font-size: 16px; margin-bottom: 10px; }}
            .datos-paciente {{ margin-bottom: 20px; }}
            .seccion {{ margin-bottom: 18px; }}
            .medicamentos-lista {{ margin-left: 20px; }}
            .firma {{ margin-top: 40px; text-align: right; }}
            .firma-linea {{ margin-top: 40px; border-top: 1px solid #000; width: 250px; float: right; }}
        </style>
    </head>
    <body>
        <div class="receta-container">
            {empresa_html}
            <div class="titulo">Receta Médica</div>
            <div class="datos-paciente">
                <strong>Paciente:</strong> {nombre_paciente}<br>
                <strong>Fecha:</strong> {fecha}
            </div>
            <div class="seccion">
                <strong>Medicamentos:</strong>
                {detalles_html}
            </div>
            <div class="seccion">
                <strong>Instrucciones:</strong><br>
                {instrucciones.replace('\n', '<br>')}
            </div>
            <div class="firma">
                <div class="firma-linea"></div>
                <div>Médico</div>
            </div>
        </div>
    </body>
    </html>
    '''
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp:
        pisa.CreatePDF(html, dest=temp)
        return temp.name
class Factura(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero_factura = db.Column(db.String(20), unique=True, nullable=False)
    # Fiscal: número de control, moneda, IGTF y facturación electrónica
    numero_control = db.Column(db.String(30))
    moneda = db.Column(db.String(10), default='USD')
    igtf_total = db.Column(db.Numeric(18, 2), default=0)
    tasa_cambio_aplicada = db.Column(db.Numeric(18, 4))
    fe_estado = db.Column(db.String(20))
    fe_enviada_at = db.Column(db.DateTime)
    fe_referencia = db.Column(db.String(100))
    fe_payload = db.Column(db.Text)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=True)
    fecha_emision = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    subtotal = db.Column(db.Float, default=0.0)
    descuento = db.Column(db.Float, default=0.0)          # monto de descuento
    impuesto = db.Column(db.Float, default=16.0)           # porcentaje IVA
    total = db.Column(db.Float, default=0.0)
    monto_pagado = db.Column(db.Float, default=0.0)
    metodo_pago = db.Column(db.String(50), default='efectivo')  # efectivo, transferencia, tarjeta, seguro
    estado = db.Column(db.String(20), default='emitida')   # borrador, emitida, pagada, parcial, anulada
    observaciones = db.Column(db.Text)
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    paciente = db.relationship('Paciente', backref='facturas')
    medico = db.relationship('Medico', backref='facturas_generadas')
    creado_por = db.relationship('Usuario', backref='facturas_creadas')
    items = db.relationship('FacturaItem', backref='factura', lazy=True, cascade='all, delete-orphan')
    pagos = db.relationship('Pago', backref='factura', lazy=True, cascade='all, delete-orphan')
    notas_ajuste = db.relationship('NotaAjuste', backref='factura', lazy=True, cascade='all, delete-orphan')

    @property
    def total_creditos(self):
        return round(sum(n.total for n in self.notas_ajuste
                         if n.tipo == 'credito' and n.estado != 'anulada'), 2)

    @property
    def total_debitos(self):
        return round(sum(n.total for n in self.notas_ajuste
                         if n.tipo == 'debito' and n.estado != 'anulada'), 2)

    @property
    def total_ajustado(self):
        """Total de la factura considerando notas de crédito (restan) y débito (suman)."""
        return round(self.total - self.total_creditos + self.total_debitos, 2)

    @property
    def total_retenciones(self):
        return round(sum(r.monto for r in self.retenciones), 2)

    @property
    def saldo_pendiente(self):
        return max(0, self.total_ajustado - self.monto_pagado - self.total_retenciones)

    @property
    def porcentaje_pagado(self):
        base = self.total_ajustado
        if base == 0:
            return 0
        return min(100, round((self.monto_pagado / base) * 100, 1))

    @property
    def igtf_total_num(self):
        return float(self.igtf_total or 0)

    @property
    def total_con_igtf(self):
        return round(self.total_ajustado + float(self.igtf_total or 0), 2)

    @property
    def total_bs_bcv(self):
        tasa = float(self.tasa_cambio_aplicada or 0)
        if tasa <= 0:
            return None
        return round(self.total_ajustado * tasa, 2)


class FacturaItem(db.Model):
    """Detalle (ítems) de una factura."""
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    servicio_id = db.Column(db.Integer, db.ForeignKey('servicio_clinico.id'), nullable=True)
    descripcion = db.Column(db.String(200), nullable=False)
    cantidad = db.Column(db.Float, default=1.0)
    precio_unitario = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)
    es_honorario = db.Column(db.Boolean, default=False)  # honorario (servicio a tercero)
    # Profesional que recibe el honorario: 'medico' o 'enfermera' + su id
    honorario_tipo = db.Column(db.String(10), nullable=True)
    honorario_profesional_id = db.Column(db.Integer, nullable=True)
    servicio = db.relationship('ServicioClinico', backref='items_facturados')


class Pago(db.Model):
    """Registro de pagos parciales o totales contra una factura."""
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    monto = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    metodo_pago = db.Column(db.String(50), default='efectivo')  # efectivo, transferencia, tarjeta
    referencia = db.Column(db.String(100))   # número de referencia bancaria
    observaciones = db.Column(db.Text)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    registrado_por = db.relationship('Usuario', backref='pagos_registrados')


class Anticipo(db.Model):
    """Abono/anticipo de un paciente, aplicable a facturas futuras."""
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    monto = db.Column(db.Float, nullable=False)
    monto_aplicado = db.Column(db.Float, default=0.0)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    metodo_pago = db.Column(db.String(50), default='efectivo')
    referencia = db.Column(db.String(100))
    observaciones = db.Column(db.Text)
    estado = db.Column(db.String(20), default='disponible')   # disponible | agotado | anulado
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    paciente = db.relationship('Paciente', backref='anticipos')
    creado_por = db.relationship('Usuario', backref='anticipos_creados')
    aplicaciones = db.relationship('AnticipoAplicacion', backref='anticipo',
                                   lazy=True, cascade='all, delete-orphan')

    @property
    def saldo(self):
        return round((self.monto or 0) - (self.monto_aplicado or 0), 2)


class AnticipoAplicacion(db.Model):
    """Aplicación de un anticipo contra una factura."""
    id = db.Column(db.Integer, primary_key=True)
    anticipo_id = db.Column(db.Integer, db.ForeignKey('anticipo.id'), nullable=False)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    pago_id = db.Column(db.Integer, db.ForeignKey('pago.id'), nullable=True)
    monto = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    factura = db.relationship('Factura', backref='aplicaciones_anticipo')
    pago = db.relationship('Pago', backref='aplicacion_anticipo')


class RetencionFactura(db.Model):
    """Retención de IVA o ISLR practicada por una empresa sobre una factura.
    Reduce el neto que la empresa debe pagar (el monto retenido va al SENIAT)."""
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)          # 'islr' | 'iva'
    porcentaje = db.Column(db.Float, nullable=False, default=0.0)
    base = db.Column(db.Float, nullable=False, default=0.0)
    monto = db.Column(db.Float, nullable=False, default=0.0)
    numero_comprobante = db.Column(db.String(50))
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    observaciones = db.Column(db.Text)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    factura = db.relationship('Factura', backref='retenciones')
    registrado_por = db.relationship('Usuario', backref='retenciones_registradas')


class LicenciaConfig(db.Model):
    """Secreto de firma de licencias (fila única id=1). Lo gestiona la herramienta vendor."""
    __tablename__ = 'licencia_config'
    id = db.Column(db.Integer, primary_key=True)
    secret = db.Column(db.String(128), nullable=False)


class LicenciaSistema(db.Model):
    """Licencia del software: clave firmada, cliente, plan, vigencia y máquina vinculada."""
    __tablename__ = 'licencia_sistema'
    id = db.Column(db.Integer, primary_key=True)
    clave = db.Column(db.String(500), unique=True, nullable=False)
    cliente = db.Column(db.String(200), nullable=False, default='')
    plan = db.Column(db.String(50), default='estandar')     # trial | basico | profesional | empresarial
    fecha_emision = db.Column(db.Date, nullable=True)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    machine_hash = db.Column(db.String(64))                # huella del equipo vinculado
    estado = db.Column(db.String(20), default='trial')      # trial | activa | vencida | suspendida
    notas = db.Column(db.Text)
    creada_en = db.Column(db.DateTime, default=datetime.utcnow)
    activada_en = db.Column(db.DateTime)


class NotaAjuste(db.Model):
    """Nota de crédito o débito que ajusta el monto de una factura."""
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    tipo = db.Column(db.String(10), nullable=False)          # 'credito' | 'debito'
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    motivo = db.Column(db.String(200), nullable=False)
    monto = db.Column(db.Float, nullable=False, default=0.0)  # monto base
    impuesto = db.Column(db.Float, default=0.0)               # % IVA aplicado
    total = db.Column(db.Float, nullable=False, default=0.0)  # monto + IVA
    estado = db.Column(db.String(20), default='emitida')      # emitida | anulada
    observaciones = db.Column(db.Text)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    creado_por = db.relationship('Usuario', backref='notas_ajuste_creadas')


# Modelo para mensajes de chat privado
class MensajeChat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    remitente = db.Column(db.String(100), nullable=False)
    destinatario = db.Column(db.String(100), nullable=False)
    mensaje = db.Column(db.Text, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)

class CuentaPorCobrar(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    emergencia_id = db.Column(db.Integer, db.ForeignKey('emergencia.id'), nullable=True)  # FK a emergencia
    concepto = db.Column(db.String(200), nullable=False)
    monto_total = db.Column(db.Float, nullable=False)
    monto_pendiente = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(20), default='pendiente')  # pendiente, facturado, pagada, vencida
    honorario_tipo = db.Column(db.String(10), nullable=True)        # medico | enfermera
    honorario_profesional_id = db.Column(db.Integer, nullable=True)
    paciente = db.relationship('Paciente', backref='cuentas_por_cobrar')
    factura = db.relationship('Factura', backref='cuenta_por_cobrar')
    emergencia = db.relationship('Emergencia', backref='cargos_generados')

class Hospitalizacion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    fecha_ingreso = db.Column(db.DateTime, default=datetime.utcnow)
    dias_hospitalizado = db.Column(db.Integer, nullable=False)
    observaciones = db.Column(db.Text)
    estado = db.Column(db.String(20), default='activa')  # activa, completada
    fecha_egreso = db.Column(db.DateTime)
    emergencia_id = db.Column(db.Integer, db.ForeignKey('emergencia.id'), nullable=True)
    cama_id = db.Column(db.Integer, db.ForeignKey('cama.id'), nullable=True)
    sintomas_ingreso = db.Column(db.Text)  # Síntomas de ingreso
    condiciones_especiales = db.Column(db.Text)  # Condiciones especiales del paciente
    paciente = db.relationship('Paciente', backref='hospitalizaciones')
    medico = db.relationship('Medico', backref='hospitalizaciones')
    enfermera = db.relationship('Enfermera', backref='hospitalizaciones')
    emergencia = db.relationship('Emergencia', backref='hospitalizacion_origen', foreign_keys=[emergencia_id])
    cama = db.relationship('Cama', backref='hospitalizaciones_cama')

# Modelos para Módulo de Enfermería
class RegistroSignosVitalesEnfermeria(db.Model):
    __tablename__ = 'registro_signos_vitales_enfermeria'
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=True)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    presion_arterial_sistolica = db.Column(db.Float)  # mmHg
    presion_arterial_diastolica = db.Column(db.Float)  # mmHg
    frecuencia_cardiaca = db.Column(db.Integer)  # latidos/min
    frecuencia_respiratoria = db.Column(db.Integer)  # respiraciones/min
    temperatura = db.Column(db.Float)  # °C
    saturacion_oxigeno = db.Column(db.Float)  # %
    peso = db.Column(db.Float)  # kg
    altura = db.Column(db.Float)  # cm
    glucosa = db.Column(db.Float)  # mg/dL
    observaciones = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='registros_signos_enfermeria')
    hospitalizacion = db.relationship('Hospitalizacion', backref='hosp_registros_signos_enfermeria')
    enfermera = db.relationship('Enfermera', backref='registros_signos_vitales')

class EvaluacionEnfermeria(db.Model):
    __tablename__ = 'evaluacion_enfermeria'
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=True)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    fecha_evaluacion = db.Column(db.DateTime, default=datetime.utcnow)
    nivel_conciencia = db.Column(db.String(50))  # alerta, somnoliento, estupor, coma
    estado_piel = db.Column(db.Text)
    estado_mucosas = db.Column(db.Text)
    estado_respiratorio = db.Column(db.Text)
    estado_cardiovascular = db.Column(db.Text)
    estado_gastrointestinal = db.Column(db.Text)
    estado_genitourinario = db.Column(db.Text)
    estado_musculoesqueletico = db.Column(db.Text)
    nivel_dolor = db.Column(db.Integer)  # escala 0-10
    observaciones = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='evaluaciones_enfermeria')
    hospitalizacion = db.relationship('Hospitalizacion', backref='hosp_evaluaciones_enfermeria')
    enfermera = db.relationship('Enfermera', backref='evaluaciones_realizadas')

class RegistroCuracionEnfermeria(db.Model):
    __tablename__ = 'registro_curacion_enfermeria'
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=True)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    fecha_curacion = db.Column(db.DateTime, default=datetime.utcnow)
    localizacion_herida = db.Column(db.String(200))
    tipo_herida = db.Column(db.String(100))  # quirúrgica, traumática, ulceras, etc.
    estado_herida = db.Column(db.String(100))  # limpia, infectada, granulando, etc.
    tamano_herida = db.Column(db.String(100))  # ej: 5x3 cm
    tipo_curacion = db.Column(db.String(100))  # limpieza, apósito, sutura, etc.
    materiales_usados = db.Column(db.Text)
    dolor_procedimiento = db.Column(db.Integer)  # escala 0-10
    observaciones = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='curaciones_enfermeria')
    hospitalizacion = db.relationship('Hospitalizacion', backref='hosp_curaciones_enfermeria')
    enfermera = db.relationship('Enfermera', backref='curaciones_realizadas')

class AdministracionTratamientoEnfermeria(db.Model):
    __tablename__ = 'administracion_tratamiento_enfermeria'
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=True)
    tratamiento_id = db.Column(db.Integer, db.ForeignKey('tratamiento.id'), nullable=True)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=True)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    fecha_administracion = db.Column(db.DateTime, default=datetime.utcnow)
    dosis = db.Column(db.String(50))
    via_administracion = db.Column(db.String(50))  # oral, intravenosa, intramuscular, etc.
    frecuencia = db.Column(db.String(50))
    observaciones = db.Column(db.Text)
    reacciones_adversas = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='administraciones_tratamiento')
    hospitalizacion = db.relationship('Hospitalizacion', backref='hosp_administraciones_tratamiento')
    tratamiento = db.relationship('Tratamiento', backref='administraciones_enfermeria')
    medicamento = db.relationship('Medicamento', backref='med_administraciones_enfermeria')
    enfermera = db.relationship('Enfermera', backref='administraciones_tratamiento_realizadas')

# Modelo para Cirugias
class Cirugia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    emergencia_id = db.Column(db.Integer, db.ForeignKey('emergencia.id'), nullable=True)  # FK a emergencia
    fecha_cirugia = db.Column(db.DateTime, default=datetime.utcnow)
    tipo_cirugia = db.Column(db.String(100), nullable=False)
    duracion_horas = db.Column(db.Float, nullable=False)
    cantidad_medicos = db.Column(db.Integer, nullable=False, default=1)
    insumos_usados = db.Column(db.Text)  # JSON string: lista de insumos y cantidades
    medicamentos_aplicados = db.Column(db.Text)  # JSON string: lista de medicamentos y dosis
    medicos_adicionales = db.Column(db.Text)  # JSON string: lista de médicos adicionales
    enfermeras_adicionales = db.Column(db.Text)  # JSON string: lista de enfermeras adicionales
    complicacion = db.Column(db.Text)
    observaciones = db.Column(db.Text)
    # Post-operatorio / Alta quirúrgica
    estado_post_operatorio = db.Column(db.String(50))  # extubado/intubado, consciente/despierto, estable, critico
    insumos_quirofano = db.Column(db.Text)  # Insumos y tratamientos suministrados en quirófano
    tratamientos_inmediatos = db.Column(db.Text)  # Tratamientos inmediatos a aplicar
    observaciones_egreso = db.Column(db.Text)  # Observaciones clínicas al egreso de quirófano
    bitacora = db.Column(db.Text)  # Bitácora del procedimiento (una línea por evento)
    cierre_json = db.Column(db.Text)  # Datos del cierre de cirugía (JSON)
    # Wizard "Iniciar Cirugía": estado y borradores por paso
    estado = db.Column(db.String(20), default='programada')  # programada/en_proceso/finalizada/fallecido
    wizard_json = db.Column(db.Text)   # Borrador de los 4 pasos (JSON)
    equipo_json = db.Column(db.Text)   # Equipo quirúrgico con roles (JSON)
    incidencias = db.Column(db.Text)   # Condiciones/incidencias intraoperatorias
    paciente = db.relationship('Paciente', backref='cirugias')
    medico = db.relationship('Medico', backref='cirugias')
    enfermera = db.relationship('Enfermera', backref='cirugias')
    emergencia = db.relationship('Emergencia', backref='cirugias_realizadas', foreign_keys=[emergencia_id])

# === Rutas para Evaluaciones ===
@app.route('/evaluaciones')
@login_required
def evaluaciones():
    return render_template('evaluaciones/index.html')

@app.route('/evaluaciones/laboratorio')
@login_required
def evaluaciones_laboratorio():
    # Mostrar solo exámenes de laboratorio según los tipos definidos en TipoExamen
    tipos_lab = TipoExamen.query.filter(TipoExamen.categoria.ilike('%lab%'), TipoExamen.activo==True).all()
    nombres_lab = [t.nombre for t in tipos_lab]
    if nombres_lab:
        examenes = Examen.query.filter(Examen.tipo_examen.in_(nombres_lab)).all()
    else:
        examenes = []
    return render_template('evaluaciones/laboratorio/index.html', examenes=examenes)

@app.route('/evaluaciones/laboratorio/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_laboratorio():
    if request.method == 'POST':
        # Aquí deberías guardar el nuevo examen de laboratorio si corresponde
        # ... (lógica de guardado si aplica) ...
        flash('Examen de laboratorio registrado exitosamente')
        return redirect(url_for('evaluaciones_laboratorio'))
    pacientes = Paciente.query.all()
    tipos_examen = TipoExamen.query.filter(TipoExamen.categoria.ilike('%lab%'), TipoExamen.activo==True).all()
    # Importar Usuario solo si no está ya en el contexto
    bioanalistas = Usuario.query.filter_by(rol='bioanalista').all()
    return render_template('evaluaciones/laboratorio/nuevo.html', pacientes=pacientes, tipos_examen=tipos_examen, bioanalistas=bioanalistas)

@app.route('/evaluaciones/imagenologia')
@login_required
def evaluaciones_imagenologia():
    examenes = Examen.query.filter(Examen.tipo_examen.ilike('%imagen%')).all() if hasattr(Examen, 'tipo_examen') else []
    return render_template('evaluaciones/imagenologia/index.html', examenes=examenes)

@app.route('/evaluaciones/imagenologia/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_imagenologia():
    if request.method == 'POST':
        examen = Examen(
            paciente_id=int(request.form['paciente_id']),
            tipo_examen=request.form['tipo_examen'],
            fecha_solicitud=datetime.strptime(request.form['fecha_solicitud'], '%Y-%m-%d'),
            valores_resultados=request.form['valores_resultados']
        )
        db.session.add(examen)
        db.session.commit()
        flash('Examen de imagenología registrado exitosamente')
        return redirect(url_for('evaluaciones_imagenologia'))
    pacientes = Paciente.query.all()
    return render_template('evaluaciones/imagenologia/nuevo.html', pacientes=pacientes)
# Rutas para Cirugías
@app.route('/cirugias')
@login_required
def cirugias():
    cirugias_list = Cirugia.query.all()
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    medicamentos_list = Medicamento.query.all()
    insumos_list = Insumo.query.all()
    camas_list = Cama.query.filter_by(ocupada=False).all()
    # Solo incluir emergencias que están actualmente en quirófano
    emergencias_por_cirugia = {e.cirugia_id: e for e in Emergencia.query.filter(
        Emergencia.cirugia_id.isnot(None),
        Emergencia.estado == 'en_quirofano'
    ).all()}
    cargos_pendientes = {}
    for cargo in CuentaPorCobrar.query.filter_by(factura_id=None).all():
        cargos_pendientes[cargo.paciente_id] = cargos_pendientes.get(cargo.paciente_id, 0) + 1
    # Fusionar cierre_json dentro del borrador paso4 para prefill del wizard
    import json as _json
    for cx in cirugias_list:
        try:
            w = _json.loads(cx.wizard_json) if cx.wizard_json else {}
        except Exception:
            w = {}
        if cx.cierre_json:
            try:
                cd = _json.loads(cx.cierre_json)
                p4 = w.setdefault('paso4', {})
                for k, v in cd.items():
                    if k not in ('equipo', 'incidencias'):
                        p4.setdefault(k, v)
                cx.wizard_json = _json.dumps(w, ensure_ascii=False)
            except Exception:
                pass
    return render_template('cirugias/index.html', cirugias=cirugias_list, pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list, medicamentos=medicamentos_list, insumos=insumos_list, camas=camas_list, emergencias_por_cirugia=emergencias_por_cirugia, cargos_pendientes=cargos_pendientes, calcular_edad=_calcular_edad)

# Helpers para items de consumo (medicamentos/insumos) del form
def _items_consumo_desde_form(json_field, ids_field):
    """Lee items de consumo (medicamentos/insumos) desde el form.
    Acepta '<json_field>' (JSON rico con cantidad/dosis/via/obs) o
    '<ids_field>' (ids simples tipo 'medicamentos[]')."""
    import json as _json
    items = []
    raw = request.form.get(json_field)
    if raw:
        try:
            for it in _json.loads(raw):
                try:
                    iid = int(it.get('id'))
                except (TypeError, ValueError):
                    continue
                items.append({
                    'id': iid,
                    'cantidad': it.get('cantidad') or 1,
                    'dosis': it.get('dosis') or '',
                    'via': it.get('via') or '',
                    'observacion': it.get('observacion') or '',
                    'implante': bool(it.get('implante')),
                })
            return items
        except Exception:
            pass
    for mid in request.form.getlist(ids_field):
        try:
            items.append({'id': int(mid), 'cantidad': 1, 'dosis': '', 'via': '',
                          'observacion': '', 'implante': False})
        except (ValueError, TypeError):
            continue
    return items


def _enriquecer_items(items, modelo):
    out = []
    for it in items:
        obj = modelo.query.get(it['id'])
        if not obj:
            continue
        it = dict(it)
        it['nombre'] = obj.nombre
        out.append(it)
    return out


# Ruta para procesar cirugía (cierre quirúrgico)
@app.route('/cirugias/<int:id>/procesar', methods=['POST'])
@login_required
def procesar_cirugia(id):
    import json
    cirugia = Cirugia.query.get_or_404(id)
    # Medicamentos (JSON rico o ids simples)
    medicamentos_data = _enriquecer_items(
        _items_consumo_desde_form('medicamentos_json', 'medicamentos[]'), Medicamento)
    cirugia.medicamentos_aplicados = json.dumps(medicamentos_data, ensure_ascii=False)
    
    # Registrar medicamentos en la historia del paciente
    if medicamentos_data:
        historial = HistorialMedico(
            paciente_id=cirugia.paciente_id,
            medico_id=cirugia.medico_id,
            fecha_consulta=datetime.utcnow(),
            sintomas=f"Aplicación de medicamentos durante cirugía #{cirugia.id}",
            diagnostico=f"Cirugía: {cirugia.tipo_cirugia}",
            tratamiento=f"Medicamentos aplicados: {', '.join([m['nombre'] for m in medicamentos_data])}",
            observaciones=f"Registrado durante procedimiento quirúrgico de {cirugia.duracion_horas} horas"
        )
        db.session.add(historial)
    
    # Insumos (JSON rico o ids simples)
    insumos_data = _enriquecer_items(
        _items_consumo_desde_form('insumos_json', 'insumos[]'), Insumo)
    cirugia.insumos_usados = json.dumps(insumos_data, ensure_ascii=False)
    # Médicos participantes
    medicos_ids = request.form.getlist('medicos_participantes[]')
    cirugia.cantidad_medicos = 1 + len(medicos_ids)  # 1 principal + adicionales
    # Enfermeras adicionales
    enfermeras_ids = request.form.getlist('enfermeras_adicionales[]')
    if enfermeras_ids:
        cirugia.enfermeras_adicionales = json.dumps(
            [{'id': int(x)} for x in enfermeras_ids if x.isdigit()], ensure_ascii=False)
    # Resultado de la operación
    cirugia.complicacion = request.form.get('resultado_operacion', '')
    # Datos del cierre quirúrgico (mock) -> cierre_json
    cierre = {}
    for campo in ('hora_inicio', 'hora_fin', 'tipo_anestesia', 'clasificacion_asa',
                  'diagnostico_postoperatorico', 'codigo_cie10',
                  'complicaciones_tipo', 'complicaciones_detalle',
                  'nota_operatoria', 'anatomia_patologica', 'muestra_patologica',
                  'frasco_patologico', 'destino', 'habitacion_cama',
                  'indicaciones_postoperatorias', 'equipo_json'):
        val = request.form.get(campo)
        if val not in (None, ''):
            cierre[campo] = val
    # Duración real por horas inicio/fin
    try:
        hi, hf = request.form.get('hora_inicio'), request.form.get('hora_fin')
        if hi and hf:
            sh, sm = map(int, hi.split(':')[:2])
            eh, em = map(int, hf.split(':')[:2])
            diff = (eh * 60 + em) - (sh * 60 + sm)
            if diff < 0:
                diff += 24 * 60
            cirugia.duracion_horas = round(diff / 60, 2)
            cierre['duracion_horas'] = cirugia.duracion_horas
    except Exception:
        pass
    if cierre:
        cierre_existente = {}
        if cirugia.cierre_json:
            try:
                cierre_existente = json.loads(cirugia.cierre_json)
            except Exception:
                cierre_existente = {}
        cierre_existente.update(cierre)
        cirugia.cierre_json = json.dumps(cierre_existente, ensure_ascii=False)
        cirugia.estado_post_operatorio = cierre.get('destino') or cirugia.estado_post_operatorio
        cirugia.tratamientos_inmediatos = cierre.get('indicaciones_postoperatorias') or cirugia.tratamientos_inmediatos
        cirugia.observaciones_egreso = cierre.get('nota_operatoria') or cirugia.observaciones_egreso
    # Si se solicita hospitalización
    if request.form.get('hospitalizar') == '1':
        try:
            dias_hosp = int(request.form.get('dias_hospitalizar', '1'))
            cama_id = request.form.get('cama_id', '').strip()
            
            hospitalizacion = Hospitalizacion(
                paciente_id=cirugia.paciente_id,
                medico_id=cirugia.medico_id,
                enfermera_id=cirugia.enfermera_id,
                fecha_ingreso=datetime.utcnow(),
                dias_hospitalizado=dias_hosp,
                observaciones=f'Por cirugía #{cirugia.id}',
                sintomas_ingreso='',
                condiciones_especiales=''
            )
            db.session.add(hospitalizacion)
            db.session.flush()
            
            # Asignar cama si se seleccionó
            if cama_id:
                cama = Cama.query.get(int(cama_id))
                if cama and not cama.ocupada:
                    cama.ocupada = True
                    cama.paciente_id = cirugia.paciente_id
                    cama.fecha_ocupacion = datetime.utcnow()
                    hospitalizacion.cama_id = cama.id
            
            flash('Hospitalización registrada correctamente')
        except Exception as e:
            flash(f'Error al registrar hospitalización: {e}', 'danger')
    db.session.commit()
    flash('Cirugía procesada y actualizada correctamente')
    return redirect(url_for('cirugias'))

@app.route('/cirugias/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_cirugia():
    if request.method == 'POST':
        cirugia = Cirugia(
            paciente_id=int(request.form['paciente_id']),
            medico_id=int(request.form['medico_id']),
            enfermera_id=(_enfermera_fijada().id if _enfermera_fijada() else int(request.form['enfermera_id'])),
            fecha_cirugia=datetime.strptime(request.form['fecha_cirugia'], '%Y-%m-%dT%H:%M') if request.form.get('fecha_cirugia') else datetime.utcnow(),
            tipo_cirugia=request.form['tipo_cirugia'],
            duracion_horas=float(request.form['duracion_horas']),
            observaciones=request.form['observaciones']
        )
        db.session.add(cirugia)
        db.session.commit()
        flash('Cirugía registrada exitosamente')
        return redirect(url_for('cirugias'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    return render_template('cirugias/nuevo.html', pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list)

@app.route('/cirugias/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_cirugia(id):
    cirugia = Cirugia.query.get_or_404(id)
    if request.method == 'POST':
        cirugia.paciente_id = int(request.form['paciente_id'])
        cirugia.medico_id = int(request.form['medico_id'])
        _enf = _enfermera_fijada()
        cirugia.enfermera_id = _enf.id if _enf else int(request.form['enfermera_id'])
        cirugia.fecha_cirugia = datetime.strptime(request.form['fecha_cirugia'], '%Y-%m-%dT%H:%M') if request.form.get('fecha_cirugia') else cirugia.fecha_cirugia
        cirugia.tipo_cirugia = request.form['tipo_cirugia']
        cirugia.duracion_horas = float(request.form['duracion_horas'])
        cirugia.observaciones = request.form['observaciones']
        db.session.commit()
        flash('Cirugía actualizada exitosamente')
        return redirect(url_for('cirugias'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    return render_template('cirugias/editar.html', cirugia=cirugia, pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list)

@app.route('/cirugias/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_cirugia(id):
    cirugia = Cirugia.query.get_or_404(id)
    try:
        # Desvincular emergencias que apuntan a esta cirugía
        for emg in Emergencia.query.filter_by(cirugia_id=cirugia.id).all():
            emg.cirugia_id = None
            if emg.estado == 'en_quirofano':
                emg.estado = 'pendiente'
        db.session.delete(cirugia)
        db.session.commit()
        flash('Cirugía eliminada exitosamente')
    except Exception as e:
        db.session.rollback()
        flash(f'No se pudo eliminar la cirugía: {e}', 'danger')
    return redirect(url_for('cirugias'))

@app.route('/cirugias/<int:id>/suministrar_medicamentos', methods=['POST'])
@login_required
def suministrar_medicamentos_cirugia(id):
    """Suministra medicamentos adicionales durante una cirugía (con cantidad,
    dosis, vía y observaciones) y los registra en la historia del paciente."""
    cirugia = Cirugia.query.get_or_404(id)
    
    try:
        import json
        nuevos = _enriquecer_items(
            _items_consumo_desde_form('medicamentos_json', 'medicamentos[]'),
            Medicamento)
        
        existentes = []
        if cirugia.medicamentos_aplicados:
            try:
                existentes = json.loads(cirugia.medicamentos_aplicados)
            except Exception:
                existentes = []
        
        for nuevo in nuevos:
            for ex in existentes:
                if ex.get('id') == nuevo['id']:
                    ex.update({k: v for k, v in nuevo.items() if v not in (None, '', 1) or k == 'cantidad'})
                    break
            else:
                existentes.append(nuevo)
        
        if existentes:
            cirugia.medicamentos_aplicados = json.dumps(existentes, ensure_ascii=False)
        
        if nuevos:
            historial = HistorialMedico(
                paciente_id=cirugia.paciente_id,
                medico_id=cirugia.medico_id,
                fecha_consulta=datetime.utcnow(),
                sintomas=f"Suministro de medicamentos adicionales durante cirugía #{cirugia.id}",
                diagnostico=f"Cirugía: {cirugia.tipo_cirugia}",
                tratamiento=f"Medicamentos adicionales: {', '.join([m['nombre'] for m in nuevos])}",
                observaciones=f"Registrado durante cirugía de {cirugia.duracion_horas} horas"
            )
            db.session.add(historial)
        
        db.session.commit()
        flash(f'{len(nuevos)} medicamento(s) registrados en la cirugía.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al suministrar medicamentos: {e}', 'danger')
    
    return redirect(url_for('cirugias'))


@app.route('/cirugias/<int:id>/suministrar_insumos', methods=['POST'])
@login_required
def suministrar_insumos_cirugia(id):
    """Registra insumos usados durante la cirugía (cantidad y observaciones)."""
    cirugia = Cirugia.query.get_or_404(id)
    try:
        import json
        nuevos = _enriquecer_items(
            _items_consumo_desde_form('insumos_json', 'insumos[]'), Insumo)
        existentes = []
        if cirugia.insumos_usados:
            try:
                existentes = json.loads(cirugia.insumos_usados)
            except Exception:
                existentes = []
        for nuevo in nuevos:
            for ex in existentes:
                if ex.get('id') == nuevo['id']:
                    ex.update({k: v for k, v in nuevo.items() if v not in (None, '', 1) or k == 'cantidad'})
                    break
            else:
                existentes.append(nuevo)
        if existentes:
            cirugia.insumos_usados = json.dumps(existentes, ensure_ascii=False)
        db.session.commit()
        flash(f'{len(nuevos)} insumo(s) registrados en la cirugía.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al registrar insumos: {e}', 'danger')
    return redirect(url_for('cirugias'))


@app.route('/cirugias/<int:id>/bitacora', methods=['POST'])
@login_required
def bitacora_cirugia(id):
    """Agrega una entrada a la bitácora del procedimiento quirúrgico."""
    cirugia = Cirugia.query.get_or_404(id)
    texto = (request.form.get('texto') or '').strip()
    if texto:
        ahora = datetime.now().strftime('%d/%m/%Y %H:%M')
        usuario = getattr(current_user, 'nombre_completo', None) or getattr(current_user, 'username', 'Sistema')
        linea = f'{ahora}|{usuario}|{texto}'
        cirugia.bitacora = ((cirugia.bitacora or '') + '\n' + linea).strip()
        db.session.commit()
        if request.form.get('ajax') == '1':
            return {'ok': True, 'linea': linea}
        flash('Entrada agregada a la bitácora.', 'success')
    else:
        flash('La entrada de bitácora está vacía.', 'warning')
    return redirect(url_for('cirugias'))


# ---------- Wizard "Iniciar Cirugía" ----------
_WIZARD_CAMPOS = {
    1: ('hora_inicio', 'quirófano', 'anestesia_tipo', 'anestesia_notas',
        'clasificacion_asa', 'equipo_json'),
    2: ('incidencias', 'medicamentos_json', 'insumos_json'),
    3: (),
    4: ('hora_fin', 'desenlace', 'hora_defuncion', 'causa_presunta',
        'anatomia_patologica', 'muestra_patologica', 'frascos_patologicos',
        'destino_patologia', 'diagnostico_postoperatorio', 'codigo_cie10',
        'complicaciones_tipo', 'complicaciones_detalle', 'nota_operatoria',
        'resultado_operacion', 'destino', 'habitacion_cama',
        'indicaciones_postoperatorias', 'hospitalizar', 'cama_id',
        'dias_hospitalizar', 'confirmacion_medico', 'medico_firmante_id'),
}


def _wizard_cargar(cirugia):
    import json as _json
    w = {}
    if cirugia.wizard_json:
        try:
            w = _json.loads(cirugia.wizard_json)
        except Exception:
            w = {}
    return w


def _wizard_guardar(cirugia, w):
    import json as _json
    cirugia.wizard_json = _json.dumps(w, ensure_ascii=False)


@app.route('/cirugias/<int:id>/wizard_paso', methods=['POST'])
@login_required
def wizard_paso_cirugia(id):
    """Guarda el borrador de un paso del wizard (1-4). Responde JSON."""
    cirugia = Cirugia.query.get_or_404(id)
    paso = request.form.get('paso', type=int)
    if paso not in (1, 2, 3, 4):
        return {'ok': False, 'error': 'Paso inválido'}, 400
    w = _wizard_cargar(cirugia)
    datos = {}
    for campo in _WIZARD_CAMPOS[paso]:
        val = request.form.get(campo)
        if val not in (None, ''):
            datos[campo] = val
    # equipo_json llega como string JSON -> guardarlo parseado
    if 'equipo_json' in datos:
        try:
            import json as _json
            datos['equipo'] = _json.loads(datos.pop('equipo_json'))
        except Exception:
            datos.pop('equipo_json', None)
    if paso == 1:
        # La cirugía pasa a "en proceso" al iniciar
        cirugia.estado = 'en_proceso'
        if 'equipo' in datos:
            cirugia.equipo_json = request.form.get('equipo_json')
            # Espejo a campos legados para compatibilidad
            medicos_ids, enfermeras_ids = [], []
            for m in datos['equipo']:
                persona = str(m.get('persona', ''))
                if persona.startswith('medico:') and persona.split(':')[1].isdigit():
                    medicos_ids.append(persona.split(':')[1])
                elif persona.startswith('enfermera:') and persona.split(':')[1].isdigit():
                    enfermeras_ids.append(persona.split(':')[1])
            if medicos_ids:
                cirugia.medicos_adicionales = __import__('json').dumps(
                    [{'id': int(x)} for x in medicos_ids], ensure_ascii=False)
            if enfermeras_ids:
                cirugia.enfermeras_adicionales = __import__('json').dumps(
                    [{'id': int(x)} for x in enfermeras_ids], ensure_ascii=False)
    if paso == 2:
        # Consumo e incidencias van a sus columnas canónicas también
        if 'incidencias' in datos:
            cirugia.incidencias = datos['incidencias']
        meds = _enriquecer_items(
            _items_consumo_desde_form('medicamentos_json', 'medicamentos[]'), Medicamento)
        ins = _enriquecer_items(
            _items_consumo_desde_form('insumos_json', 'insumos[]'), Insumo)
        import json as _json
        if meds:
            cirugia.medicamentos_aplicados = _json.dumps(meds, ensure_ascii=False)
            datos['medicamentos'] = meds
        if ins:
            cirugia.insumos_usados = _json.dumps(ins, ensure_ascii=False)
            datos['insumos'] = ins
    w[f'paso{paso}'] = datos
    _wizard_guardar(cirugia, w)
    db.session.commit()
    return {'ok': True, 'paso': paso}


def _descontar_inventario_cirugia(cirugia, usuario_id=None):
    """Descuenta del inventario/kardex lo consumido en la cirugía."""
    import json as _json
    meds, insumos = [], []
    try:
        meds = _json.loads(cirugia.medicamentos_aplicados or '[]')
    except Exception:
        pass
    try:
        insumos = _json.loads(cirugia.insumos_usados or '[]')
    except Exception:
        pass
    for m in meds:
        med = Medicamento.query.get(m.get('id'))
        if not med:
            continue
        cant = int(m.get('cantidad') or 1)
        _registrar_movimiento(med, 'salida', -cant,
                              motivo=f'Cirugía #{cirugia.id} - {cirugia.tipo_cirugia}',
                              referencia=f'CX-{cirugia.id}', usuario_id=usuario_id)
    for it in insumos:
        ins = Insumo.query.get(it.get('id'))
        if not ins:
            continue
        ins.stock = max(0, ins.stock - int(it.get('cantidad') or 1))


@app.route('/cirugias/<int:id>/finalizar', methods=['POST'])
@login_required
def finalizar_cirugia(id):
    """Cierre definitivo del wizard: estado final, duración, destino e inventario."""
    cirugia = Cirugia.query.get_or_404(id)
    if cirugia.estado in ('finalizada', 'fallecido'):
        flash('Esta cirugía ya fue finalizada.', 'warning')
        return redirect(url_for('cirugias'))
    if not request.form.get('confirmacion_medico'):
        flash('Debe confirmar que los datos del procedimiento son correctos.', 'danger')
        return redirect(url_for('cirugias'))

    import json as _json
    w = _wizard_cargar(cirugia)
    p1 = w.get('paso1', {})
    p2 = w.get('paso2', {})
    p4 = dict(w.get('paso4', {}))
    # Los campos del paso 4 pueden venir del form (envío directo)
    for campo in _WIZARD_CAMPOS[4]:
        val = request.form.get(campo)
        if val not in (None, ''):
            p4[campo] = val

    desenlace = p4.get('desenlace', 'estable')
    hora_inicio = p1.get('hora_inicio') or request.form.get('hora_inicio')
    hora_fin = p4.get('hora_fin') or request.form.get('hora_fin')

    # Duración real
    try:
        if hora_inicio and hora_fin:
            def _a_min(t):
                t = str(t)
                if 'T' in t:
                    t = t.split('T')[1]
                partes = t.split(':')
                return int(partes[0]) * 60 + int(partes[1])
            diff = _a_min(hora_fin) - _a_min(hora_inicio)
            if diff < 0:
                diff += 24 * 60
            cirugia.duracion_horas = round(diff / 60, 2)
    except Exception:
        pass

    # Consumo desde borrador o form
    meds = _enriquecer_items(
        _items_consumo_desde_form('medicamentos_json', 'medicamentos[]'), Medicamento)
    ins = _enriquecer_items(
        _items_consumo_desde_form('insumos_json', 'insumos[]'), Insumo)
    if not meds and p2.get('medicamentos'):
        meds = p2['medicamentos']
    if not ins and p2.get('insumos'):
        ins = p2['insumos']
    if meds:
        cirugia.medicamentos_aplicados = _json.dumps(meds, ensure_ascii=False)
    if ins:
        cirugia.insumos_usados = _json.dumps(ins, ensure_ascii=False)
    if p2.get('incidencias'):
        cirugia.incidencias = p2['incidencias']

    # Equipo ya quedó en equipo_json / campos legados por wizard_paso
    # Cierre consolidado
    cierre = {}
    for clave, val in p1.items():
        if clave != 'equipo':
            cierre[clave] = val
    if 'equipo' in p1:
        cierre['equipo'] = p1['equipo']
    cierre['incidencias'] = cirugia.incidencias or ''
    for clave in ('hora_fin', 'desenlace', 'hora_defuncion', 'causa_presunta',
                  'anatomia_patologica', 'muestra_patologica', 'frascos_patologicos',
                  'destino_patologia', 'diagnostico_postoperatorio', 'codigo_cie10',
                  'complicaciones_tipo', 'complicaciones_detalle', 'nota_operatoria',
                  'resultado_operacion', 'destino', 'habitacion_cama',
                  'indicaciones_postoperatorias', 'medico_firmante_id'):
        if p4.get(clave) not in (None, ''):
            cierre[clave] = p4[clave]
    if cirugia.duracion_horas:
        cierre['duracion_horas'] = cirugia.duracion_horas
    cierre_existente = {}
    if cirugia.cierre_json:
        try:
            cierre_existente = _json.loads(cirugia.cierre_json)
        except Exception:
            pass
    cierre_existente.update(cierre)
    cirugia.cierre_json = _json.dumps(cierre_existente, ensure_ascii=False)

    # Estado y desenlace
    if desenlace == 'fallecido':
        cirugia.estado = 'fallecido'
        cirugia.estado_post_operatorio = 'fallecido'
    else:
        cirugia.estado = 'finalizada'
        destino = p4.get('destino')
        cirugia.estado_post_operatorio = destino or 'estable'
        cirugia.tratamientos_inmediatos = p4.get('indicaciones_postoperatorias') or cirugia.tratamientos_inmediatos
        cirugia.observaciones_egreso = p4.get('nota_operatoria') or cirugia.observaciones_egreso
        cirugia.complicacion = p4.get('resultado_operacion') or cirugia.complicacion

    # Descuento de inventario en la misma transacción
    _descontar_inventario_cirugia(cirugia, usuario_id=current_user.id)

    # Cargos por el consumo registrado en el wizard (solo si la cirugía
    # viene de una emergencia, para que entren a la factura del caso)
    if cirugia.emergencia_id:
        for m in meds:
            med = Medicamento.query.get(m.get('id'))
            if med and med.precio_unitario:
                _crear_cargo(
                    cirugia.paciente_id,
                    f'Medicamento: {med.nombre} - Cirugía #{cirugia.id}',
                    'medicamento', cantidad=int(m.get('cantidad') or 1),
                    monto_manual=med.precio_unitario, emergencia_id=cirugia.emergencia_id)
        for it in ins:
            insu = Insumo.query.get(it.get('id'))
            if insu and insu.precio_unitario:
                _crear_cargo(
                    cirugia.paciente_id,
                    f'Insumo: {insu.nombre} - Cirugía #{cirugia.id}',
                    'insumo', cantidad=int(it.get('cantidad') or 1),
                    monto_manual=insu.precio_unitario, emergencia_id=cirugia.emergencia_id)

    # Sincronizar estado de la emergencia vinculada con el destino
    emg = Emergencia.query.get(cirugia.emergencia_id) if cirugia.emergencia_id else None
    destino = p4.get('destino')
    if emg and cirugia.estado == 'finalizada':
        if destino in ('Hospitalización', 'UCI'):
            emg.estado = 'hospitalizado'
            if not emg.fecha_hospitalizacion:
                emg.fecha_hospitalizacion = datetime.utcnow()
        elif destino in ('Cuarto', 'URPA'):
            emg.estado = 'en_cuarto'
            emg.fecha_cuarto = datetime.utcnow()
            # Cargo de recuperación post-quirófano (una sola vez por caso)
            ya_cuarto = CuentaPorCobrar.query.filter(
                CuentaPorCobrar.emergencia_id == emg.id,
                CuentaPorCobrar.concepto.ilike('%cuarto%'),
                CuentaPorCobrar.factura_id.is_(None)).first()
            if not ya_cuarto:
                _crear_cargo(
                    cirugia.paciente_id,
                    f'Recuperación en cuarto/URPA - Cirugía #{cirugia.id}',
                    'cuarto', emergencia_id=cirugia.emergencia_id)
        elif destino in ('Alta ambulatoria', 'Traslado'):
            emg.estado = 'dado_de_alta'
            emg.fecha_alta = datetime.utcnow()

    # Bitácora de cierre
    ahora = datetime.now().strftime('%d/%m/%Y %H:%M')
    usuario = getattr(current_user, 'nombre_completo', None) or getattr(current_user, 'username', 'Sistema')
    cierre_txt = 'Cirugía finalizada' if cirugia.estado == 'finalizada' else 'Cirugía finalizada - PACIENTE FALLECIDO'
    cirugia.bitacora = ((cirugia.bitacora or '') + f'\n{ahora}|{usuario}|{cierre_txt}').strip()

    # Hospitalización según destino (solo si no falleció).
    # Reutiliza la hospitalización activa ya vinculada a la emergencia para
    # no duplicar registros ni dejar hospitalizaciones huérfanas.
    if cirugia.estado == 'finalizada' and destino in ('Hospitalización', 'Cuarto', 'UCI'):
        try:
            hosp = None
            hosp_creada = False
            if emg and emg.hospitalizacion_id:
                hosp = Hospitalizacion.query.get(emg.hospitalizacion_id)
                if hosp and hosp.estado != 'activa':
                    hosp.estado = 'activa'
                    hosp.fecha_egreso = None
            if not hosp:
                hosp = Hospitalizacion.query.filter_by(
                    paciente_id=cirugia.paciente_id, estado='activa').first()
            if not hosp:
                hosp = Hospitalizacion(
                    paciente_id=cirugia.paciente_id,
                    medico_id=cirugia.medico_id,
                    enfermera_id=cirugia.enfermera_id,
                    fecha_ingreso=datetime.utcnow(),
                    dias_hospitalizado=int(p4.get('dias_hospitalizar') or 1),
                    observaciones=f'Por cirugía #{cirugia.id} - Destino: {destino}',
                    sintomas_ingreso='',
                    condiciones_especiales='',
                    estado='activa',
                    emergencia_id=cirugia.emergencia_id
                )
                db.session.add(hosp)
                db.session.flush()
                hosp_creada = True
            # Asignar cama si se indicó y la hospitalización no tiene una
            cama_id = (p4.get('cama_id') or '').strip()
            if cama_id and not hosp.cama_id:
                cama = Cama.query.get(int(cama_id))
                if cama and not cama.ocupada:
                    cama.ocupada = True
                    cama.paciente_id = cirugia.paciente_id
                    cama.fecha_ocupacion = datetime.utcnow()
                    hosp.cama_id = cama.id
            if emg and not emg.hospitalizacion_id:
                emg.hospitalizacion_id = hosp.id
            # Cargo solo si se creó una hospitalización nueva (evita duplicar
            # el cargo de hospitalización ya generado en el flujo de emergencia)
            if hosp_creada:
                _crear_cargo(
                    cirugia.paciente_id,
                    f'Hospitalización post-cirugía #{cirugia.id} - Destino: {destino}',
                    'hospitalizacion', cantidad=int(p4.get('dias_hospitalizar') or 1),
                    emergencia_id=cirugia.emergencia_id)
        except Exception as e:
            flash(f'Error al registrar hospitalización: {e}', 'danger')

    w['finalizado'] = True
    _wizard_guardar(cirugia, w)
    db.session.commit()
    flash(f'Cirugía {cirugia.estado} correctamente. Inventario descontado.', 'success')
    return redirect(url_for('cirugias'))


class Usuario(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(360), nullable=False)
    rol = db.Column(db.String(20), default='usuario')
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # New fields for enhanced security
    nombre_completo = db.Column(db.String(200))
    activo = db.Column(db.Boolean, default=True)
    ultimo_acceso = db.Column(db.DateTime)
    # Relationship with permissions
    permisos = db.relationship('PermisoUsuario', backref='usuario', lazy='dynamic')
    # Relationship with shortcuts
    accesos_directos = db.relationship('AccesoDirecto', backref='usuario', lazy='dynamic')
    # Vinculación con la ficha de médico (cuando rol='medico')
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=True)
    medico_asignado = db.relationship('Medico', foreign_keys=[medico_id])
    # Vinculación con la ficha de enfermera (cuando rol='enfermera')
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=True)
    enfermera_asignada = db.relationship('Enfermera', foreign_keys=[enfermera_id])

# Modelo para Permisos
class Permiso(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    descripcion = db.Column(db.String(200))
    modulo = db.Column(db.String(50), nullable=False)
    accion = db.Column(db.String(50), nullable=False)  # crear, leer, actualizar, eliminar

# Modelo para asignar permisos a usuarios
class PermisoUsuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    permiso_id = db.Column(db.Integer, db.ForeignKey('permiso.id'), nullable=False)
    # Campos para permisos granulares
    puede_crear = db.Column(db.Boolean, default=False)
    puede_leer = db.Column(db.Boolean, default=True)
    puede_actualizar = db.Column(db.Boolean, default=False)
    puede_eliminar = db.Column(db.Boolean, default=False)
    # Relaciones
    permiso = db.relationship('Permiso', backref='permisos_usuario')

# Modelo para Accesos Directos personalizables
class AccesoDirecto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(200), nullable=False)
    icono = db.Column(db.String(50), default='fas fa-link')
    orden = db.Column(db.Integer, default=0)

# Modelo para Logs de Auditoría
class LogAuditoria(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    accion = db.Column(db.String(100), nullable=False)
    modulo = db.Column(db.String(50), nullable=False)
    descripcion = db.Column(db.Text)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(255))
    # Relación con usuario
    usuario = db.relationship('Usuario', backref='logs_auditoria')

class Paciente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dni = db.Column(db.String(20), unique=True, index=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    fecha_nacimiento = db.Column(db.Date, nullable=False)
    genero = db.Column(db.String(10), nullable=False)
    telefono = db.Column(db.String(20))
    email = db.Column(db.String(120))
    direccion = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Columnas del módulo Carnetización/QR (ALTER en BD existente via sql/modulos_clinicos.sql)
    uuid_token = db.Column(db.String(64), unique=True)
    grupo_sanguineo = db.Column(db.String(10))
    alergias = db.Column(db.Text)
    alergias_ninguna = db.Column(db.Boolean, default=False)
    # Antecedentes críticos capturados en el registro inicial
    antecedentes_medicos = db.Column(db.Text)   # enfermedades crónicas, cirugías previas, etc.
    alertas_medicas = db.Column(db.Text)       # observaciones críticas que el personal debe saber
    # Afiliación (exclusiva: seguro O empresa)
    seguro_id = db.Column(db.Integer, db.ForeignKey('seguro.id'), nullable=True)
    empresa_afiliadora_id = db.Column(db.Integer, db.ForeignKey('empresa_afiliadora.id'), nullable=True)
    historial_medico = db.relationship('HistorialMedico', backref='paciente', lazy=True)
    seguro = db.relationship('Seguro', backref='pacientes')
    empresa_afiliadora = db.relationship('EmpresaAfiliadora', backref='pacientes')

class Seguro(db.Model):
    """Registro de seguros para afiliación de pacientes."""
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    rif = db.Column(db.String(20), unique=True)
    telefono = db.Column(db.String(20))
    direccion = db.Column(db.Text)
    contacto = db.Column(db.String(100))
    cobertura = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

class EmpresaAfiliadora(db.Model):
    """Registro de empresas afiliadoras para afiliación de pacientes."""
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    rif = db.Column(db.String(20), unique=True)
    telefono = db.Column(db.String(20))
    direccion = db.Column(db.Text)
    contacto = db.Column(db.String(100))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

class Medico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dni = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    especialidad = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20))
    email = db.Column(db.String(120))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Tarifa de consulta que la administración asigna a este médico
    tarifa_consulta_id = db.Column(db.Integer, db.ForeignKey('tarifa_servicio.id'), nullable=True)
    tarifa_consulta = db.relationship('TarifaServicio')
    honorarios = db.relationship('HonorarioMedico', backref='medico', lazy=True)

class Insumo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    stock = db.Column(db.Integer, default=0)
    stock_minimo = db.Column(db.Integer, default=0)
    precio_unitario = db.Column(db.Float, nullable=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

class Medicamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    principio_activo = db.Column(db.String(100))
    presentacion = db.Column(db.String(100))
    categoria = db.Column(db.String(80))           # analgesicos, antibioticos, vitaminas...
    ubicacion = db.Column(db.String(80))           # estante, armario, refrigerador
    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedor.id'), nullable=True)
    stock = db.Column(db.Integer, default=0)
    stock_minimo = db.Column(db.Integer, default=0)
    precio_unitario = db.Column(db.Float, nullable=False)
    fecha_vencimiento = db.Column(db.Date)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    activo = db.Column(db.Boolean, default=True)
    # Relaciones
    proveedor = db.relationship('Proveedor', backref='medicamentos_suministrados')
    movimientos = db.relationship('MovimientoInventario', backref='medicamento', lazy=True, cascade='all, delete-orphan')
    despachos = db.relationship('DespachoMedicamento', backref='medicamento', lazy=True)

    @property
    def esta_bajo_stock(self):
        return self.stock <= self.stock_minimo

    @property
    def dias_para_vencer(self):
        if not self.fecha_vencimiento:
            return None
        from datetime import date
        return (self.fecha_vencimiento - date.today()).days

    @property
    def estado_stock(self):
        if self.stock <= 0:
            return 'sin_stock'
        if self.stock <= self.stock_minimo:
            return 'critico'
        if self.stock <= self.stock_minimo * 2:
            return 'bajo'
        return 'normal'


class MovimientoInventario(db.Model):
    """Registro auditado de entradas y salidas del inventario farmaceutico."""
    id = db.Column(db.Integer, primary_key=True)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)        # entrada, salida, ajuste, vencimiento
    cantidad = db.Column(db.Integer, nullable=False)       # positivo=entrada, negativo=salida
    stock_anterior = db.Column(db.Integer)
    stock_nuevo = db.Column(db.Integer)
    motivo = db.Column(db.String(200))
    referencia = db.Column(db.String(100))                 # N factura, N despacho, etc.
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    usuario = db.relationship('Usuario', backref='movimientos_inventario')


class DespachoMedicamento(db.Model):
    """Despacho/dispensacion de medicamentos a pacientes."""
    id = db.Column(db.Integer, primary_key=True)
    numero_despacho = db.Column(db.String(20), unique=True, nullable=False)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=True)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, default=0.0)
    indicaciones = db.Column(db.Text)
    estado = db.Column(db.String(20), default='despachado')  # despachado, devuelto, cancelado
    despachado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    paciente = db.relationship('Paciente', backref='despachos_medicamentos')
    medico = db.relationship('Medico', backref='despachos_prescritos')
    despachado_por = db.relationship('Usuario', backref='despachos_realizados')


class HonorarioMedico(db.Model):
    """Honorario por servicio de un médico: tipo porcentaje o monto directo."""
    id = db.Column(db.Integer, primary_key=True)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    servicio = db.Column(db.String(150), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default='monto_directo')  # porcentaje | monto_directo
    valor = db.Column(db.Float, nullable=False)
    descripcion = db.Column(db.Text)
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    honorario_emergencia = db.Column(db.Float, default=0.0)  # Honorario por emergencia

# Modelo para Pagos de Honorarios
class PagoHonorario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=True)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=True)
    monto_pago = db.Column(db.Float, nullable=False)
    metodo_pago = db.Column(db.String(50))
    observaciones = db.Column(db.Text)
    fecha_pago = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    factura = db.relationship('Factura', backref='pagos_honorarios')
    medico = db.relationship('Medico', backref='pagos_honorarios')
    enfermera = db.relationship('Enfermera', backref='pagos_honorarios')

    @property
    def profesional(self):
        return self.medico or self.enfermera

    @property
    def profesional_tipo(self):
        return 'medico' if self.medico_id else 'enfermera'

class HonorarioAsignado(db.Model):
    """Concepto de honorario médico (servicio a un tercero) dentro de una factura.
    Se genera automáticamente cuando un ítem de factura se marca como honorario
    y la factura tiene médico asignado. Es la base para los pagos de honorarios."""
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    factura_item_id = db.Column(db.Integer, db.ForeignKey('factura_item.id'), nullable=True)
    profesional_tipo = db.Column(db.String(10), default='medico')  # medico | enfermera
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=True)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=True)
    descripcion = db.Column(db.String(200), nullable=False)
    cantidad = db.Column(db.Float, default=1.0)
    precio_unitario = db.Column(db.Float, default=0.0)
    subtotal = db.Column(db.Float, default=0.0)
    estado = db.Column(db.String(20), default='pendiente')  # pendiente | pagado | anulado
    pago_honorario_id = db.Column(db.Integer, db.ForeignKey('pago_honorario.id'), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_pago = db.Column(db.DateTime)
    # Relaciones
    factura = db.relationship('Factura')
    factura_item = db.relationship('FacturaItem')
    medico = db.relationship('Medico')
    enfermera = db.relationship('Enfermera')
    pago_honorario = db.relationship('PagoHonorario')

    @property
    def profesional(self):
        return self.medico or self.enfermera


def _sincronizar_honorarios_factura(factura):
    """Alinea la tabla honorarios_asignados con los ítems marcados como honorario
    de la factura. Solo toca registros en estado 'pendiente'; los pagados/anulados
    se conservan como histórico."""
    if factura.estado == 'anulada':
        for a in HonorarioAsignado.query.filter_by(factura_id=factura.id, estado='pendiente'):
            a.estado = 'anulado'
        return
    items = {i.id: i for i in factura.items}
    existentes = {a.factura_item_id: a
                  for a in HonorarioAsignado.query.filter_by(factura_id=factura.id).all()}
    for item in factura.items:
        a = existentes.get(item.id)
        tipo = getattr(item, 'honorario_tipo', None)
        prof_id = getattr(item, 'honorario_profesional_id', None)
        # Compatibilidad: honorario sin profesional explícito => médico de la factura
        if item.es_honorario and not (tipo and prof_id) and factura.medico_id:
            tipo, prof_id = 'medico', factura.medico_id
        if item.es_honorario and tipo in ('medico', 'enfermera') and prof_id:
            mid = prof_id if tipo == 'medico' else None
            eid = prof_id if tipo == 'enfermera' else None
            if not a:
                db.session.add(HonorarioAsignado(
                    factura_id=factura.id, factura_item_id=item.id,
                    profesional_tipo=tipo, medico_id=mid, enfermera_id=eid,
                    descripcion=item.descripcion,
                    cantidad=item.cantidad, precio_unitario=item.precio_unitario,
                    subtotal=item.subtotal))
            elif a.estado == 'pendiente':
                a.profesional_tipo = tipo
                a.medico_id = mid
                a.enfermera_id = eid
                a.descripcion = item.descripcion
                a.cantidad = item.cantidad
                a.precio_unitario = item.precio_unitario
                a.subtotal = item.subtotal
        elif a and a.estado == 'pendiente':
            a.estado = 'anulado'
    for item_id, a in existentes.items():
        if item_id not in items and a.estado == 'pendiente':
            a.estado = 'anulado'


def _pendientes_honorario(factura_id, profesional_tipo, profesional_id):
    """Honorarios pendientes de una factura para un profesional (médico o enfermera)."""
    q = HonorarioAsignado.query.filter_by(
        factura_id=factura_id, profesional_tipo=profesional_tipo,
        estado='pendiente')
    if profesional_tipo == 'enfermera':
        q = q.filter_by(enfermera_id=profesional_id)
    else:
        q = q.filter_by(medico_id=profesional_id)
    return q.order_by(HonorarioAsignado.id).all()


def _parsear_profesional_honorario(raw):
    """Convierte 'M:1' / 'E:2' (o 'medico:1') en ('medico', 1) / ('enfermera', 2)."""
    if not raw:
        return None
    t, _, pid = str(raw).partition(':')
    t = t.strip().upper()
    tipo = ('enfermera' if t in ('E', 'ENFERMERA', 'ENF')
            else 'medico' if t in ('M', 'MEDICO', 'DR') else None)
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    return (tipo, pid) if tipo else None


def _lista_profesionales():
    """Médicos y enfermeras disponibles para honorarios."""
    profs = [{'tipo': 'medico', 'id': m.id,
              'nombre': f'{m.nombre} {m.apellido}',
              'detalle': m.especialidad or ''}
             for m in Medico.query.order_by(Medico.apellido).all()]
    profs += [{'tipo': 'enfermera', 'id': e.id,
               'nombre': f'{e.nombre} {e.apellido}',
               'detalle': e.especialidad or ''}
              for e in Enfermera.query.order_by(Enfermera.apellido).all()]
    return profs


def _profesional_de(tipo, pid):
    return Medico.query.get(pid) if tipo == 'medico' else Enfermera.query.get(pid)


def _enfermera_fijada():
    """Si el usuario actual es enfermera vinculada a su ficha, la devuelve."""
    if getattr(current_user, 'rol', None) == 'enfermera':
        enf = getattr(current_user, 'enfermera_asignada', None)
        if enf:
            return enf
    return None


def _honorario_para_texto(medico_id, texto, base_amount):
    """Calcula el honorario del médico para un servicio según su tarifario
    (HonorarioMedico). tipo 'porcentaje' => % de base_amount; 'monto_directo' => valor.
    Devuelve (monto, esquema) o (None, None)."""
    if not medico_id or not texto:
        return None, None
    t = texto.lower()
    for h in HonorarioMedico.query.filter_by(medico_id=medico_id, activo=True).all():
        if h.servicio and h.servicio.strip().lower() in t:
            if h.tipo == 'porcentaje':
                return round(float(base_amount or 0) * float(h.valor or 0) / 100.0, 2), h
            return float(h.valor or 0), h
    return None, None


class PaqueteServicio(db.Model):
    """Paquete comercial de servicios (ej. Check-up ejecutivo) con precio cerrado."""
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    descripcion = db.Column(db.Text)
    precio = db.Column(db.Float, default=0.0)          # precio total del paquete (USD)
    activo = db.Column(db.Boolean, default=True)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('PaqueteItem', backref='paquete', lazy=True,
                            cascade='all, delete-orphan', order_by='PaqueteItem.id')

    @property
    def total_items(self):
        return round(sum(i.cantidad * i.precio_unitario for i in self.items), 2)


class PaqueteItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paquete_id = db.Column(db.Integer, db.ForeignKey('paquete_servicio.id'), nullable=False)
    descripcion = db.Column(db.String(200), nullable=False)
    cantidad = db.Column(db.Float, default=1.0)
    precio_unitario = db.Column(db.Float, default=0.0)
    servicio_id = db.Column(db.Integer, db.ForeignKey('servicio_clinico.id'), nullable=True)


class PlanSuscripcion(db.Model):
    """Plan de membresía/suscripción mensual para pacientes."""
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    descripcion = db.Column(db.Text)
    precio_mensual = db.Column(db.Float, default=0.0)   # USD
    beneficios = db.Column(db.Text)                     # qué incluye el plan
    activo = db.Column(db.Boolean, default=True)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    suscripciones = db.relationship('SuscripcionPaciente', backref='plan', lazy=True)


class SuscripcionPaciente(db.Model):
    """Suscripción de un paciente a un plan, con cobro mensual."""
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('plan_suscripcion.id'), nullable=False)
    fecha_inicio = db.Column(db.Date, nullable=False)
    proximo_cobro = db.Column(db.Date, nullable=False)
    estado = db.Column(db.String(20), default='activa')  # activa | vencida | cancelada
    observaciones = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    paciente = db.relationship('Paciente', backref='suscripciones')

    @property
    def dias_para_cobro(self):
        return (self.proximo_cobro - date.today()).days if self.proximo_cobro else None


class ConvenioEmpresa(db.Model):
    """Convenio comercial con una empresa afiliadora: descuento y tarifario especial."""
    id = db.Column(db.Integer, primary_key=True)
    empresa_afiliadora_id = db.Column(db.Integer, db.ForeignKey('empresa_afiliadora.id'), nullable=False)
    nombre = db.Column(db.String(150), nullable=False)
    descuento_porcentaje = db.Column(db.Float, default=0.0)  # % sobre precio_empresa/base
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_fin = db.Column(db.Date, nullable=True)            # None = indefinido
    activo = db.Column(db.Boolean, default=True)
    observaciones = db.Column(db.Text)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    empresa = db.relationship('EmpresaAfiliadora', backref='convenios')
    tarifas = db.relationship('ConvenioTarifa', backref='convenio', lazy=True,
                              cascade='all, delete-orphan')

    def vigente_hoy(self):
        hoy = date.today()
        if not self.activo:
            return False
        if self.fecha_inicio and self.fecha_inicio > hoy:
            return False
        if self.fecha_fin and self.fecha_fin < hoy:
            return False
        return True


class ConvenioTarifa(db.Model):
    """Precio especial de una tarifa dentro de un convenio."""
    id = db.Column(db.Integer, primary_key=True)
    convenio_id = db.Column(db.Integer, db.ForeignKey('convenio_empresa.id'), nullable=False)
    tarifa_id = db.Column(db.Integer, db.ForeignKey('tarifa_servicio.id'), nullable=False)
    precio_convenio = db.Column(db.Float, nullable=False)   # USD
    tarifa = db.relationship('TarifaServicio')


class ServicioClinico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    precio = db.Column(db.Float, nullable=False)
    categoria = db.Column(db.String(50))
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

class HistorialMedico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_consulta = db.Column(db.DateTime, default=datetime.utcnow)
    sintomas = db.Column(db.Text)
    diagnostico = db.Column(db.Text)
    tratamiento = db.Column(db.Text)
    observaciones = db.Column(db.Text)

class Consulta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_consulta = db.Column(db.DateTime, default=datetime.utcnow)
    motivo = db.Column(db.Text, nullable=False)
    examenes_realizados = db.Column(db.Text)
    tratamiento_aplicado = db.Column(db.Text)
    observaciones = db.Column(db.Text)
    ordenes_medicas = db.Column(db.Text)
    evaluacion_medica = db.Column(db.Text)            # JSON: evaluación médica por ítems
    tipo_consulta = db.Column(db.String(30))           # consulta_general | consulta_especializada
    tarifa_id = db.Column(db.Integer, db.ForeignKey('tarifa_servicio.id'), nullable=True)
    precio_consulta = db.Column(db.Float)              # USD, congelado al guardar
    tarifa = db.relationship('TarifaServicio')
    paciente = db.relationship('Paciente', backref='consultas')
    medico = db.relationship('Medico', backref='consultas_realizadas')

class Emergencia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_emergencia = db.Column(db.DateTime, default=datetime.utcnow)
    motivo = db.Column(db.Text, nullable=False)
    medicamentos_aplicados = db.Column(db.Text)
    instrumentos_aplicados = db.Column(db.Text)
    tiempo_observacion = db.Column(db.String(50))
    tratamiento_aplicado = db.Column(db.Boolean, default=False)
    observaciones = db.Column(db.Text)
    datos_adicionales = db.Column(db.Text)
    estado = db.Column(db.String(20), default='pendiente')
    # estados: pendiente, hospitalizado, en_quirofano, en_cuarto, dado_de_alta
    fecha_hospitalizacion = db.Column(db.DateTime)
    fecha_quirofano = db.Column(db.DateTime)
    fecha_cuarto = db.Column(db.DateTime)
    fecha_alta = db.Column(db.DateTime)
    # Relaciones con tratamiento, cirugía y hospitalización
    tratamiento_id = db.Column(db.Integer, db.ForeignKey('tratamiento.id'), nullable=True)
    cirugia_id = db.Column(db.Integer, db.ForeignKey('cirugia.id'), nullable=True)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=True)
    # Relaciones inversas
    paciente = db.relationship('Paciente', backref='emergencias')
    medico = db.relationship('Medico', backref='emergencias_atendidas')

class Tratamiento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'), nullable=False)
    emergencia_id = db.Column(db.Integer, db.ForeignKey('emergencia.id'), nullable=True)  # FK a emergencia
    fecha_inicio = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_fin = db.Column(db.DateTime)
    medicamentos_suministrados = db.Column(db.Text)
    instrumentos_utilizados = db.Column(db.Text)
    estado = db.Column(db.String(20), default='activo')  # activo, completado, suspendido
    observaciones = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='tratamientos')
    medico = db.relationship('Medico', backref='tratamientos_prescritos')
    enfermera = db.relationship('Enfermera', backref='tratamientos_asignados')
    emergencia = db.relationship('Emergencia', backref='tratamientos_aplicados', foreign_keys=[emergencia_id])

class Enfermera(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rif = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    especialidad = db.Column(db.String(100))
    telefono = db.Column(db.String(20))
    email = db.Column(db.String(120))
    horario = db.Column(db.String(200))  # Horario de trabajo
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

class Examen(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_solicitante_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_solicitud = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_realizacion = db.Column(db.DateTime)
    motivo = db.Column(db.Text, nullable=False)
    tipo_examen = db.Column(db.String(100), nullable=False)
    valores_resultados = db.Column(db.Text)
    estado = db.Column(db.String(20), default='solicitado')  # solicitado, en_proceso, completado
    observaciones = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='examenes')
    medico_solicitante = db.relationship('Medico', backref='examenes_solicitados')

# Modelo para Empresa (configuración)
class Empresa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    razon_social = db.Column(db.String(200), nullable=False)
    rif = db.Column(db.String(20), nullable=False)
    direccion = db.Column(db.Text, nullable=False)
    logo = db.Column(db.String(200))  # Ruta del logo
    correo_emisor = db.Column(db.String(120))
    correo_password = db.Column(db.String(120))
    smtp_server = db.Column(db.String(120))
    smtp_port = db.Column(db.String(10))

# Modelo para tipos de examen (ampliado con rangos de referencia)
class TipoExamen(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    categoria = db.Column(db.String(100))
    servicio = db.Column(db.String(20), default='laboratorio')  # 'laboratorio' o 'imagenologia'
    precio = db.Column(db.Float, default=0.0)
    tiempo_estimado = db.Column(db.String(50))
    preparacion_requerida = db.Column(db.Text)
    rangos_referencia = db.Column(db.Text)  # JSON: {parametro: {min, max, unidad, valor_normal}}
    parametros = db.Column(db.Text)  # JSON: lista de parámetros a medir
    activo = db.Column(db.Boolean, default=True)

# ==================== MODELOS DE ORDENES MEDICAS ====================

# Modelo base para Órdenes Médicas
class OrdenMedica(db.Model):
    __tablename__ = 'ordenes_medicas'
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_solicitante_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_solicitud = db.Column(db.DateTime, default=datetime.utcnow)
    prioridad = db.Column(db.String(20), default='normal')  # 'urgente', 'alta', 'normal', 'baja'
    origen_paciente = db.Column(db.String(20), default='interno')  # 'interno' o 'externo'
    motivo = db.Column(db.Text, nullable=False)
    observaciones = db.Column(db.Text)
    estado = db.Column(db.String(20), default='solicitado')  # 'solicitado', 'en_proceso', 'completado', 'validado'
    servicio_origen = db.Column(db.String(50))  # 'consulta', 'hospitalizacion', 'externo'
    servicio_origen_id = db.Column(db.Integer)  # ID del servicio de origen (consulta_id, hospitalizacion_id, etc.)
    orden_medica_externa = db.Column(db.String(200))  # Referencia a orden física externa
    fecha_validacion = db.Column(db.DateTime)
    validado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    
    paciente = db.relationship('Paciente', backref='ordenes_medicas')
    medico_solicitante = db.relationship('Medico', backref='ordenes_medicas_solicitadas')
    validado_por = db.relationship('Usuario', backref='ordenes_validadas')
    
    __mapper_args__ = {
        'polymorphic_identity': 'orden_medica',
        'polymorphic_on': 'tipo_servicio'
    }
    tipo_servicio = db.Column(db.String(20))

# Modelo para Órdenes de Laboratorio
class OrdenLaboratorio(OrdenMedica):
    __tablename__ = 'ordenes_laboratorio'
    id = db.Column(db.Integer, db.ForeignKey('ordenes_medicas.id'), primary_key=True)
    tipo_examen_id = db.Column(db.Integer, db.ForeignKey('tipo_examen.id'), nullable=False)
    bioanalista_id = db.Column(db.Integer, db.ForeignKey('bioanalista.id'))
    fecha_toma_muestra = db.Column(db.DateTime)
    tipo_muestra = db.Column(db.String(50))  # 'sangre', 'orina', 'tejido', etc.
    
    tipo_examen = db.relationship('TipoExamen', backref='ordenes_laboratorio')
    bioanalista = db.relationship('Bioanalista', backref='ordenes_laboratorio')
    resultados = db.relationship('ResultadoLaboratorio', backref='orden_laboratorio', lazy=True)
    
    __mapper_args__ = {
        'polymorphic_identity': 'laboratorio',
    }

# Modelo para Órdenes de Imagenología
class OrdenImagenologia(OrdenMedica):
    __tablename__ = 'ordenes_imagenologia'
    id = db.Column(db.Integer, db.ForeignKey('ordenes_medicas.id'), primary_key=True)
    tipo_examen_id = db.Column(db.Integer, db.ForeignKey('tipo_examen.id'), nullable=False)
    tecnico_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'))  # Técnico de imagenología
    fecha_estudio = db.Column(db.DateTime)
    area_cuerpo = db.Column(db.String(100))  # 'torax', 'abdomen', 'craneo', etc.
    contraste = db.Column(db.Boolean, default=False)
    
    tipo_examen = db.relationship('TipoExamen', backref='ordenes_imagenologia')
    tecnico = db.relationship('Enfermera', backref='ordenes_imagenologia')
    resultados = db.relationship('ResultadoImagenologia', backref='orden_imagenologia', lazy=True)
    adjuntos = db.relationship('AdjuntoExamen', backref='orden_imagenologia', lazy=True)
    
    __mapper_args__ = {
        'polymorphic_identity': 'imagenologia',
    }

# Modelo para Resultados de Laboratorio
class ResultadoLaboratorio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    orden_laboratorio_id = db.Column(db.Integer, db.ForeignKey('ordenes_laboratorio.id'), nullable=False)
    parametro = db.Column(db.String(100), nullable=False)
    valor = db.Column(db.String(100), nullable=False)
    unidad = db.Column(db.String(20))
    rango_referencia = db.Column(db.String(100))
    valor_normal = db.Column(db.String(100))
    observaciones = db.Column(db.Text)
    anormal = db.Column(db.Boolean, default=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

# Modelo para Resultados de Imagenología
class ResultadoImagenologia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    orden_imagenologia_id = db.Column(db.Integer, db.ForeignKey('ordenes_imagenologia.id'), nullable=False)
    informe_radiologico = db.Column(db.Text, nullable=False)
    hallazgos = db.Column(db.Text)
    conclusion = db.Column(db.Text)
    tecnica_utilizada = db.Column(db.String(100))
    radiologo_id = db.Column(db.Integer, db.ForeignKey('medico.id'))
    fecha_informe = db.Column(db.DateTime, default=datetime.utcnow)
    
    radiologo = db.relationship('Medico', backref='informes_radiologicos')

# Modelo para Adjuntos de Examen (Imágenes, PDFs, DICOM)
class AdjuntoExamen(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    orden_imagenologia_id = db.Column(db.Integer, db.ForeignKey('ordenes_imagenologia.id'), nullable=False)
    nombre_archivo = db.Column(db.String(200), nullable=False)
    ruta_archivo = db.Column(db.String(500), nullable=False)
    tipo_archivo = db.Column(db.String(50))  # 'imagen', 'pdf', 'dicom'
    tamano_bytes = db.Column(db.Integer)
    descripcion = db.Column(db.Text)
    fecha_subida = db.Column(db.DateTime, default=datetime.utcnow)
    subido_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    
    subido_por = db.relationship('Usuario', backref='adjuntos_subidos')

# ==================== NUEVOS MODELOS ====================

# Modelo para Proveedores
class Proveedor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rif = db.Column(db.String(20), unique=True, nullable=False)
    razon_social = db.Column(db.String(200), nullable=False)
    contacto = db.Column(db.String(100))
    telefono = db.Column(db.String(20))
    email = db.Column(db.String(120))
    direccion = db.Column(db.Text)
    tipo = db.Column(db.String(50))  # medicamentos, insumos, equipos, etc.
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

# Modelo para Citas
class Cita(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_hora = db.Column(db.DateTime, nullable=False)
    motivo = db.Column(db.Text)
    estado = db.Column(db.String(20), default='programada')  # programada, confirmada, completada, cancelada, no_show
    en_espera = db.Column(db.Boolean, default=False)         # lista de espera
    tipo = db.Column(db.String(50), default='consulta')  # consulta, control, emergencia
    duracion_minutos = db.Column(db.Integer, default=30)
    observaciones = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    paciente = db.relationship('Paciente', backref='citas')
    medico = db.relationship('Medico', backref='citas_agendadas')

# Modelo para Turnos Médicos
class TurnoMedico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    dia_semana = db.Column(db.Integer, nullable=False)  # 0=Lunes, 6=Domingo
    hora_inicio = db.Column(db.Time, nullable=False)
    hora_fin = db.Column(db.Time, nullable=False)
    activo = db.Column(db.Boolean, default=True)
    medico = db.relationship('Medico', backref='turnos')

# Modelo para Recordatorios
class Recordatorio(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cita_id = db.Column(db.Integer, db.ForeignKey('cita.id'), nullable=False)
    fecha_envio = db.Column(db.DateTime, nullable=False)
    tipo = db.Column(db.String(20), default='email')  # email, sms, whatsapp
    enviado = db.Column(db.Boolean, default=False)
    fecha_envio_real = db.Column(db.DateTime)
    cita = db.relationship('Cita', backref='recordatorios')

# Modelo para Prescripciones
class Prescripcion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    diagnostico = db.Column(db.Text)
    medicamentos_json = db.Column(db.Text)  # JSON con lista de medicamentos
    vigencia_dias = db.Column(db.Integer, default=30)
    observaciones = db.Column(db.Text)
    tratamiento_id = db.Column(db.Integer, db.ForeignKey('tratamiento.id'), nullable=True)
    # Relaciones
    medico = db.relationship('Medico', backref='prescripciones')
    paciente = db.relationship('Paciente', backref='prescripciones')

# Modelo para Plantillas de Prescripción
class PlantillaPrescripcion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    medicamentos_json = db.Column(db.Text)  # JSON con lista de medicamentos predefinidos
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    medico = db.relationship('Medico', backref='plantillas_prescripcion')

# Modelo para Camas
class Habitacion(db.Model):
    """Habitación del módulo de gestión de camas (tabla habitaciones)."""
    __tablename__ = 'habitaciones'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), nullable=False)
    piso = db.Column(db.String(20))
    tipo = db.Column(db.String(20), nullable=False, default='General')    # General, Privada, UCI, Emergencia
    estado = db.Column(db.String(20), nullable=False, default='Disponible')  # Disponible, Ocupada, Mantenimiento, Limpieza
    observaciones = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('numero', 'piso', name='uq_habitacion_numero_piso'),)

class Cama(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    piso = db.Column(db.String(20))
    habitacion = db.Column(db.String(30))  # Se agrega por módulo Pizarra (ALTER en BD existente)
    tipo = db.Column(db.String(50))  # UCI, general, pediatría, etc.
    ocupada = db.Column(db.Boolean, default=False)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=True)
    fecha_ocupacion = db.Column(db.DateTime)
    observaciones = db.Column(db.Text)
    # Columnas del módulo Habitaciones y Camas (tabla habitaciones / ALTER en BD existente)
    habitacion_id = db.Column(db.Integer, db.ForeignKey('habitaciones.id'), nullable=True)
    codigo_cama = db.Column(db.String(20))
    estado_cama = db.Column(db.String(20))  # Disponible, Ocupada, Mantenimiento, Limpieza
    paciente = db.relationship('Paciente', backref='cama_actual')
    habitacion_ref = db.relationship('Habitacion', backref='camas', foreign_keys=[habitacion_id])

# Modelo para Rondas Médicas
class RondaMedica(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=False)
    fecha_hora = db.Column(db.DateTime, default=datetime.utcnow)
    observaciones = db.Column(db.Text)
    evolucion = db.Column(db.Text)
    ordenes_medicas = db.Column(db.Text)
    hospitalizacion = db.relationship('Hospitalizacion', backref='rondas')
    medico = db.relationship('Medico', backref='rondas_realizadas')

# Modelo para Signos Vitales
class SignosVitales(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=True)
    fecha_hora = db.Column(db.DateTime, default=datetime.utcnow)
    temperatura = db.Column(db.Float)
    presion_arterial = db.Column(db.String(20))
    frecuencia_cardiaca = db.Column(db.Integer)
    frecuencia_respiratoria = db.Column(db.Integer)
    saturacion_oxigeno = db.Column(db.Float)
    peso = db.Column(db.Float)
    talla = db.Column(db.Float)
    observaciones = db.Column(db.Text)
    registrado_por = db.Column(db.String(100))
    paciente = db.relationship('Paciente', backref='signos_vitales')
    hospitalizacion = db.relationship('Hospitalizacion', backref='hosp_signos_vitales')

# Modelo para Pre-Altas
class PreAlta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=False)
    fecha_probable = db.Column(db.Date, nullable=False)
    condiciones_medicas = db.Column(db.Text)
    indicaciones_alta = db.Column(db.Text)
    medicamentos_alta = db.Column(db.Text)
    controles_posteriores = db.Column(db.Text)
    estado = db.Column(db.String(20), default='pendiente')  # pendiente, aprobada, cancelada
    hospitalizacion = db.relationship('Hospitalizacion', backref='prealtas')

# Modelo para Mensajes
class Mensaje(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    remitente_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    destinatario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    asunto = db.Column(db.String(200))
    contenido = db.Column(db.Text, nullable=False)
    leido = db.Column(db.Boolean, default=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    remitente = db.relationship('Usuario', foreign_keys=[remitente_id], backref='mensajes_enviados')
    destinatario = db.relationship('Usuario', foreign_keys=[destinatario_id], backref='mensajes_recibidos')

# Modelo para Notas Compartidas
class NotaCompartida(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    autor_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=True)
    titulo = db.Column(db.String(200), nullable=False)
    contenido = db.Column(db.Text, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    tipo = db.Column(db.String(50))  # clinica, administrativa, alerta
    autor = db.relationship('Usuario', backref='notas_creadas')
    paciente = db.relationship('Paciente', backref='notas')

# Modelo para Alertas del Personal
class Alerta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(50), nullable=False)  # urgente, importante, info
    titulo = db.Column(db.String(200), nullable=False)
    contenido = db.Column(db.Text, nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)
    usuario_creador_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    activa = db.Column(db.Boolean, default=True)
    usuario_creador = db.relationship('Usuario', backref='alertas_creadas')

# Modelo para Comunicados
class Comunicado(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    contenido = db.Column(db.Text, nullable=False)
    fecha_publicacion = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_expiracion = db.Column(db.DateTime)
    autor_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True)
    autor = db.relationship('Usuario', backref='comunicados')

# Modelo para Recepción de Pacientes
class RecepcionPaciente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    fecha_llegada = db.Column(db.DateTime, default=datetime.utcnow)
    motivo = db.Column(db.Text, nullable=False)
    prioridad = db.Column(db.String(20), default='normal')  # urgente, alta, normal, baja
    estado = db.Column(db.String(20), default='esperando')  # esperando, en_atencion, derivado, atendido, cancelado
    destino = db.Column(db.String(30))  # consulta | emergencia | quirofano | laboratorio
    destino_id = db.Column(db.Integer)  # id del registro clínico creado (consulta_id, emergencia_id, orden_id)
    medico_asignado_id = db.Column(db.Integer, db.ForeignKey('medico.id'))
    fecha_atencion = db.Column(db.DateTime)
    observaciones = db.Column(db.Text)
    paciente = db.relationship('Paciente', backref='recepciones')
    medico_asignado = db.relationship('Medico', backref='recepciones_asignadas')

# Modelo para Plantillas de Documentos
class PlantillaDocumento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(50), nullable=False)  # receta, orden_examen, informe, certificado
    contenido_html = db.Column(db.Text, nullable=False)
    variables = db.Column(db.Text)  # JSON con variables disponibles
    activa = db.Column(db.Boolean, default=True)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)

# Modelo para Configuración de Alertas
class ConfiguracionAlerta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tipo_alerta = db.Column(db.String(50), nullable=False)  # stock_bajo, vencimiento, cita_proxima
    parametros_json = db.Column(db.Text)  # JSON con configuración
    activa = db.Column(db.Boolean, default=True)
    fecha_modificacion = db.Column(db.DateTime, default=datetime.utcnow)

# ==================== MÓDULO CONTABILIDAD Y FINANZAS - MODELOS ====================

class TarifaServicio(db.Model):
    """Estratificación de costos por tipo de servicio clínico."""
    __tablename__ = 'tarifa_servicio'
    id = db.Column(db.Integer, primary_key=True)
    categoria = db.Column(db.String(50), nullable=False)  # hospitalizacion, cirugia, laboratorio, radiologia, emergencia, consulta_general, consulta_especializada
    nombre = db.Column(db.String(150), nullable=False)
    descripcion = db.Column(db.Text)
    precio_base = db.Column(db.Float, nullable=False, default=0.0)   # USD
    precio_seguro = db.Column(db.Float, nullable=True)               # USD
    precio_empresa = db.Column(db.Float, nullable=True)              # USD
    precio_base_bs = db.Column(db.Float, nullable=True)              # referencia Bs
    precio_seguro_bs = db.Column(db.Float, nullable=True)
    precio_empresa_bs = db.Column(db.Float, nullable=True)
    unidad = db.Column(db.String(30), default='procedimiento')  # dia, procedimiento, examen, consulta, hora
    activo = db.Column(db.Boolean, default=True)
    fecha_vigencia = db.Column(db.Date, nullable=True)
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    creado_por = db.relationship('Usuario', backref='tarifas_creadas')


class Presupuesto(db.Model):
    """Presupuesto/cotización para un paciente antes de procedimientos."""
    __tablename__ = 'presupuesto'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    medico_id = db.Column(db.Integer, db.ForeignKey('medico.id'), nullable=True)
    titulo = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text)
    tipo_financiamiento = db.Column(db.String(20), default='particular')  # particular, seguro, empresa
    seguro_id = db.Column(db.Integer, db.ForeignKey('seguro.id'), nullable=True)
    empresa_afiliadora_id = db.Column(db.Integer, db.ForeignKey('empresa_afiliadora.id'), nullable=True)
    estado = db.Column(db.String(20), default='borrador')  # borrador, enviado, aceptado, rechazado, vencido
    fecha_emision = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    subtotal = db.Column(db.Float, default=0.0)
    descuento = db.Column(db.Float, default=0.0)
    impuesto = db.Column(db.Float, default=16.0)  # porcentaje IVA
    total = db.Column(db.Float, default=0.0)
    observaciones = db.Column(db.Text)
    condiciones = db.Column(db.Text)
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    paciente = db.relationship('Paciente', backref='presupuestos')
    medico = db.relationship('Medico', backref='presupuestos_generados')
    creado_por = db.relationship('Usuario', backref='presupuestos_creados')
    seguro = db.relationship('Seguro', backref='presupuestos_seguro')
    empresa_afiliadora = db.relationship('EmpresaAfiliadora', backref='presupuestos_empresa')
    items = db.relationship('PresupuestoItem', backref='presupuesto', lazy=True, cascade='all, delete-orphan')


class PresupuestoItem(db.Model):
    """Línea de detalle de un presupuesto."""
    __tablename__ = 'presupuesto_item'
    id = db.Column(db.Integer, primary_key=True)
    presupuesto_id = db.Column(db.Integer, db.ForeignKey('presupuesto.id'), nullable=False)
    tarifa_id = db.Column(db.Integer, db.ForeignKey('tarifa_servicio.id'), nullable=True)
    descripcion = db.Column(db.String(250), nullable=False)
    cantidad = db.Column(db.Float, default=1.0)
    precio_unitario = db.Column(db.Float, nullable=False, default=0.0)
    subtotal = db.Column(db.Float, nullable=False, default=0.0)
    # Relaciones
    tarifa = db.relationship('TarifaServicio', backref='presupuesto_items_tarifa')


class AsientoContable(db.Model):
    """Asiento del diario contable."""
    __tablename__ = 'asiento_contable'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    descripcion = db.Column(db.String(300), nullable=False)
    tipo = db.Column(db.String(20), default='ingreso')  # ingreso, egreso, ajuste, apertura, cierre
    referencia = db.Column(db.String(100))
    referencia_id = db.Column(db.Integer, nullable=True)
    total_debe = db.Column(db.Float, default=0.0)
    total_haber = db.Column(db.Float, default=0.0)
    estado = db.Column(db.String(20), default='borrador')  # borrador, registrado, anulado
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones
    creado_por = db.relationship('Usuario', backref='asientos_creados')
    lineas = db.relationship('LineaContable', backref='asiento', lazy=True, cascade='all, delete-orphan')


class LineaContable(db.Model):
    """Línea de débito o crédito dentro de un asiento contable."""
    __tablename__ = 'linea_contable'
    id = db.Column(db.Integer, primary_key=True)
    asiento_id = db.Column(db.Integer, db.ForeignKey('asiento_contable.id'), nullable=False)
    cuenta_codigo = db.Column(db.String(30), nullable=False)
    cuenta_nombre = db.Column(db.String(150), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)  # debe, haber
    monto = db.Column(db.Float, nullable=False, default=0.0)
    descripcion = db.Column(db.String(200))


class CuentaContable(db.Model):
    """Plan de cuentas contable de la clínica."""
    __tablename__ = 'cuenta_contable'
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(150), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # activo, pasivo, patrimonio, ingreso, egreso
    categoria = db.Column(db.String(100))
    nivel = db.Column(db.Integer, default=1)
    cuenta_padre_id = db.Column(db.Integer, db.ForeignKey('cuenta_contable.id'), nullable=True)
    descripcion = db.Column(db.Text)
    activa = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    # Relaciones (self-referential)
    cuenta_padre = db.relationship('CuentaContable', backref='subcuentas', remote_side='CuentaContable.id')

# ==================== MÓDULO COMPRAS E INVENTARIO AVANZADO ====================

class Almacen(db.Model):
    __tablename__ = 'almacen'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    ubicacion = db.Column(db.String(200))
    responsable = db.Column(db.String(100))
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)


class OrdenCompra(db.Model):
    __tablename__ = 'orden_compra'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedor.id'), nullable=False)
    fecha_emision = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_entrega_esperada = db.Column(db.Date)
    estado = db.Column(db.String(20), default='borrador')  # borrador, aprobada, recibida, cancelada
    observaciones = db.Column(db.Text)
    subtotal = db.Column(db.Float, default=0.0)
    impuesto = db.Column(db.Float, default=16.0)
    total = db.Column(db.Float, default=0.0)
    creado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    aprobado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    fecha_aprobacion = db.Column(db.DateTime)
    # Relaciones
    proveedor = db.relationship('Proveedor', backref='ordenes_compra')
    creado_por = db.relationship('Usuario', foreign_keys=[creado_por_id], backref='ordenes_compra_creadas')
    aprobado_por = db.relationship('Usuario', foreign_keys=[aprobado_por_id], backref='ordenes_compra_aprobadas')
    items = db.relationship('OrdenCompraItem', backref='orden', lazy=True, cascade='all, delete-orphan')


class OrdenCompraItem(db.Model):
    __tablename__ = 'orden_compra_item'
    id = db.Column(db.Integer, primary_key=True)
    orden_id = db.Column(db.Integer, db.ForeignKey('orden_compra.id'), nullable=False)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'), nullable=True)
    descripcion = db.Column(db.String(200))
    cantidad = db.Column(db.Float, nullable=False, default=1)
    cantidad_recibida = db.Column(db.Float, default=0)
    precio_unitario = db.Column(db.Float, nullable=False, default=0.0)
    subtotal = db.Column(db.Float, default=0.0)
    # Relaciones
    medicamento = db.relationship('Medicamento', backref='items_ordenes_compra')
    insumo = db.relationship('Insumo', backref='items_ordenes_compra_insumo')


class RegistroCompra(db.Model):
    __tablename__ = 'registro_compra'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    tipo = db.Column(db.String(40), nullable=False)  # compra_medicamento, compra_insumo, gasto_operativo, servicio
    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedor.id'), nullable=True)
    orden_compra_id = db.Column(db.Integer, db.ForeignKey('orden_compra.id'), nullable=True)
    concepto = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text)
    monto_subtotal = db.Column(db.Float, default=0.0)
    impuesto = db.Column(db.Float, default=0.0)
    monto_total = db.Column(db.Float, default=0.0)
    metodo_pago = db.Column(db.String(30), default='efectivo')  # efectivo, transferencia, credito
    referencia_pago = db.Column(db.String(100))
    fecha_compra = db.Column(db.Date, nullable=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    almacen_id = db.Column(db.Integer, db.ForeignKey('almacen.id'), nullable=True)
    estado = db.Column(db.String(20), default='pendiente')  # pendiente, pagado, anulado
    # Relaciones
    proveedor = db.relationship('Proveedor', backref='registros_compras')
    orden_compra = db.relationship('OrdenCompra', backref='registros_compra')
    registrado_por = db.relationship('Usuario', backref='compras_registradas')
    almacen = db.relationship('Almacen', backref='compras_almacen')
    items = db.relationship('RegistroCompraItem', backref='compra', lazy=True, cascade='all, delete-orphan')


class RegistroCompraItem(db.Model):
    __tablename__ = 'registro_compra_item'
    id = db.Column(db.Integer, primary_key=True)
    compra_id = db.Column(db.Integer, db.ForeignKey('registro_compra.id'), nullable=False)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'), nullable=True)
    descripcion = db.Column(db.String(200))
    cantidad = db.Column(db.Float, nullable=False, default=1)
    precio_unitario = db.Column(db.Float, nullable=False, default=0.0)
    subtotal = db.Column(db.Float, default=0.0)
    # Relaciones
    medicamento = db.relationship('Medicamento', backref='compra_items_med')
    insumo = db.relationship('Insumo', backref='compra_items_ins')


class AjusteInventario(db.Model):
    __tablename__ = 'ajuste_inventario'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    tipo = db.Column(db.String(30), nullable=False)  # entrada, salida, ajuste_positivo, ajuste_negativo, merma, devolucion
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'), nullable=True)
    almacen_id = db.Column(db.Integer, db.ForeignKey('almacen.id'), nullable=True)
    cantidad = db.Column(db.Float, nullable=False)
    cantidad_anterior = db.Column(db.Float, default=0)
    cantidad_nueva = db.Column(db.Float, default=0)
    costo_unitario = db.Column(db.Float, default=0.0)
    motivo = db.Column(db.String(200))
    referencia = db.Column(db.String(100))
    observaciones = db.Column(db.Text)
    fecha_ajuste = db.Column(db.DateTime, default=datetime.utcnow)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    # Relaciones
    medicamento = db.relationship('Medicamento', backref='ajustes_inventario')
    insumo = db.relationship('Insumo', backref='ajustes_inventario_ins')
    almacen = db.relationship('Almacen', backref='ajustes_almacen')
    registrado_por = db.relationship('Usuario', backref='ajustes_realizados')


class TrasladoAlmacen(db.Model):
    __tablename__ = 'traslado_almacen'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    almacen_origen_id = db.Column(db.Integer, db.ForeignKey('almacen.id'), nullable=False)
    almacen_destino_id = db.Column(db.Integer, db.ForeignKey('almacen.id'), nullable=False)
    estado = db.Column(db.String(20), default='pendiente')  # pendiente, en_transito, recibido, cancelado
    fecha_traslado = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_recepcion = db.Column(db.DateTime)
    solicitado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    recibido_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    observaciones = db.Column(db.Text)
    # Relaciones
    almacen_origen = db.relationship('Almacen', foreign_keys=[almacen_origen_id], backref='traslados_como_origen')
    almacen_destino = db.relationship('Almacen', foreign_keys=[almacen_destino_id], backref='traslados_como_destino')
    solicitado_por = db.relationship('Usuario', foreign_keys=[solicitado_por_id], backref='traslados_solicitados')
    recibido_por = db.relationship('Usuario', foreign_keys=[recibido_por_id], backref='traslados_recibidos')
    items = db.relationship('TrasladoAlmacenItem', backref='traslado', lazy=True, cascade='all, delete-orphan')


class TrasladoAlmacenItem(db.Model):
    __tablename__ = 'traslado_almacen_item'
    id = db.Column(db.Integer, primary_key=True)
    traslado_id = db.Column(db.Integer, db.ForeignKey('traslado_almacen.id'), nullable=False)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'), nullable=True)
    descripcion = db.Column(db.String(200))
    cantidad = db.Column(db.Float, nullable=False, default=1)
    cantidad_recibida = db.Column(db.Float, default=0)
    # Relaciones
    medicamento = db.relationship('Medicamento', backref='traslado_items_med')
    insumo = db.relationship('Insumo', backref='traslado_items_ins')


class SolicitudInterna(db.Model):
    __tablename__ = 'solicitud_interna'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(20), unique=True, nullable=False)
    tipo = db.Column(db.String(30), nullable=False)  # requisicion, solicitud_compra, nota_despacho
    solicitante_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    departamento = db.Column(db.String(100))
    almacen_id = db.Column(db.Integer, db.ForeignKey('almacen.id'), nullable=True)
    estado = db.Column(db.String(20), default='borrador')  # borrador, pendiente, aprobada, rechazada, despachada
    fecha_solicitud = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_requerida = db.Column(db.Date)
    observaciones = db.Column(db.Text)
    aprobado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    # Relaciones
    solicitante = db.relationship('Usuario', foreign_keys=[solicitante_id], backref='solicitudes_internas')
    almacen = db.relationship('Almacen', backref='solicitudes_almacen')
    aprobado_por = db.relationship('Usuario', foreign_keys=[aprobado_por_id], backref='solicitudes_aprobadas')
    items = db.relationship('SolicitudInternaItem', backref='solicitud', lazy=True, cascade='all, delete-orphan')


class SolicitudInternaItem(db.Model):
    __tablename__ = 'solicitud_interna_item'
    id = db.Column(db.Integer, primary_key=True)
    solicitud_id = db.Column(db.Integer, db.ForeignKey('solicitud_interna.id'), nullable=False)
    medicamento_id = db.Column(db.Integer, db.ForeignKey('medicamento.id'), nullable=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'), nullable=True)
    descripcion = db.Column(db.String(200))
    cantidad_solicitada = db.Column(db.Float, nullable=False, default=1)
    cantidad_aprobada = db.Column(db.Float, default=0)
    cantidad_despachada = db.Column(db.Float, default=0)
    observaciones = db.Column(db.String(200))
    # Relaciones
    medicamento = db.relationship('Medicamento', backref='solicitud_items_med')
    insumo = db.relationship('Insumo', backref='solicitud_items_ins')

# ==================== FIN NUEVOS MODELOS ====================

# Rutas para Configuración y Usuarios (pie de página)

import werkzeug
@app.route('/configuracion', methods=['GET', 'POST'])
@login_required
def configuracion():
    empresa = Empresa.query.first()
    if request.method == 'POST' and 'motor_bd' in request.form:
        ok, msg = guardar_motor_bd(
            request.form.get('motor_bd'),
            postgres={
                'host': request.form.get('pg_host'),
                'port': request.form.get('pg_port'),
                'user': request.form.get('pg_user'),
                'password': request.form.get('pg_password'),
                'db': request.form.get('pg_db'),
            }
        )
        flash(msg, 'success' if ok else 'danger')
        return redirect(url_for('configuracion', _anchor='tabGeneral'))
    if request.method == 'POST':
        # Formularios parciales por pestaña: los campos ausentes conservan el valor actual
        razon_social = request.form.get('razon_social') or (empresa.razon_social if empresa else '')
        rif = request.form.get('rif') or (empresa.rif if empresa else '')
        direccion = request.form.get('direccion') or (empresa.direccion if empresa else '')
        logo_file = request.files.get('logo')
        logo_path = empresa.logo if empresa and empresa.logo else None
        if logo_file and logo_file.filename:
            filename = werkzeug.utils.secure_filename(logo_file.filename)
            logo_path = os.path.join('static', 'logos', filename)
            os.makedirs(os.path.dirname(logo_path), exist_ok=True)
            logo_file.save(logo_path)
        correo_emisor = request.form.get('correo_emisor', empresa.correo_emisor if empresa else '')
        correo_password = request.form.get('correo_password', empresa.correo_password if empresa else '')
        smtp_server = request.form.get('smtp_server', empresa.smtp_server if empresa else 'smtp.gmail.com')
        smtp_port = request.form.get('smtp_port', empresa.smtp_port if empresa else '587')
        if empresa:
            empresa.razon_social = razon_social
            empresa.rif = rif
            empresa.direccion = direccion
            empresa.logo = logo_path
            empresa.correo_emisor = correo_emisor
            empresa.correo_password = correo_password
            empresa.smtp_server = smtp_server
            empresa.smtp_port = smtp_port
        else:
            empresa = Empresa(
                razon_social=razon_social,
                rif=rif,
                direccion=direccion,
                logo=logo_path,
                correo_emisor=correo_emisor,
                correo_password=correo_password,
                smtp_server=smtp_server,
                smtp_port=smtp_port
            )
            db.session.add(empresa)
        ancla = 'tabCorreo' if 'correo_emisor' in request.form else 'tabGeneral'
        db.session.commit()
        if 'correo_emisor' in request.form:
            flash('Configuración de correo actualizada correctamente.')
        else:
            flash('Datos de la empresa actualizados correctamente.')
        return redirect(url_for('configuracion', _anchor=ancla))
    cfg_fiscal = None
    try:
        from routes.fiscal import ConfiguracionFiscal
        cfg_fiscal = ConfiguracionFiscal.unica()
    except Exception as _cfgfe:
        app.logger.error(f'Config fiscal para pantalla configuracion: {_cfgfe}')
    return render_template('configuracion.html', empresa=empresa,
                           cfg_fiscal=cfg_fiscal,
                           motor_bd_actual=app.config.get('MOTOR_BD'))


# Ejemplo: solo administradores pueden ver la lista de usuarios
@app.route('/usuarios')
@login_required
@role_required('administrador')
def usuarios():
    usuarios_list = Usuario.query.all()
    return render_template('usuarios.html', usuarios=usuarios_list)

# Ruta para crear nuevo usuario (solo admin)
@app.route('/usuarios/nuevo', methods=['GET', 'POST'])
@login_required
@role_required('administrador')
def nuevo_usuario():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        rol = request.form['rol']
        nombre_completo = request.form.get('nombre_completo', '')
        if Usuario.query.filter_by(username=username).first():
            flash('El nombre de usuario ya existe.', 'danger')
            return redirect(url_for('nuevo_usuario'))
        if Usuario.query.filter_by(email=email).first():
            flash('El correo ya está registrado.', 'danger')
            return redirect(url_for('nuevo_usuario'))
        user = Usuario(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            rol=rol,
            nombre_completo=nombre_completo,
            medico_id=int(request.form['medico_id']) if rol == 'medico' and request.form.get('medico_id') else None,
            enfermera_id=int(request.form['enfermera_id']) if rol == 'enfermera' and request.form.get('enfermera_id') else None
        )
        db.session.add(user)
        db.session.commit()
        flash('Usuario creado exitosamente.', 'success')
        return redirect(url_for('usuarios'))
    return render_template('usuarios_nuevo.html',
                           medicos=Medico.query.order_by(Medico.apellido).all(),
                           enfermeras=Enfermera.query.order_by(Enfermera.apellido).all())

# Ruta para editar usuario (solo admin)
@app.route('/usuarios/<int:id>/editar', methods=['GET', 'POST'])
@login_required
@role_required('administrador')
def editar_usuario(id):
    usuario = Usuario.query.get_or_404(id)
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form.get('password')
        rol = request.form['rol']
        nombre_completo = request.form.get('nombre_completo', '')
        
        if Usuario.query.filter(Usuario.username == username, Usuario.id != id).first():
            flash('El nombre de usuario ya existe.', 'danger')
            return redirect(url_for('editar_usuario', id=id))
        if Usuario.query.filter(Usuario.email == email, Usuario.id != id).first():
            flash('El correo ya está registrado.', 'danger')
            return redirect(url_for('editar_usuario', id=id))
        
        usuario.username = username
        usuario.email = email
        usuario.rol = rol
        usuario.nombre_completo = nombre_completo
        usuario.medico_id = (int(request.form['medico_id'])
                             if rol == 'medico' and request.form.get('medico_id') else None)
        usuario.enfermera_id = (int(request.form['enfermera_id'])
                                if rol == 'enfermera' and request.form.get('enfermera_id') else None)
        if password:
            usuario.password_hash = generate_password_hash(password)

        db.session.commit()
        flash('Usuario actualizado exitosamente.', 'success')
        return redirect(url_for('usuarios'))
    return render_template('usuarios_editar.html', usuario=usuario,
                           medicos=Medico.query.order_by(Medico.apellido).all(),
                           enfermeras=Enfermera.query.order_by(Enfermera.apellido).all())

# Ruta para eliminar usuario (solo admin)
@app.route('/usuarios/<int:id>/eliminar', methods=['POST'])
@login_required
@role_required('administrador')
def eliminar_usuario(id):
    usuario = Usuario.query.get_or_404(id)
    if usuario.username == 'admin':
        flash('No se puede eliminar el usuario administrador principal.', 'danger')
        return redirect(url_for('usuarios'))
    db.session.delete(usuario)
    db.session.commit()
    flash('Usuario eliminado exitosamente.', 'success')
    return redirect(url_for('usuarios'))

# Módulos en desarrollo: (endpoint, url, nombre, descripción, icono)
modulos_en_desarrollo = [
    ('enfermeria_balance_hidrico', '/enfermeria/balance-hidrico', 'Hoja de Balance Hídrico', 'Control de líquidos administrados, eliminados y balance por paciente.', 'fas fa-tint'),
    ('estudios_externos', '/estudios/externos', 'Registros y Estudios Externos', 'Carga y consulta de estudios diagnósticos realizados fuera de la institución.', 'fas fa-file-medical'),
    ('notas_despacho', '/compras/notas-despacho', 'Notas de Despacho', 'Registro y control de notas de despacho de inventario.', 'fas fa-shipping-fast'),
    # ('administracion_dashboard' ahora es ruta real más abajo)
    ('convenios_baremos', '/administracion/convenios', 'Convenios y Baremos de Seguros / Empresas', 'Convenios y baremos por seguro o empresa para facturación y honorarios.', 'fas fa-file-signature'),
    ('gestion_entidades', '/administracion/entidades', 'Gestión de Empresas, Seguros y Proveedores', 'Panel consolidado de gestiones de empresas, seguros y proveedores.', 'fas fa-building'),
    ('libro_diario_mayor', '/contabilidad/libro-diario', 'Libro Diario y Mayor', 'Libro diario y mayor automático a partir de los asientos contables.', 'fas fa-book-open'),
    ('balances_financieros', '/contabilidad/balances', 'Balances y Estados Financieros', 'Balance de comprobación, estado de resultados y balance general.', 'fas fa-file-invoice'),
    ('registro_personal', '/personal', 'Registro de Personal', 'Gestión centralizada de médicos, enfermeras, bioanalistas, radiólogos y personal administrativo.', 'fas fa-users'),
    ('nomina_enfermeria', '/nomina/enfermeria', 'Nómina de Enfermería', 'Nómina del personal de enfermería.', 'fas fa-user-nurse'),
    ('nomina_bioanalistas', '/nomina/bioanalistas', 'Nómina de Bioanalistas', 'Nómina del personal de bioanálisis.', 'fas fa-vial'),
    ('nomina_radiologos', '/nomina/radiologos', 'Nómina de Radiólogos', 'Nómina del personal de radiología.', 'fas fa-x-ray'),
    ('nomina_personal_general', '/nomina/personal-general', 'Nómina de Personal General', 'Nómina del personal administrativo y general.', 'fas fa-id-badge'),
]

for _endpoint, _url, _nombre, _desc, _icono in modulos_en_desarrollo:
    def _vista(nombre=_nombre, desc=_desc, icono=_icono):
        return render_template('modulos/en_desarrollo.html', nombre=nombre, descripcion=desc, icono=icono)
    app.add_url_rule(_url, _endpoint, login_required(_vista))

 

# (Las rutas de editar/eliminar usuario se moverán después de la inicialización de Flask y los decoradores)

# Filtros personalizados de Jinja2
@app.template_filter('from_json')
def from_json_filter(value):
    if value:
        try:
            import json
            return json.loads(value)
        except:
            return None
    return None

app.jinja_env.globals['now'] = datetime.now
from datetime import timedelta as _timedelta
app.jinja_env.globals['timedelta'] = _timedelta

# Rutas principales
@app.route('/')
@login_required
def index():
    # Obtener conteos reales usando modelos SQLAlchemy
    pacientes_count = db.session.query(Paciente).count()
    medicos_count = db.session.query(Medico).count()
    laboratorio_count = db.session.query(Examen).filter(Examen.tipo_examen.ilike('%laboratorio%')).count()
    imagenologia_count = db.session.query(Examen).filter(Examen.tipo_examen.ilike('%imagenolog%')).count()
    return render_template(
        'index.html',
        pacientes_count=pacientes_count,
        medicos_count=medicos_count,
        laboratorio_count=laboratorio_count,
        imagenologia_count=imagenologia_count
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = Usuario.query.filter_by(username=username).first()
        
        if user and user.activo and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('index'))
        elif user and not user.activo:
            flash('Usuario desactivado. Contacte al administrador.')
        else:
            flash('Usuario o contraseña incorrectos')
    
    return render_template('login.html')

# NOTA: el registro público de usuarios fue deshabilitado por seguridad.
# Los usuarios se crean desde el panel de administración (rol administrador)
# o mediante la herramienta del vendor (usuario 'soporte').
# La plantilla templates/register.html se conserva solo como referencia.

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# Rutas para Pacientes
@app.route('/pacientes')
@login_required
@role_required('administrador', 'medico', 'enfermera', 'recepcion')
def pacientes():
    pacientes_list = Paciente.query.all()
    return render_template('pacientes/index.html', pacientes=pacientes_list)
    
# Ruta para permisos
@app.route('/permisos')
def permisos():
    return render_template('permisos.html')
    
# Ruta para auditoria
@app.route('/auditoria')
def auditoria():
    return render_template('auditoria/index.html')

@app.route('/api/pacientes/verificar')
@login_required
def api_verificar_paciente():
    """Verifica si una cédula/RIF ya está registrada. Usado por el formulario
de nuevo paciente para evitar duplicados antes de habilitar el registro."""
    cedula = (request.args.get('cedula') or '').strip()
    if not cedula:
        return jsonify({'exists': False, 'paciente': None})
    p = Paciente.query.filter_by(dni=cedula).first()
    if not p:
        return jsonify({'exists': False, 'paciente': None})
    return jsonify({
        'exists': True,
        'paciente': {
            'id': p.id,
            'dni': p.dni,
            'nombre': p.nombre,
            'apellido': p.apellido,
            'nombre_completo': f'{p.nombre} {p.apellido}',
            'telefono': p.telefono or '',
            'email': p.email or '',
            'fecha_registro': p.fecha_registro.strftime('%d/%m/%Y') if p.fecha_registro else '',
        }
    })


@app.route('/pacientes/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_paciente():
    if request.method == 'POST':
        dni = request.form['dni'].strip()
        if Paciente.query.filter_by(dni=dni).first():
            flash('Ya existe un paciente con ese Cédula/RIF.', 'danger')
            return render_template('pacientes/nuevo.html',
                                   seguros=Seguro.query.all(), empresas=EmpresaAfiliadora.query.all())
        tipo_afiliacion = request.form.get('tipo_afiliacion', '')
        seguro_id = int(request.form['seguro_id']) if tipo_afiliacion == 'seguro' and request.form.get('seguro_id') else None
        empresa_id = int(request.form['empresa_afiliadora_id']) if tipo_afiliacion == 'empresa' and request.form.get('empresa_afiliadora_id') else None
        paciente = Paciente(
            dni=dni,
            nombre=request.form['nombre'],
            apellido=request.form['apellido'],
            fecha_nacimiento=datetime.strptime(request.form['fecha_nacimiento'], '%Y-%m-%d').date(),
            genero=request.form['genero'],
            telefono=request.form.get('telefono', ''),
            email=request.form.get('email', ''),
            direccion=request.form.get('direccion', ''),
            seguro_id=seguro_id,
            empresa_afiliadora_id=empresa_id,
            alergias=(request.form.get('alergias') or '').strip() or None,
            alergias_ninguna=bool(request.form.get('alergias_ninguna')),
            antecedentes_medicos=(request.form.get('antecedentes_medicos') or '').strip() or None,
            alertas_medicas=(request.form.get('alertas_medicas') or '').strip() or None,
        )
        db.session.add(paciente)
        db.session.commit()
        flash('Paciente registrado exitosamente')
        return redirect(url_for('pacientes'))

    return render_template('pacientes/nuevo.html',
                           seguros=Seguro.query.all(), empresas=EmpresaAfiliadora.query.all())

@app.route('/pacientes/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_paciente(id):
    paciente = Paciente.query.get_or_404(id)
    if request.method == 'POST':
        dni = request.form['dni']
        if Paciente.query.filter(Paciente.dni == dni, Paciente.id != id).first():
            flash('Ya existe otro paciente con ese Cédula/RIF.', 'danger')
            return render_template('pacientes/editar.html', paciente=paciente,
                                   seguros=Seguro.query.all(), empresas=EmpresaAfiliadora.query.all())
        tipo_afiliacion = request.form.get('tipo_afiliacion', '')
        paciente.dni = dni
        paciente.nombre = request.form['nombre']
        paciente.apellido = request.form['apellido']
        paciente.fecha_nacimiento = datetime.strptime(request.form['fecha_nacimiento'], '%Y-%m-%d').date()
        paciente.genero = request.form['genero']
        paciente.telefono = request.form.get('telefono', '')
        paciente.email = request.form.get('email', '')
        paciente.direccion = request.form.get('direccion', '')
        paciente.seguro_id = int(request.form['seguro_id']) if tipo_afiliacion == 'seguro' and request.form.get('seguro_id') else None
        paciente.empresa_afiliadora_id = int(request.form['empresa_afiliadora_id']) if tipo_afiliacion == 'empresa' and request.form.get('empresa_afiliadora_id') else None
        paciente.alergias = (request.form.get('alergias') or '').strip() or None
        paciente.alergias_ninguna = bool(request.form.get('alergias_ninguna'))
        paciente.antecedentes_medicos = (request.form.get('antecedentes_medicos') or '').strip() or None
        paciente.alertas_medicas = (request.form.get('alertas_medicas') or '').strip() or None
        db.session.commit()
        flash('Paciente actualizado exitosamente')
        return redirect(url_for('pacientes'))
    return render_template('pacientes/editar.html', paciente=paciente,
                           seguros=Seguro.query.all(), empresas=EmpresaAfiliadora.query.all())

@app.route('/pacientes/<int:id>/detalle')
@login_required
def detalle_paciente(id):
    paciente = Paciente.query.get_or_404(id)
    afiliacion = None
    if paciente.seguro:
        afiliacion = {'tipo': 'Seguro', 'nombre': paciente.seguro.nombre}
    elif paciente.empresa_afiliadora:
        afiliacion = {'tipo': 'Empresa', 'nombre': paciente.empresa_afiliadora.nombre}
    return jsonify({
        'id': paciente.id,
        'dni': paciente.dni,
        'nombre': paciente.nombre,
        'apellido': paciente.apellido,
        'nombre_completo': f"{paciente.nombre} {paciente.apellido}",
        'fecha_nacimiento': paciente.fecha_nacimiento.strftime('%d/%m/%Y') if paciente.fecha_nacimiento else '',
        'edad': _calcular_edad(paciente.fecha_nacimiento) if paciente.fecha_nacimiento else None,
        'genero': paciente.genero,
        'telefono': paciente.telefono or '',
        'email': paciente.email or '',
        'direccion': paciente.direccion or '',
        'grupo_sanguineo': paciente.grupo_sanguineo or '',
        'alergias': paciente.alergias or '',
        'alergias_ninguna': bool(paciente.alergias_ninguna),
        'antecedentes_medicos': paciente.antecedentes_medicos or '',
        'alertas_medicas': paciente.alertas_medicas or '',
        'afiliacion': afiliacion,
        'fecha_registro': paciente.fecha_registro.strftime('%d/%m/%Y') if paciente.fecha_registro else ''
    })

def _calcular_edad(fecha_nacimiento):
    hoy = date.today()
    edad = hoy.year - fecha_nacimiento.year
    if (hoy.month, hoy.day) < (fecha_nacimiento.month, fecha_nacimiento.day):
        edad -= 1
    return edad

# Rutas para Médicos
@app.route('/medicos')
@login_required
@role_required('administrador', 'medico', 'enfermera', 'recepcion')
def medicos():
    medicos_list = Medico.query.all()
    return render_template('medicos/index.html', medicos=medicos_list)

@app.route('/medicos/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_medico():
    if request.method == 'POST':
        tarifa_id = request.form.get('tarifa_consulta_id') or None
        medico = Medico(
            dni=request.form['dni'],
            nombre=request.form['nombre'],
            apellido=request.form['apellido'],
            especialidad=request.form['especialidad'],
            telefono=request.form['telefono'],
            email=request.form['email'],
            tarifa_consulta_id=int(tarifa_id) if tarifa_id else None
        )
        db.session.add(medico)
        db.session.commit()
        flash('Médico registrado exitosamente')
        return redirect(url_for('medicos'))

    tarifas_consulta = TarifaServicio.query.filter(
        TarifaServicio.categoria.like('consulta%'),
        TarifaServicio.activo == True).order_by(TarifaServicio.categoria, TarifaServicio.nombre).all()
    return render_template('medicos/nuevo.html', tarifas_consulta=tarifas_consulta)

@app.route('/medicos/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_medico(id):
    medico = Medico.query.get_or_404(id)
    if request.method == 'POST':
        dni = request.form['dni']
        if Medico.query.filter(Medico.dni == dni, Medico.id != id).first():
            flash('Ya existe otro médico con ese Cédula/RIF.', 'danger')
            return render_template('medicos/editar.html', medico=medico)
        medico.dni = dni
        medico.nombre = request.form['nombre']
        medico.apellido = request.form['apellido']
        medico.especialidad = request.form['especialidad']
        medico.telefono = request.form.get('telefono', '')
        medico.email = request.form.get('email', '')
        tarifa_id = request.form.get('tarifa_consulta_id') or None
        medico.tarifa_consulta_id = int(tarifa_id) if tarifa_id else None
        db.session.commit()
        flash('Médico actualizado exitosamente')
        return redirect(url_for('editar_medico', id=medico.id))
    tarifas_consulta = TarifaServicio.query.filter(
        TarifaServicio.categoria.like('consulta%'),
        TarifaServicio.activo == True).order_by(TarifaServicio.categoria, TarifaServicio.nombre).all()
    return render_template('medicos/editar.html', medico=medico, tarifas_consulta=tarifas_consulta)

# Rutas para Insumos
@app.route('/insumos')
@login_required
@role_required('administrador', 'enfermera')
def insumos():
    insumos_list = Insumo.query.all()
    return render_template('insumos/index.html', insumos=insumos_list)

@app.route('/insumos/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_insumo():
    if request.method == 'POST':
        insumo = Insumo(
            codigo=request.form['codigo'],
            nombre=request.form['nombre'],
            descripcion=request.form['descripcion'],
            stock=int(request.form['stock']),
            stock_minimo=int(request.form['stock_minimo']),
            precio_unitario=float(request.form['precio_unitario'])
        )
        db.session.add(insumo)
        db.session.commit()
        flash('Insumo registrado exitosamente')
        return redirect(url_for('insumos'))
    
    return render_template('insumos/nuevo.html')


# Rutas para Medicamentos
@app.route('/medicamentos')
@login_required
@role_required('administrador', 'enfermera')
def medicamentos():
    medicamentos_list = Medicamento.query.all()
    return render_template('medicamentos/index.html', medicamentos=medicamentos_list)
@app.route('/accesos_directos')
@login_required
def accesos_directos():
    accesos = obtener_accesos_directos_usuario(current_user.id)
    return render_template('accesos_directos/index.html', accesos=accesos)

@app.route('/medicamentos/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_medicamento():
    if request.method == 'POST':
        medicamento = Medicamento(
            codigo=request.form['codigo'],
            nombre=request.form['nombre'],
            descripcion=request.form['descripcion'],
            principio_activo=request.form['principio_activo'],
            presentacion=request.form['presentacion'],
            stock=int(request.form['stock']),
            stock_minimo=int(request.form['stock_minimo']),
            precio_unitario=float(request.form['precio_unitario']),
            fecha_vencimiento=datetime.strptime(request.form['fecha_vencimiento'], '%Y-%m-%d').date() if request.form['fecha_vencimiento'] else None
        )
        db.session.add(medicamento)
        db.session.commit()
        flash('Medicamento registrado exitosamente')
        return redirect(url_for('medicamentos'))
    
    return render_template('medicamentos/nuevo.html')

@app.route('/medicamentos/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_medicamento(id):
    medicamento = Medicamento.query.get_or_404(id)
    
    if request.method == 'POST':
        medicamento.codigo = request.form['codigo']
        medicamento.nombre = request.form['nombre']
        medicamento.descripcion = request.form['descripcion']
        medicamento.principio_activo = request.form['principio_activo']
        medicamento.presentacion = request.form['presentacion']
        medicamento.stock = int(request.form['stock'])
        medicamento.stock_minimo = int(request.form['stock_minimo'])
        medicamento.precio_unitario = float(request.form['precio_unitario'])
        
        if request.form.get('fecha_vencimiento'):
            medicamento.fecha_vencimiento = datetime.strptime(request.form['fecha_vencimiento'], '%Y-%m-%d').date()
        else:
            medicamento.fecha_vencimiento = None
        
        db.session.commit()
        flash('Medicamento actualizado exitosamente')
        return redirect(url_for('medicamentos'))
    
    return render_template('medicamentos/editar.html', medicamento=medicamento)

@app.route('/medicamentos/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_medicamento(id):
    medicamento = Medicamento.query.get_or_404(id)
    nombre = medicamento.nombre
    
    try:
        db.session.delete(medicamento)
        db.session.commit()
        flash(f'Medicamento "{nombre}" eliminado exitosamente')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar el medicamento: {str(e)}', 'error')
    
    return redirect(url_for('medicamentos'))


# ===== Importar / Exportar Excel: Medicamentos e Insumos =====

def _normalizar_header(h):
    import unicodedata
    h = str(h or '').strip().lower()
    h = ''.join(c for c in unicodedata.normalize('NFKD', h) if not unicodedata.combining(c))
    return h.replace(' ', '_').replace('-', '_')


_MED_CAMPO_ALIAS = {
    'codigo': ['codigo', 'cod', 'code'],
    'nombre': ['nombre', 'name', 'medicamento', 'producto'],
    'descripcion': ['descripcion', 'description', 'desc', 'detalle'],
    'principio_activo': ['principio_activo', 'principio', 'activo', 'principioactivo'],
    'presentacion': ['presentacion', 'presentation', 'presenta', 'forma'],
    'categoria': ['categoria', 'category', 'tipo'],
    'ubicacion': ['ubicacion', 'location', 'estante', 'almacen', 'lugar'],
    'stock': ['stock', 'existencia', 'cantidad', 'qty', 'unidades'],
    'stock_minimo': ['stock_minimo', 'minimo', 'min', 'stockmin'],
    'precio_unitario': ['precio_unitario', 'precio', 'precio_unit', 'costo', 'cost', 'price', 'precio_unitario_usd'],
    'fecha_vencimiento': ['fecha_vencimiento', 'vencimiento', 'expiracion', 'expiry', 'caducidad', 'vence'],
}

_INSUMO_CAMPO_ALIAS = {
    'codigo': ['codigo', 'cod', 'code'],
    'nombre': ['nombre', 'name', 'insumo', 'producto', 'articulo'],
    'descripcion': ['descripcion', 'description', 'desc', 'detalle'],
    'stock': ['stock', 'existencia', 'cantidad', 'qty', 'unidades'],
    'stock_minimo': ['stock_minimo', 'minimo', 'min', 'stockmin'],
    'precio_unitario': ['precio_unitario', 'precio', 'precio_unit', 'costo', 'cost', 'price'],
}


def _parse_numero(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return v
    s = str(v).strip().replace('$', '').replace(',', '').replace('Bs', '').strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _parse_fecha(v):
    if v is None or v == '':
        return None
    if isinstance(v, datetime):
        return v.date()
    import datetime as _dt
    if isinstance(v, _dt.date):
        return v
    s = str(v).strip()
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d/%m/%y', '%Y/%m/%d'):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _leer_excel_subida(file_storage):
    """Lee un .xlsx subido y devuelve (headers_normalizados, filas como lista de dict)."""
    import openpyxl
    from io import BytesIO
    wb = openpyxl.load_workbook(BytesIO(file_storage.read()), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return [], []
    headers = [_normalizar_header(c) for c in rows[0]]
    datos = []
    for r in rows[1:]:
        if not any(c is not None and str(c).strip() != '' for c in r):
            continue
        datos.append(dict(zip(headers, r)))
    return headers, datos


def _mapear_fila(fila, alias_map):
    """Traduce una fila de excel (headers normalizados) a {campo: valor} según alias."""
    out = {}
    for campo, aliases in alias_map.items():
        for key in aliases:
            if key in fila and fila[key] not in (None, ''):
                out[campo] = fila[key]
                break
    return out


def _importar_registros(file_storage, modelo, alias_map, campos_requeridos,
                        destino_url, nombre_modulo):
    try:
        headers, filas = _leer_excel_subida(file_storage)
    except Exception as e:
        flash(f'Error leyendo el Excel: {e}', 'danger')
        return redirect(url_for(destino_url))
    if not filas:
        flash('El archivo no contiene datos para importar.', 'warning')
        return redirect(url_for(destino_url))

    creados = actualizados = omitidos = 0
    for fila in filas:
        datos = _mapear_fila(fila, alias_map)
        codigo = str(datos.get('codigo') or '').strip()
        nombre = str(datos.get('nombre') or '').strip()
        if not codigo or not nombre:
            omitidos += 1
            continue
        try:
            if modelo is Medicamento:
                registro = Medicamento.query.filter_by(codigo=codigo).first()
                if not registro:
                    registro = Medicamento(codigo=codigo, nombre=nombre,
                                           precio_unitario=0)
                    db.session.add(registro)
                    creados += 1
                else:
                    actualizados += 1
                if 'descripcion' in datos:
                    registro.descripcion = str(datos['descripcion'])
                if 'principio_activo' in datos:
                    registro.principio_activo = str(datos['principio_activo'])
                if 'presentacion' in datos:
                    registro.presentacion = str(datos['presentacion'])
                if 'categoria' in datos:
                    registro.categoria = str(datos['categoria'])
                if 'ubicacion' in datos:
                    registro.ubicacion = str(datos['ubicacion'])
                if 'fecha_vencimiento' in datos:
                    registro.fecha_vencimiento = _parse_fecha(datos['fecha_vencimiento'])
            else:
                registro = Insumo.query.filter_by(codigo=codigo).first()
                if not registro:
                    registro = Insumo(codigo=codigo, nombre=nombre,
                                      precio_unitario=0)
                    db.session.add(registro)
                    creados += 1
                else:
                    actualizados += 1
                if 'descripcion' in datos:
                    registro.descripcion = str(datos['descripcion'])

            if 'stock' in datos:
                n = _parse_numero(datos['stock'])
                if n is not None:
                    registro.stock = int(n)
            if 'stock_minimo' in datos:
                n = _parse_numero(datos['stock_minimo'])
                if n is not None:
                    registro.stock_minimo = int(n)
            if 'precio_unitario' in datos:
                n = _parse_numero(datos['precio_unitario'])
                if n is not None:
                    registro.precio_unitario = n
            registro.nombre = nombre
        except Exception:
            db.session.rollback()
            omitidos += 1
            continue
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        flash(f'Error guardando los registros: {e}', 'danger')
        return redirect(url_for(destino_url))

    flash(f'{nombre_modulo}: {creados} creado(s), {actualizados} actualizado(s), {omitidos} omitido(s).', 'success')
    return redirect(url_for(destino_url))


@app.route('/medicamentos/exportar')
@login_required
@role_required('administrador', 'enfermera')
def medicamentos_exportar():
    from openpyxl import Workbook
    from io import BytesIO
    wb = Workbook()
    ws = wb.active
    ws.title = 'Medicamentos'
    ws.append(['codigo', 'nombre', 'descripcion', 'principio_activo', 'presentacion',
               'categoria', 'ubicacion', 'stock', 'stock_minimo', 'precio_unitario',
               'fecha_vencimiento'])
    for m in Medicamento.query.order_by(Medicamento.nombre).all():
        ws.append([m.codigo, m.nombre, m.descripcion or '', m.principio_activo or '',
                   m.presentacion or '', m.categoria or '', m.ubicacion or '',
                   m.stock or 0, m.stock_minimo or 0, m.precio_unitario or 0,
                   m.fecha_vencimiento.strftime('%d/%m/%Y') if m.fecha_vencimiento else ''])
    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    return send_file(bio, as_attachment=True, download_name='medicamentos.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/medicamentos/importar', methods=['POST'])
@login_required
@role_required('administrador', 'enfermera')
def medicamentos_importar():
    if 'archivo' not in request.files:
        flash('No se seleccionó ningún archivo.', 'warning')
        return redirect(url_for('medicamentos'))
    return _importar_registros(request.files['archivo'], Medicamento, _MED_CAMPO_ALIAS,
                               None, 'medicamentos', 'Medicamentos importados')


@app.route('/insumos/exportar')
@login_required
@role_required('administrador', 'enfermera')
def insumos_exportar():
    from openpyxl import Workbook
    from io import BytesIO
    wb = Workbook()
    ws = wb.active
    ws.title = 'Insumos'
    ws.append(['codigo', 'nombre', 'descripcion', 'stock', 'stock_minimo', 'precio_unitario'])
    for i in Insumo.query.order_by(Insumo.nombre).all():
        ws.append([i.codigo, i.nombre, i.descripcion or '', i.stock or 0,
                   i.stock_minimo or 0, i.precio_unitario or 0])
    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    return send_file(bio, as_attachment=True, download_name='insumos.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/insumos/importar', methods=['POST'])
@login_required
@role_required('administrador', 'enfermera')
def insumos_importar():
    if 'archivo' not in request.files:
        flash('No se seleccionó ningún archivo.', 'warning')
        return redirect(url_for('insumos'))
    return _importar_registros(request.files['archivo'], Insumo, _INSUMO_CAMPO_ALIAS,
                               None, 'insumos', 'Insumos importados')


# Rutas para Honorarios Médicos
@app.route('/honorarios')
@login_required
def honorarios():
    medico_id = request.args.get('medico_id', type=int)
    if medico_id:
        medico = Medico.query.get_or_404(medico_id)
        honorarios_list = HonorarioMedico.query.filter_by(medico_id=medico_id).order_by(HonorarioMedico.activo.desc(), HonorarioMedico.fecha_registro.desc()).all()
    else:
        medico = None
        honorarios_list = HonorarioMedico.query.order_by(HonorarioMedico.activo.desc(), HonorarioMedico.fecha_registro.desc()).all()
    medicos_list = Medico.query.all()
    return render_template('honorarios/index.html', honorarios=honorarios_list,
                           medicos=medicos_list, medico_filtro=medico)

@app.route('/honorarios/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_honorario():
    if request.method == 'POST':
        tipo = request.form.get('tipo', 'monto_directo')
        if tipo not in ('porcentaje', 'monto_directo'):
            flash('Tipo de honorario no válido.', 'danger')
            return redirect(url_for('honorarios'))
        valor = float(request.form['valor'])
        if valor <= 0 or (tipo == 'porcentaje' and valor > 100):
            flash('El valor debe ser mayor que 0 (porcentaje entre 1 y 100).', 'danger')
            return redirect(url_for('honorarios'))
        
        # Verificar si ya existe un esquema global para este médico
        honorario_existente = HonorarioMedico.query.filter_by(
            medico_id=int(request.form['medico_id']),
            servicio='GLOBAL'
        ).first()
        
        if honorario_existente:
            # Actualizar el esquema existente
            honorario_existente.tipo = tipo
            honorario_existente.valor = valor
            honorario_existente.descripcion = request.form.get('descripcion', '')
            honorario_existente.activo = True
            flash('Esquema global de honorarios actualizado exitosamente')
        else:
            # Crear nuevo esquema global
            honorario = HonorarioMedico(
                medico_id=int(request.form['medico_id']),
                servicio='GLOBAL',  # Servicio global para todos los tipos
                tipo=tipo,
                valor=valor,
                descripcion=request.form.get('descripcion', '')
            )
            db.session.add(honorario)
            flash('Esquema global de honorarios registrado exitosamente')
        
        db.session.commit()
        return redirect(url_for('honorarios', medico_id=int(request.form['medico_id'])))

    medicos_list = Medico.query.all()
    medico_id = request.args.get('medico_id', type=int)
    return render_template('honorarios/nuevo.html', medicos=medicos_list, medico_id=medico_id)

@app.route('/honorarios/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_honorario(id):
    honorario = HonorarioMedico.query.get_or_404(id)
    if request.method == 'POST':
        tipo = request.form.get('tipo', 'monto_directo')
        if tipo not in ('porcentaje', 'monto_directo'):
            flash('Tipo de honorario no válido.', 'danger')
            return redirect(url_for('honorarios'))
        valor = float(request.form['valor'])
        if valor <= 0 or (tipo == 'porcentaje' and valor > 100):
            flash('El valor debe ser mayor que 0 (porcentaje entre 1 y 100).', 'danger')
            return redirect(url_for('honorarios', medico_id=honorario.medico_id))
        honorario.tipo = tipo
        honorario.valor = valor
        honorario.descripcion = request.form.get('descripcion', '')
        honorario.activo = 'activo' in request.form
        db.session.commit()
        flash('Esquema global de honorarios actualizado exitosamente')
        return redirect(url_for('honorarios', medico_id=honorario.medico_id))
    return render_template('honorarios/editar.html', honorario=honorario)

@app.route('/honorarios/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_honorario(id):
    honorario = HonorarioMedico.query.get_or_404(id)
    medico_id = honorario.medico_id
    db.session.delete(honorario)
    db.session.commit()
    flash('Honorario eliminado exitosamente')
    return redirect(url_for('honorarios', medico_id=medico_id))

# Rutas para Pagos de Honorarios
@app.route('/nomina/pagos_honorarios')
@login_required
def pagos_honorarios():
    return render_template('nomina/pagos_honorarios.html',
                           profesionales=_lista_profesionales())

@app.route('/nomina/pagos_honorarios/buscar_facturas', methods=['POST'])
@login_required
def buscar_facturas_medico():
    # 'profesional' viene como 'M:1' / 'E:2'; compatibilidad con medico_id
    prof = _parsear_profesional_honorario(request.form.get('profesional'))
    if not prof and request.form.get('medico_id'):
        prof = ('medico', int(request.form['medico_id']))
    if not prof or not _profesional_de(*prof):
        flash('Debe indicar un profesional válido.', 'warning')
        return redirect(url_for('pagos_honorarios'))
    profesional_tipo, profesional_id = prof
    # Solo conceptos de honorario pendientes de ese profesional (honorarios_asignados)
    asignados = HonorarioAsignado.query.filter_by(
        profesional_tipo=profesional_tipo, estado='pendiente').all()
    if profesional_tipo == 'enfermera':
        asignados = [a for a in asignados if a.enfermera_id == profesional_id]
    else:
        asignados = [a for a in asignados if a.medico_id == profesional_id]
    facturas_ids = sorted({a.factura_id for a in asignados})
    facturas = Factura.query.filter(Factura.id.in_(facturas_ids))\
        .filter(Factura.estado != 'anulada').all() if facturas_ids else []
    por_factura = {}
    for a in asignados:
        por_factura.setdefault(a.factura_id, []).append(a)

    return render_template('nomina/lista_facturas.html',
                           facturas=facturas,
                           por_factura=por_factura,
                           profesional_tipo=profesional_tipo,
                           profesional_id=profesional_id,
                           profesional=_profesional_de(profesional_tipo, profesional_id))

@app.route('/nomina/pagos_honorarios/<int:factura_id>/generar_pago', methods=['GET', 'POST'])
@login_required
def generar_pago_honorario(factura_id):
    factura = Factura.query.get_or_404(factura_id)
    # 'profesional' = 'M:1'/'E:2' (o legado 'medico:1'); fallback medico_id
    raw_prof = (request.args.get('profesional') or request.form.get('profesional')
                or request.args.get('medico_id') or request.form.get('medico_id'))
    if raw_prof and ':' not in str(raw_prof):
        raw_prof = f'M:{raw_prof}'
    prof = _parsear_profesional_honorario(raw_prof)
    if not prof or not _profesional_de(*prof):
        flash('Debe indicar un profesional válido.', 'warning')
        return redirect(url_for('pagos_honorarios'))
    profesional_tipo, profesional_id = prof
    asignados = _pendientes_honorario(factura_id, profesional_tipo, profesional_id)
    pendiente_total = round(sum(a.subtotal for a in asignados), 2)
    if request.method == 'GET' and not asignados:
        flash('No hay honorarios pendientes de este profesional en la factura.', 'info')

    if request.method == 'POST':
        try:
            monto_pago = float(request.form.get('monto_pago') or pendiente_total)
        except (TypeError, ValueError):
            monto_pago = pendiente_total
        if monto_pago <= 0:
            flash('No hay honorarios pendientes por pagar en esta factura.', 'warning')
            return redirect(url_for('pagos_honorarios'))
        metodo_pago = request.form.get('metodo_pago')
        observaciones = request.form.get('observaciones', '')

        # Crear registro de pago de honorario
        pago = PagoHonorario(
            factura_id=factura.id,
            medico_id=profesional_id if profesional_tipo == 'medico' else None,
            enfermera_id=profesional_id if profesional_tipo == 'enfermera' else None,
            monto_pago=monto_pago,
            metodo_pago=metodo_pago,
            observaciones=observaciones,
            fecha_pago=datetime.utcnow()
        )
        db.session.add(pago)
        db.session.flush()
        # Marcar los honorarios pendientes como pagados
        for a in asignados:
            a.estado = 'pagado'
            a.pago_honorario_id = pago.id
            a.fecha_pago = pago.fecha_pago
        db.session.commit()
        flash('Pago de honorario registrado exitosamente')
        return redirect(url_for('pagos_honorarios'))

    return render_template('nomina/generar_pago.html',
                           factura=factura,
                           asignados=asignados,
                           pendiente_total=pendiente_total,
                           profesional_tipo=profesional_tipo,
                           profesional_id=profesional_id,
                           profesional=_profesional_de(profesional_tipo, profesional_id))

@app.route('/nomina/pagos_honorarios/generar_pagos_multiple', methods=['POST'])
@login_required
def generar_pagos_multiple():
    raw_prof = request.form.get('profesional') or request.form.get('medico_id')
    if raw_prof and ':' not in str(raw_prof):
        raw_prof = f'M:{raw_prof}'
    prof = _parsear_profesional_honorario(raw_prof)
    if not prof or not _profesional_de(*prof):
        flash('Debe indicar un profesional válido.', 'warning')
        return redirect(url_for('pagos_honorarios'))
    profesional_tipo, profesional_id = prof
    facturas_ids = request.form.getlist('facturas[]')
    metodo_pago = request.form.get('metodo_pago')
    observaciones = request.form.get('observaciones', '')

    if not facturas_ids:
        flash('Debe seleccionar al menos una factura', 'warning')
        return redirect(url_for('pagos_honorarios'))

    # Crear pagos solo por los honorarios pendientes de cada factura
    pagos_creados = []
    for factura_id in facturas_ids:
        asignados = _pendientes_honorario(int(factura_id), profesional_tipo, profesional_id)
        if not asignados:
            continue
        monto = round(sum(a.subtotal for a in asignados), 2)
        pago = PagoHonorario(
            factura_id=int(factura_id),
            medico_id=profesional_id if profesional_tipo == 'medico' else None,
            enfermera_id=profesional_id if profesional_tipo == 'enfermera' else None,
            monto_pago=monto,
            metodo_pago=metodo_pago,
            observaciones=observaciones,
            fecha_pago=datetime.utcnow()
        )
        db.session.add(pago)
        db.session.flush()
        for a in asignados:
            a.estado = 'pagado'
            a.pago_honorario_id = pago.id
            a.fecha_pago = pago.fecha_pago
        pagos_creados.append(pago)

    if not pagos_creados:
        db.session.rollback()
        flash('No hay honorarios pendientes en las facturas seleccionadas.', 'warning')
        return redirect(url_for('pagos_honorarios'))

    db.session.commit()

    # Generar reporte del pago
    return render_template('nomina/reporte_pago.html',
                           pagos=pagos_creados,
                           profesional=_profesional_de(profesional_tipo, profesional_id),
                           profesional_tipo=profesional_tipo,
                           metodo_pago=metodo_pago,
                           observaciones=observaciones,
                           total=sum(p.monto_pago for p in pagos_creados))

@app.route('/nomina/pagos_honorarios/historial', methods=['GET', 'POST'])
@login_required
def historial_pagos_honorarios():
    # Obtener parámetros de filtro
    prof = _parsear_profesional_honorario(request.args.get('profesional'))
    if not prof and request.args.get('medico_id'):
        prof = ('medico', int(request.args['medico_id']))
    fecha_inicio = request.args.get('fecha_inicio')
    fecha_fin = request.args.get('fecha_fin')

    # Query base
    query = PagoHonorario.query
    if prof:
        p_tipo, p_id = prof
        if p_tipo == 'enfermera':
            query = query.filter_by(enfermera_id=p_id)
        else:
            query = query.filter_by(medico_id=p_id)

    if fecha_inicio:
        fecha_inicio_dt = datetime.strptime(fecha_inicio, '%Y-%m-%d')
        query = query.filter(PagoHonorario.fecha_pago >= fecha_inicio_dt)
    
    if fecha_fin:
        fecha_fin_dt = datetime.strptime(fecha_fin, '%Y-%m-%d')
        # Agregar un día para incluir toda la fecha final
        fecha_fin_dt = fecha_fin_dt.replace(hour=23, minute=59, second=59)
        query = query.filter(PagoHonorario.fecha_pago <= fecha_fin_dt)
    
    pagos = query.order_by(PagoHonorario.fecha_pago.desc()).all()
    profesionales = _lista_profesionales()

    return render_template('nomina/historial_pagos.html',
                           pagos=pagos,
                           profesionales=profesionales,
                           profesional_filtro=prof,
                           fecha_inicio=fecha_inicio,
                           fecha_fin=fecha_fin)

@app.route('/nomina/pagos_honorarios/recibo/<int:pago_id>')
@login_required
def recibo_pago_honorario(pago_id):
    pago = PagoHonorario.query.get_or_404(pago_id)
    return render_template('nomina/recibo_pago.html', pago=pago)


@app.route('/nomina/honorarios_medicos')
@login_required
def reporte_honorarios_medicos():
    """Reporte administrativo: honorarios asignados vs pagados por profesional."""
    prof = _parsear_profesional_honorario(request.args.get('profesional'))
    if not prof and request.args.get('medico_id'):
        prof = ('medico', int(request.args['medico_id']))
    fecha_inicio = request.args.get('fecha_inicio')
    fecha_fin = request.args.get('fecha_fin')

    query = HonorarioAsignado.query
    if prof:
        p_tipo, p_id = prof
        if p_tipo == 'enfermera':
            query = query.filter_by(profesional_tipo='enfermera', enfermera_id=p_id)
        else:
            query = query.filter_by(profesional_tipo='medico', medico_id=p_id)
    if fecha_inicio:
        query = query.filter(HonorarioAsignado.fecha_registro >= datetime.strptime(fecha_inicio, '%Y-%m-%d'))
    if fecha_fin:
        fin = datetime.strptime(fecha_fin, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
        query = query.filter(HonorarioAsignado.fecha_registro <= fin)
    asignados = query.order_by(HonorarioAsignado.fecha_registro.desc()).all()

    # Resumen por profesional
    resumen = {}
    for a in asignados:
        clave = (a.profesional_tipo or 'medico',
                 a.enfermera_id if (a.profesional_tipo or 'medico') == 'enfermera' else a.medico_id)
        r = resumen.setdefault(clave, {
            'profesional': a.profesional, 'tipo': clave[0], 'asignado': 0.0,
            'pagado': 0.0, 'pendiente': 0.0, 'cantidad': 0})
        r['cantidad'] += 1
        if a.estado == 'pagado':
            r['pagado'] += a.subtotal
        elif a.estado == 'pendiente':
            r['pendiente'] += a.subtotal
        if a.estado != 'anulado':
            r['asignado'] += a.subtotal

    return render_template('nomina/reporte_honorarios.html',
                           asignados=asignados,
                           resumen=sorted(resumen.values(), key=lambda r: -r['pagado']),
                           profesionales=_lista_profesionales(),
                           profesional_filtro=prof,
                           fecha_inicio=fecha_inicio,
                           fecha_fin=fecha_fin)


@app.route('/nomina/rentabilidad_medicos')
@login_required
def rentabilidad_medicos():
    """Rentabilidad por médico: facturación generada vs honorarios asignados/pagados."""
    fecha_inicio = request.args.get('fecha_inicio')
    fecha_fin = request.args.get('fecha_fin')
    desde = datetime.strptime(fecha_inicio, '%Y-%m-%d') if fecha_inicio else None
    hasta = (datetime.strptime(fecha_fin, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
             if fecha_fin else None)

    medicos = Medico.query.order_by(Medico.apellido, Medico.nombre).all()
    datos = []
    for m in medicos:
        # Consultas
        q_cons = Consulta.query.filter_by(medico_id=m.id)
        if desde:
            q_cons = q_cons.filter(Consulta.fecha_consulta >= desde)
        if hasta:
            q_cons = q_cons.filter(Consulta.fecha_consulta <= hasta)
        consultas = q_cons.count()

        # Facturas emitidas por el médico
        q_fac = Factura.query.filter_by(medico_id=m.id).filter(Factura.estado != 'anulada')
        if desde:
            q_fac = q_fac.filter(Factura.fecha_emision >= desde)
        if hasta:
            q_fac = q_fac.filter(Factura.fecha_emision <= hasta)
        facturas = q_fac.all()
        facturado = round(sum(f.total_ajustado for f in facturas), 2)
        cobrado = round(sum(f.monto_pagado for f in facturas), 2)

        # Honorarios asignados (no anulados) / pagados
        q_hon = (HonorarioAsignado.query
                 .filter_by(profesional_tipo='medico', medico_id=m.id)
                 .filter(HonorarioAsignado.estado != 'anulado'))
        q_hon_pag = HonorarioAsignado.query.filter_by(profesional_tipo='medico', medico_id=m.id,
                                                      estado='pagado')
        if desde:
            q_hon = q_hon.filter(HonorarioAsignado.fecha_registro >= desde)
            q_hon_pag = q_hon_pag.filter(HonorarioAsignado.fecha_registro >= desde)
        if hasta:
            q_hon = q_hon.filter(HonorarioAsignado.fecha_registro <= hasta)
            q_hon_pag = q_hon_pag.filter(HonorarioAsignado.fecha_registro <= hasta)
        hon_pagado = round(sum(a.subtotal for a in q_hon_pag.all()), 2)
        hon_asignado = round(sum(a.subtotal for a in q_hon.all()), 2)
        hon_pendiente = round(hon_asignado - hon_pagado, 2)

        datos.append({
            'medico': m, 'consultas': consultas,
            'facturas_count': len(facturas), 'facturado': facturado, 'cobrado': cobrado,
            'hon_asignado': hon_asignado, 'hon_pagado': hon_pagado,
            'hon_pendiente': hon_pendiente,
            'margen': round(facturado - hon_pagado, 2),
        })
    datos.sort(key=lambda d: -d['facturado'])
    totales = {
        'consultas': sum(d['consultas'] for d in datos),
        'facturas': sum(d['facturas_count'] for d in datos),
        'facturado': round(sum(d['facturado'] for d in datos), 2),
        'cobrado': round(sum(d['cobrado'] for d in datos), 2),
        'hon_asignado': round(sum(d['hon_asignado'] for d in datos), 2),
        'hon_pagado': round(sum(d['hon_pagado'] for d in datos), 2),
        'hon_pendiente': round(sum(d['hon_pendiente'] for d in datos), 2),
        'margen': round(sum(d['margen'] for d in datos), 2),
    }
    return render_template('nomina/rentabilidad.html', datos=datos, totales=totales,
                           fecha_inicio=fecha_inicio, fecha_fin=fecha_fin)


# Rutas para Servicios Clínicos
@app.route('/servicios')
@login_required
def servicios():
    servicios_list = ServicioClinico.query.all()
    return render_template('servicios/index.html', servicios=servicios_list)

@app.route('/servicios/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_servicio():
    if request.method == 'POST':
        servicio = ServicioClinico(
            codigo=request.form['codigo'],
            nombre=request.form['nombre'],
            descripcion=request.form['descripcion'],
            precio=float(request.form['precio']),
            categoria=request.form['categoria']
        )
        db.session.add(servicio)
        db.session.commit()
        flash('Servicio registrado exitosamente')
        return redirect(url_for('servicios'))
    
    return render_template('servicios/nuevo.html')

@app.route('/servicios/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_servicio(id):
    servicio = ServicioClinico.query.get_or_404(id)
    if request.method == 'POST':
        servicio.codigo = request.form['codigo']
        servicio.nombre = request.form['nombre']
        servicio.descripcion = request.form['descripcion']
        servicio.precio = float(request.form['precio'])
        servicio.categoria = request.form['categoria']
        db.session.commit()
        flash('Servicio actualizado exitosamente')
        return redirect(url_for('servicios'))
    return render_template('servicios/editar.html', servicio=servicio)

@app.route('/servicios/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_servicio(id):
    servicio = ServicioClinico.query.get_or_404(id)
    db.session.delete(servicio)
    db.session.commit()
    flash('Servicio eliminado exitosamente')
    return redirect(url_for('servicios'))

# ==================== PAQUETES DE SERVICIOS ====================
@app.route('/paquetes')
@login_required
def paquetes():
    lista = PaqueteServicio.query.order_by(PaqueteServicio.nombre).all()
    return render_template('paquetes/index.html', paquetes=lista)


def _guardar_paquete(paquete, form):
    """Persiste un PaqueteServicio con sus ítems desde el formulario."""
    paquete.nombre = (form.get('nombre') or '').strip()
    paquete.descripcion = (form.get('descripcion') or '').strip() or None
    paquete.precio = float(form.get('precio') or 0)
    paquete.activo = bool(form.get('activo'))
    # Ítems dinámicos: descripcion[], cantidad[], precio_unitario[]
    if paquete.id:
        PaqueteItem.query.filter_by(paquete_id=paquete.id).delete()
    descs = form.getlist('item_descripcion[]')
    cans = form.getlist('item_cantidad[]')
    precs = form.getlist('item_precio[]')
    for i, d in enumerate(descs):
        if not (d or '').strip():
            continue
        cant = float(cans[i]) if i < len(cans) and cans[i] else 1.0
        precio = float(precs[i]) if i < len(precs) and precs[i] else 0.0
        paquete.items.append(PaqueteItem(descripcion=d.strip(),
                                         cantidad=cant, precio_unitario=precio))


@app.route('/paquetes/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_paquete():
    if request.method == 'POST':
        paquete = PaqueteServicio()
        _guardar_paquete(paquete, request.form)
        db.session.add(paquete)
        db.session.commit()
        flash(f'Paquete "{paquete.nombre}" creado exitosamente.')
        return redirect(url_for('paquetes'))
    servicios = ServicioClinico.query.order_by(ServicioClinico.nombre).all()
    return render_template('paquetes/form.html', paquete=None, servicios=servicios)


@app.route('/paquetes/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_paquete(id):
    paquete = PaqueteServicio.query.get_or_404(id)
    if request.method == 'POST':
        _guardar_paquete(paquete, request.form)
        db.session.commit()
        flash(f'Paquete "{paquete.nombre}" actualizado exitosamente.')
        return redirect(url_for('paquetes'))
    servicios = ServicioClinico.query.order_by(ServicioClinico.nombre).all()
    return render_template('paquetes/form.html', paquete=paquete, servicios=servicios)


@app.route('/paquetes/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_paquete(id):
    paquete = PaqueteServicio.query.get_or_404(id)
    db.session.delete(paquete)
    db.session.commit()
    flash('Paquete eliminado exitosamente.')
    return redirect(url_for('paquetes'))


@app.route('/paquetes/<int:id>/facturar')
@login_required
def facturar_paquete(id):
    """Abre el formulario de nueva factura con los ítems del paquete precargados."""
    paquete = PaqueteServicio.query.get_or_404(id)
    if not paquete.items:
        flash('El paquete no tiene ítems.', 'warning')
        return redirect(url_for('paquetes'))
    return redirect(url_for('nueva_factura', paquete_id=paquete.id))

# Rutas para Enfermeras
@app.route('/enfermeras')
@login_required
def enfermeras():
    enfermeras_list = Enfermera.query.all()
    return render_template('enfermeras/index.html', enfermeras=enfermeras_list)

@app.route('/enfermeras/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_enfermera():
    if request.method == 'POST':
        especialidad = request.form.get('especialidad', '')
        if especialidad == 'Otra':
            especialidad = request.form.get('otra_especialidad', '') or 'Otra'
        enfermera = Enfermera(
            rif=request.form.get('rif', '').strip(),
            nombre=request.form.get('nombre', '').strip(),
            apellido=request.form.get('apellido', '').strip(),
            especialidad=especialidad,
            telefono=request.form.get('telefono', '').strip(),
            email=request.form.get('email', '').strip(),
            horario=request.form.get('horario', '').strip()
        )
        if not enfermera.rif or not enfermera.nombre or not enfermera.apellido:
            flash('RIF, nombre y apellido son obligatorios.', 'danger')
            return redirect(url_for('nueva_enfermera'))
        if Enfermera.query.filter_by(rif=enfermera.rif).first():
            flash(f'Ya existe una enfermera con el RIF {enfermera.rif}.', 'danger')
            return redirect(url_for('nueva_enfermera'))
        db.session.add(enfermera)
        db.session.commit()
        flash('Enfermera registrada exitosamente')
        return redirect(url_for('enfermeras'))
    
    return render_template('enfermeras/nuevo.html')

@app.route('/enfermeras/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_enfermera(id):
    enfermera = Enfermera.query.get_or_404(id)
    if request.method == 'POST':
        especialidad = request.form.get('especialidad', '')
        if especialidad == 'Otra':
            especialidad = request.form.get('otra_especialidad', '') or 'Otra'
        enfermera.rif = request.form.get('rif', '').strip()
        enfermera.nombre = request.form.get('nombre', '').strip()
        enfermera.apellido = request.form.get('apellido', '').strip()
        enfermera.especialidad = especialidad
        enfermera.telefono = request.form.get('telefono', '').strip()
        enfermera.email = request.form.get('email', '').strip()
        enfermera.horario = request.form.get('horario', '').strip()
        db.session.commit()
        flash('Enfermera actualizada exitosamente')
        return redirect(url_for('enfermeras'))
    return render_template('enfermeras/editar.html', enfermera=enfermera)

@app.route('/enfermeras/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_enfermera(id):
    enfermera = Enfermera.query.get_or_404(id)
    refs = []
    if Hospitalizacion.query.filter_by(enfermera_id=id).first():
        refs.append('hospitalizaciones')
    if Cirugia.query.filter_by(enfermera_id=id).first():
        refs.append('cirugías')
    if Tratamiento.query.filter_by(enfermera_id=id).first():
        refs.append('tratamientos')
    if refs:
        flash(f'No se puede eliminar: la enfermera está asociada a {", ".join(refs)}.', 'danger')
        return redirect(url_for('enfermeras'))
    db.session.delete(enfermera)
    db.session.commit()
    flash('Enfermera eliminada exitosamente')
    return redirect(url_for('enfermeras'))

@app.route('/enfermeras/<int:id>')
@login_required
def ver_enfermera(id):
    enfermera = Enfermera.query.get_or_404(id)
    # Obtener tratamientos asignados a esta enfermera
    tratamientos = Tratamiento.query.filter_by(enfermera_id=id).all()
    return jsonify({
        'id': enfermera.id,
        'rif': enfermera.rif,
        'nombre': enfermera.nombre,
        'apellido': enfermera.apellido,
        'especialidad': enfermera.especialidad,
        'telefono': enfermera.telefono,
        'email': enfermera.email,
        'horario': enfermera.horario,
        'tratamientos_asignados': [{
            'id': t.id,
            'paciente': f"{t.paciente.nombre} {t.paciente.apellido}",
            'fecha_inicio': t.fecha_inicio.strftime('%d/%m/%Y') if t.fecha_inicio else None,
            'estado': t.estado
        } for t in tratamientos]
    })

# Rutas para Historias Médicas
@app.route('/historias')
@login_required
def historias():
    return render_template('historias/index.html')

# Rutas para Consultas
@app.route('/consultas')
@login_required
def consultas():
    consultas_list = Consulta.query.all()
    return render_template('consultas/index.html', consultas=consultas_list)

@app.route('/consultas/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_consulta():
    if request.method == 'POST':
        paciente_id = int(request.form['paciente_id'])
        # Tipo de consulta y tarifa (precio en USD resuelto en servidor)
        tipo_consulta = request.form.get('tipo_consulta') or None
        tarifa_id = int(request.form['tarifa_id']) if request.form.get('tarifa_id') else None
        medico_id_final = int(request.form['medico_id'])
        # Si el usuario logueado es médico, se fuerza su ficha y su tarifa asignada
        # por administración (no puede elegir otro médico ni otra tarifa)
        if getattr(current_user, 'rol', None) == 'medico' and getattr(current_user, 'medico_asignado', None):
            _med = current_user.medico_asignado
            medico_id_final = _med.id
            if _med.tarifa_consulta_id:
                tarifa_id = _med.tarifa_consulta_id
        precio_consulta = None
        if tarifa_id:
            tarifa = TarifaServicio.query.get(tarifa_id)
            if tarifa:
                tipo_consulta = tarifa.categoria
                pac = Paciente.query.get(paciente_id)
                precio_consulta = _precio_tarifa_para_paciente(tarifa, pac)
        # Crear la consulta
        consulta = Consulta(
            paciente_id=paciente_id,
            medico_id=medico_id_final,
            motivo=request.form['motivo'],
            tipo_consulta=tipo_consulta,
            tarifa_id=tarifa_id,
            precio_consulta=precio_consulta,
            examenes_realizados=request.form.get('examenes_realizados', ''),
            tratamiento_aplicado=request.form.get('tratamiento_aplicado', ''),
            observaciones=request.form['observaciones'],
            ordenes_medicas=request.form['ordenes_medicas'],
            evaluacion_medica=request.form.get('evaluacion_medica') or None
        )
        db.session.add(consulta)
        db.session.flush()  # Para obtener el ID de la consulta

        # Procesar tratamientos si existen
        tratamientos_data = request.form.getlist('tratamientos[]')
        for tratamiento_data in tratamientos_data:
            if tratamiento_data.strip():
                try:
                    import json
                    tratamiento_info = json.loads(tratamiento_data)
                    tratamiento = Tratamiento(
                        paciente_id=int(tratamiento_info['paciente_id']),
                        medico_id=int(tratamiento_info['medico_id']),
                        enfermera_id=1,  # ID por defecto, se puede modificar después
                        emergencia_id=None,  # No asociado a emergencia en este contexto
                        fecha_inicio=datetime.utcnow(),
                        medicamentos_suministrados=json.dumps(tratamiento_info['medicamentos'], ensure_ascii=False),
                        instrumentos_utilizados='',
                        estado='activo',
                        observaciones=tratamiento_info.get('observaciones', '')
                    )
                    db.session.add(tratamiento)
                except Exception as e:
                    print(f"Error procesando tratamiento: {e}")
                    continue

        db.session.commit()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(success=True, consulta_id=consulta.id)
        flash('Consulta registrada exitosamente')
        return redirect(url_for('consultas'))
    
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    medicamentos_list = Medicamento.query.all()
    # Crear diccionario para JS
    pacientes_dict = {str(p.id): {"email": p.email, "nombre": f"{p.nombre} {p.apellido}"} for p in pacientes_list} if pacientes_list else {}
    # Si el usuario es médico, su ficha y tarifa quedan fijadas por administración
    medico_fijo = None
    tarifa_fija = None
    if getattr(current_user, 'rol', None) == 'medico' and getattr(current_user, 'medico_asignado', None):
        medico_fijo = current_user.medico_asignado
        if medico_fijo.tarifa_consulta_id:
            tarifa_fija = TarifaServicio.query.get(medico_fijo.tarifa_consulta_id)
    return render_template('consultas/nuevo.html',
                         pacientes=pacientes_list,
                         medicos=medicos_list,
                         medicamentos=medicamentos_list,
                         pacientes_dict=pacientes_dict,
                         medico_fijo=medico_fijo,
                         tarifa_fija=tarifa_fija)

@app.route('/consultas/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_consulta(id):
    consulta = Consulta.query.get_or_404(id)
    if request.method == 'POST':
        consulta.paciente_id = int(request.form['paciente_id'])
        consulta.medico_id = int(request.form['medico_id'])
        consulta.motivo = request.form['motivo']
        consulta.examenes_realizados = request.form.get('examenes_realizados', '')
        consulta.tratamiento_aplicado = request.form.get('tratamiento_aplicado', '')
        consulta.observaciones = request.form['observaciones']
        consulta.ordenes_medicas = request.form.get('ordenes_medicas', '')
        if 'evaluacion_medica' in request.form:
            consulta.evaluacion_medica = request.form.get('evaluacion_medica') or None
        # Actualizar tipo/tarifa/precio si vienen en el formulario
        if 'tipo_consulta' in request.form:
            consulta.tipo_consulta = request.form.get('tipo_consulta') or None
            tarifa_id = int(request.form['tarifa_id']) if request.form.get('tarifa_id') else None
            consulta.tarifa_id = tarifa_id
            precio_consulta = None
            if tarifa_id:
                tarifa = TarifaServicio.query.get(tarifa_id)
                if tarifa:
                    pac = Paciente.query.get(consulta.paciente_id)
                    precio_consulta = _precio_tarifa_para_paciente(tarifa, pac)
            consulta.precio_consulta = precio_consulta
        db.session.commit()
        flash('Consulta actualizada exitosamente')
        return redirect(url_for('consultas'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    return render_template('consultas/editar.html', consulta=consulta, pacientes=pacientes_list, medicos=medicos_list)

@app.route('/consultas/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_consulta(id):
    consulta = Consulta.query.get_or_404(id)
    db.session.delete(consulta)
    db.session.commit()
    flash('Consulta eliminada correctamente')
    return redirect(url_for('consultas'))

@app.route('/consultas/<int:id>')
@login_required
def ver_consulta(id):
    consulta = Consulta.query.get_or_404(id)
    
    # Buscar exámenes relacionados (por ahora solo los que coinciden con paciente y médico)
    examenes = Examen.query.filter_by(
        paciente_id=consulta.paciente_id,
        medico_solicitante_id=consulta.medico_id
    ).all()
    
    # Buscar tratamientos relacionados (por ahora solo los que coinciden con paciente y médico)
    tratamientos = Tratamiento.query.filter_by(
        paciente_id=consulta.paciente_id,
        medico_id=consulta.medico_id
    ).all()
    
    # Preparar datos para JSON
    consulta_data = {
        'id': consulta.id,
        'paciente': {
            'id': consulta.paciente.id,
            'nombre': consulta.paciente.nombre,
            'apellido': consulta.paciente.apellido,
            'dni': consulta.paciente.dni,
            'telefono': consulta.paciente.telefono,
            'email': consulta.paciente.email,
            'direccion': consulta.paciente.direccion,
            'fecha_nacimiento': consulta.paciente.fecha_nacimiento.strftime('%d/%m/%Y') if consulta.paciente.fecha_nacimiento else None
        },
        'medico': {
            'id': consulta.medico.id,
            'nombre': consulta.medico.nombre,
            'apellido': consulta.medico.apellido,
            'especialidad': consulta.medico.especialidad,
            'telefono': consulta.medico.telefono,
            'email': consulta.medico.email
        },
        'fecha_consulta': consulta.fecha_consulta.strftime('%d/%m/%Y %H:%M'),
        'motivo': consulta.motivo,
        'examenes_realizados': consulta.examenes_realizados,
        'tratamiento_aplicado': consulta.tratamiento_aplicado,
        'observaciones': consulta.observaciones,
        'ordenes_medicas': consulta.ordenes_medicas,
        'evaluacion_medica': consulta.evaluacion_medica,
        'examenes': [
            {
                'id': ex.id,
                'tipo_examen': ex.tipo_examen,
                'valores_resultados': ex.valores_resultados,
                'estado': ex.estado,
                'fecha_solicitud': ex.fecha_solicitud.strftime('%d/%m/%Y') if ex.fecha_solicitud else None,
                'fecha_realizacion': ex.fecha_realizacion.strftime('%d/%m/%Y') if ex.fecha_realizacion else None,
                'observaciones': ex.observaciones
            } for ex in examenes
        ],
        'tratamientos': [
            {
                'id': tr.id,
                'fecha_inicio': tr.fecha_inicio.strftime('%d/%m/%Y') if tr.fecha_inicio else None,
                'fecha_fin': tr.fecha_fin.strftime('%d/%m/%Y') if tr.fecha_fin else None,
                'medicamentos_suministrados': tr.medicamentos_suministrados,
                'instrumentos_utilizados': tr.instrumentos_utilizados,
                'estado': tr.estado,
                'observaciones': tr.observaciones
            } for tr in tratamientos
        ]
    }
    
    # Debug: imprimir en consola para ver qué datos se están enviando
    print("=== DEBUG: Datos de consulta ===")
    print(f"Exámenes realizados (texto): {consulta.examenes_realizados}")
    print(f"Tratamiento aplicado (texto): {consulta.tratamiento_aplicado}")
    print(f"Exámenes encontrados: {len(examenes)}")
    print(f"Tratamientos encontrados: {len(tratamientos)}")
    
    return jsonify(consulta_data)

@app.route('/hospitalizaciones/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_hospitalizacion(id):
    """Alta de hospitalización: marca como completada, registra egreso y libera la cama."""
    hospitalizacion = Hospitalizacion.query.get_or_404(id)
    if hospitalizacion.estado == 'activa':
        hospitalizacion.estado = 'completada'
        hospitalizacion.fecha_egreso = datetime.utcnow()
        if hospitalizacion.cama_id:
            cama = Cama.query.get(hospitalizacion.cama_id)
            if cama:
                cama.ocupada = False
                cama.paciente_id = None
                cama.fecha_ocupacion = None
        db.session.commit()
        flash('Paciente dado de alta. La cama fue liberada.', 'success')
    else:
        flash('La hospitalización ya no está activa.', 'warning')
    return redirect(url_for('hospitalizaciones'))


@app.route('/emergencias/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_emergencia():
    if request.method == 'POST':
        emergencia = Emergencia(
            paciente_id=int(request.form['paciente_id']),
            medico_id=int(request.form['medico_id']),
            motivo=request.form['motivo'],
            medicamentos_aplicados=request.form.get('medicamentos_aplicados', ''),
            instrumentos_aplicados=request.form.get('instrumentos_aplicados', ''),
            tiempo_observacion=request.form.get('tiempo_observacion', ''),
            tratamiento_aplicado=request.form.get('tratamiento_aplicado') == 'on',
            observaciones=request.form.get('observaciones', ''),
            datos_adicionales=request.form.get('datos_adicionales', '') or None
        )
        db.session.add(emergencia)
        db.session.flush()  # Para obtener el ID de la emergencia
        
        # Procesar medicamentos seleccionados (checkboxes)
        medicamentos_seleccionados_str = request.form.get('medicamentos_seleccionados', '')
        medicamentos_data = []
        if medicamentos_seleccionados_str:
            try:
                medicamentos_data = json.loads(medicamentos_seleccionados_str)
            except:
                pass
        
        # Procesar insumos seleccionados (checkboxes)
        insumos_seleccionados_str = request.form.get('insumos_seleccionados', '')
        insumos_data = []
        if insumos_seleccionados_str:
            try:
                insumos_data = json.loads(insumos_seleccionados_str)
            except:
                pass
        
        # Actualizar medicamentos_aplicados con los datos seleccionados
        if medicamentos_data:
            emergencia.medicamentos_aplicados = json.dumps(medicamentos_data, ensure_ascii=False)
            
            # Crear cargo por cada medicamento aplicado
            for med in medicamentos_data:
                medicamento = Medicamento.query.get(int(med['id']))
                if medicamento and medicamento.precio_unitario:
                    _crear_cargo(
                        paciente_id=emergencia.paciente_id,
                        concepto=f'Medicamento: {medicamento.nombre} - Emergencia #{emergencia.id}',
                        busqueda_servicio='medicamento',
                        cantidad=int(med.get('cantidad') or 1),
                        monto_manual=medicamento.precio_unitario,
                        emergencia_id=emergencia.id
                    )
        
        # Actualizar instrumentos_aplicados con los datos seleccionados
        if insumos_data:
            emergencia.instrumentos_aplicados = json.dumps(insumos_data, ensure_ascii=False)
            
            # Crear cargo por cada insumo utilizado
            for ins in insumos_data:
                insumo = Insumo.query.get(int(ins['id']))
                if insumo and insumo.precio_unitario:
                    _crear_cargo(
                        paciente_id=emergencia.paciente_id,
                        concepto=f'Insumo: {insumo.nombre} - Emergencia #{emergencia.id}',
                        busqueda_servicio='insumo',
                        cantidad=int(ins.get('cantidad') or 1),
                        monto_manual=insumo.precio_unitario,
                        emergencia_id=emergencia.id
                    )
        
        # Crear cargo automático por atención de emergencia
        _crear_cargo(
            paciente_id=emergencia.paciente_id,
            concepto=f'Atención de Emergencia #{emergencia.id} - {emergencia.motivo}',
            busqueda_servicio='emergencia',
            emergencia_id=emergencia.id
        )
        
        db.session.commit()
        flash('Emergencia registrada exitosamente con cargo generado')
        return redirect(url_for('buscar_emergencias'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    medicamentos_list = Medicamento.query.all()
    insumos_list = Insumo.query.all()
    return render_template('emergencias/nuevo.html', pacientes=pacientes_list, medicos=medicos_list, medicamentos=medicamentos_list, insumos=insumos_list)

@app.route('/emergencias/<int:id>')
@login_required
def ver_emergencia(id):
    emergencia = Emergencia.query.get_or_404(id)
    # Obtener datos relacionados
    tratamiento = None
    cirugia = None
    hospitalizacion = None
    
    if emergencia.tratamiento_id:
        tratamiento = Tratamiento.query.get(emergencia.tratamiento_id)
    if emergencia.cirugia_id:
        cirugia = Cirugia.query.get(emergencia.cirugia_id)
    if emergencia.hospitalizacion_id:
        hospitalizacion = Hospitalizacion.query.get(emergencia.hospitalizacion_id)
    
    return render_template('emergencias/ver.html', emergencia=emergencia,
                           tratamiento=tratamiento, cirugia=cirugia,
                           hospitalizacion=hospitalizacion)

def _json_lista_emergencia(texto):
    """Parsea medicamentos_aplicados/instrumentos_aplicados (JSON) a lista."""
    if not texto:
        return []
    try:
        data = json.loads(texto)
        return data if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []


def _sincronizar_cargos_emergencia(emergencia, medicamentos_data, insumos_data):
    """Recrea los cargos pendientes generados por la emergencia (atención,
    medicamentos e insumos) según la selección actual del formulario.
    Los ya facturados se conservan."""
    tag = f'Emergencia #{emergencia.id}'
    viejos = (CuentaPorCobrar.query
              .filter(CuentaPorCobrar.emergencia_id == emergencia.id,
                      CuentaPorCobrar.factura_id.is_(None),
                      CuentaPorCobrar.estado == 'pendiente',
                      db.or_(
                          CuentaPorCobrar.concepto.ilike(f'Medicamento: %- {tag}'),
                          CuentaPorCobrar.concepto.ilike(f'Insumo: %- {tag}'),
                          CuentaPorCobrar.concepto.ilike(f'Atenci_n de {tag}%')))
              .all())
    for c in viejos:
        db.session.delete(c)

    for med in medicamentos_data:
        medicamento = Medicamento.query.get(int(med.get('id') or 0))
        if medicamento and medicamento.precio_unitario:
            _crear_cargo(
                paciente_id=emergencia.paciente_id,
                concepto=f'Medicamento: {medicamento.nombre} - {tag}',
                busqueda_servicio='medicamento',
                cantidad=int(med.get('cantidad') or 1),
                monto_manual=medicamento.precio_unitario,
                emergencia_id=emergencia.id)

    for ins in insumos_data:
        insumo = Insumo.query.get(int(ins.get('id') or 0))
        if insumo and insumo.precio_unitario:
            _crear_cargo(
                paciente_id=emergencia.paciente_id,
                concepto=f'Insumo: {insumo.nombre} - {tag}',
                busqueda_servicio='insumo',
                cantidad=int(ins.get('cantidad') or 1),
                monto_manual=insumo.precio_unitario,
                emergencia_id=emergencia.id)

    _crear_cargo(
        paciente_id=emergencia.paciente_id,
        concepto=f'Atención de Emergencia #{emergencia.id} - {emergencia.motivo}',
        busqueda_servicio='emergencia',
        emergencia_id=emergencia.id)


@app.route('/emergencias/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_emergencia(id):
    emergencia = Emergencia.query.get_or_404(id)

    if request.method == 'POST':
        try:
            medicamentos_data = json.loads(request.form.get('medicamentos_seleccionados') or '[]')
        except (ValueError, TypeError):
            medicamentos_data = []
        try:
            insumos_data = json.loads(request.form.get('insumos_seleccionados') or '[]')
        except (ValueError, TypeError):
            insumos_data = []

        emergencia.paciente_id = int(request.form['paciente_id'])
        emergencia.medico_id = int(request.form['medico_id'])
        emergencia.motivo = request.form['motivo']
        emergencia.medicamentos_aplicados = (json.dumps(medicamentos_data, ensure_ascii=False)
                                             if medicamentos_data else '')
        emergencia.instrumentos_aplicados = (json.dumps(insumos_data, ensure_ascii=False)
                                             if insumos_data else '')
        emergencia.tiempo_observacion = request.form.get('tiempo_observacion', '')
        emergencia.tratamiento_aplicado = request.form.get('tratamiento_aplicado') == 'on'
        emergencia.observaciones = request.form.get('observaciones', '')
        emergencia.datos_adicionales = request.form.get('datos_adicionales', '') or None

        _sincronizar_cargos_emergencia(emergencia, medicamentos_data, insumos_data)
        db.session.commit()
        flash('Emergencia actualizada exitosamente')
        return redirect(url_for('ver_emergencia', id=emergencia.id))

    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    medicamentos_list = Medicamento.query.all()
    insumos_list = Insumo.query.all()
    meds_sel = _json_lista_emergencia(emergencia.medicamentos_aplicados)
    ins_sel = _json_lista_emergencia(emergencia.instrumentos_aplicados)
    try:
        datos = json.loads(emergencia.datos_adicionales or '{}')
        if not isinstance(datos, dict):
            datos = {}
    except (ValueError, TypeError):
        datos = {}
    med_det = {str(m.get('id')): m for m in meds_sel if isinstance(m, dict)}
    ins_det = {str(i.get('id')): i for i in ins_sel if isinstance(i, dict)}
    return render_template('emergencias/nuevo.html', emergencia=emergencia,
                           pacientes=pacientes_list, medicos=medicos_list,
                           medicamentos=medicamentos_list, insumos=insumos_list,
                           med_det=med_det, ins_det=ins_det, datos=datos)

@app.route('/emergencias/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_emergencia(id):
    emergencia = Emergencia.query.get_or_404(id)
    
    try:
        # Liberar cama si está hospitalizado
        if emergencia.hospitalizacion_id:
            hosp = Hospitalizacion.query.get(emergencia.hospitalizacion_id)
            if hosp and hosp.cama_id:
                cama = Cama.query.get(hosp.cama_id)
                if cama:
                    cama.ocupada = False
                    cama.paciente_id = None
                    cama.fecha_ocupacion = None
            # Eliminar hospitalización asociada
            if hosp:
                db.session.delete(hosp)
        
        # Eliminar cirugía asociada si existe
        if emergencia.cirugia_id:
            cirugia = Cirugia.query.get(emergencia.cirugia_id)
            if cirugia:
                db.session.delete(cirugia)
        
        # Eliminar cargos pendientes sin factura
        cargos = CuentaPorCobrar.query.filter(
            CuentaPorCobrar.paciente_id == emergencia.paciente_id,
            CuentaPorCobrar.factura_id.is_(None)
        ).all()
        for cargo in cargos:
            db.session.delete(cargo)
        
        # Finalmente eliminar la emergencia
        db.session.delete(emergencia)
        db.session.commit()
        flash('Emergencia eliminada exitosamente junto con sus relaciones')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar emergencia: {e}', 'danger')
    
    return redirect(url_for('buscar_emergencias'))

@app.route('/emergencias/<int:id>/vincular', methods=['POST'])
@login_required
def vincular_emergencia(id):
    """Vincular emergencia con tratamiento, cirugía u hospitalización"""
    emergencia = Emergencia.query.get_or_404(id)
    data = request.get_json()
    
    try:
        if data.get('tipo') == 'tratamiento':
            # Crear nuevo tratamiento
            tratamiento = Tratamiento(
                paciente_id=emergencia.paciente_id,
                medico_id=emergencia.medico_id,
                enfermera_id=int(data.get('enfermera_id', 1)),
                emergencia_id=emergencia.id,  # Vincular tratamiento a emergencia
                fecha_inicio=datetime.utcnow(),
                medicamentos_suministrados=emergencia.medicamentos_aplicados or '',
                instrumentos_utilizados=emergencia.instrumentos_aplicados or '',
                estado='activo',
                observaciones=f'Tratamiento derivado de emergencia #{emergencia.id}'
            )
            db.session.add(tratamiento)
            db.session.flush()
            emergencia.tratamiento_id = tratamiento.id
            
        elif data.get('tipo') == 'cirugia':
            # Crear nueva cirugía
            cirugia = Cirugia(
                paciente_id=emergencia.paciente_id,
                medico_id=emergencia.medico_id,
                enfermera_id=int(data.get('enfermera_id', 1)),
                emergencia_id=emergencia.id,  # Vincular cirugía a emergencia
                fecha_cirugia=datetime.utcnow(),
                tipo_cirugia=data.get('tipo_cirugia', 'Emergencia'),
                duracion_horas=float(data.get('duracion_horas', 1)),
                cantidad_medicos=1,
                observaciones=f'Cirugía derivada de emergencia #{emergencia.id}'
            )
            db.session.add(cirugia)
            db.session.flush()
            emergencia.cirugia_id = cirugia.id
            
        elif data.get('tipo') == 'hospitalizacion':
            # Crear nueva hospitalización
            hospitalizacion = Hospitalizacion(
                paciente_id=emergencia.paciente_id,
                medico_id=emergencia.medico_id,
                enfermera_id=int(data.get('enfermera_id', 1)),
                fecha_ingreso=datetime.utcnow(),
                dias_hospitalizado=int(data.get('dias_hospitalizado', 1)),
                observaciones=f'Hospitalización derivada de emergencia #{emergencia.id}',
                sintomas_ingreso='',
                condiciones_especiales=''
            )
            db.session.add(hospitalizacion)
            db.session.flush()
            emergencia.hospitalizacion_id = hospitalizacion.id
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Vinculación exitosa'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# ==================== FLUJO EN CASCADA: EMERGENCIA -> HOSPITALIZACIÓN -> QUIRÓFANO -> CUARTO -> FACTURA ====================

def _precio_servicio(busqueda):
    """Busca el precio de un ServicioClinico por categoría o nombre."""
    srv = ServicioClinico.query.filter(ServicioClinico.categoria.ilike(f'%{busqueda}%')).first()
    if not srv:
        srv = ServicioClinico.query.filter(ServicioClinico.nombre.ilike(f'%{busqueda}%')).first()
    return srv.precio if srv else 0.0

def _crear_cargo(paciente_id, concepto, busqueda_servicio, cantidad=1, monto_manual=None, emergencia_id=None,
                 honorario_tipo=None, honorario_profesional_id=None):
    """Crea una cuenta por cobrar (cargo) por un procedimiento del flujo."""
    if monto_manual is not None:
        monto = round(float(monto_manual) * (cantidad or 1), 2)
    else:
        monto = round(_precio_servicio(busqueda_servicio) * cantidad, 2)
    cargo = CuentaPorCobrar(
        paciente_id=paciente_id,
        emergencia_id=emergencia_id,  # Vincular cargo a emergencia
        concepto=concepto,
        monto_total=monto,
        monto_pendiente=monto,
        estado='pendiente',
        honorario_tipo=honorario_tipo,
        honorario_profesional_id=honorario_profesional_id
    )
    db.session.add(cargo)
    return cargo

def _cargos_pendientes(paciente_id, emergencia_id=None):
    """Cuentas por cobrar activas no facturadas del paciente (opcionalmente filtradas por emergencia)."""
    query = CuentaPorCobrar.query.filter(
        CuentaPorCobrar.paciente_id == paciente_id,
        CuentaPorCobrar.factura_id.is_(None),
        CuentaPorCobrar.estado == 'pendiente'
    )
    if emergencia_id:
        query = query.filter(CuentaPorCobrar.emergencia_id == emergencia_id)
    return query.all()

def _asignar_cama_disponible(paciente_id):
    """Asigna automáticamente la primera cama libre a un paciente."""
    cama = Cama.query.filter_by(ocupada=False).order_by(Cama.id.asc()).first()
    if cama:
        cama.ocupada = True
        cama.paciente_id = paciente_id
        cama.fecha_ocupacion = datetime.utcnow()
    return cama

@app.route('/emergencias/<int:id>/hospitalizar', methods=['POST'])
@login_required
def hospitalizar_emergencia(id):
    """Cascada paso 1: la emergencia pasa al módulo de hospitalización."""
    emergencia = Emergencia.query.get_or_404(id)
    if emergencia.estado in ('dado_de_alta',):
        flash('La emergencia ya fue cerrada.', 'warning')
        return redirect(url_for('buscar_emergencias'))

    try:
        if emergencia.hospitalizacion_id:
            hosp = Hospitalizacion.query.get(emergencia.hospitalizacion_id)
            if hosp:
                hosp.estado = 'activa'
                hosp.fecha_egreso = None
            emergencia.estado = 'hospitalizado'
            emergencia.fecha_hospitalizacion = datetime.utcnow()
            db.session.commit()
            flash('Paciente regresado a hospitalización (proveniente de quirófano).', 'success')
            return redirect(url_for('hospitalizaciones'))

        dias_raw = request.form.get('dias_hospitalizado', '1').strip()
        dias = int(dias_raw) if dias_raw else 1
        enf_raw = request.form.get('enfermera_id', '').strip()
        enfermera_id = int(enf_raw) if enf_raw else None
        cama_id = request.form.get('cama_id', '').strip()
        observaciones = request.form.get('observaciones', '')
        sintomas_ingreso = request.form.get('sintomas_ingreso', '')
        condiciones_especiales = request.form.get('condiciones_especiales', '')

        hospitalizacion = Hospitalizacion(
            paciente_id=emergencia.paciente_id,
            medico_id=emergencia.medico_id,
            enfermera_id=enfermera_id if enfermera_id else 1,
            fecha_ingreso=datetime.utcnow(),
            dias_hospitalizado=dias,
            observaciones=observaciones or f'Hospitalización derivada de emergencia #{emergencia.id}',
            sintomas_ingreso=sintomas_ingreso,
            condiciones_especiales=condiciones_especiales,
            estado='activa',
            emergencia_id=emergencia.id
        )
        db.session.add(hospitalizacion)
        db.session.flush()

        # Asignación manual de cama
        if cama_id:
            cama = Cama.query.get(int(cama_id))
            if cama and not cama.ocupada:
                cama.ocupada = True
                cama.paciente_id = emergencia.paciente_id
                cama.fecha_ocupacion = datetime.utcnow()
                hospitalizacion.cama_id = cama.id
            else:
                flash('La cama seleccionada no está disponible.', 'warning')
        else:
            flash('No se seleccionó ninguna cama. Se puede asignar después.', 'info')

        _crear_cargo(emergencia.paciente_id,
                     f'Hospitalización ({dias} día(s)) - Emergencia #{emergencia.id}',
                     'hospitalizacion', cantidad=dias, emergencia_id=emergencia.id)

        emergencia.hospitalizacion_id = hospitalizacion.id
        emergencia.estado = 'hospitalizado'
        emergencia.fecha_hospitalizacion = datetime.utcnow()
        db.session.commit()
        flash(f'Paciente hospitalizado correctamente y cargo registrado.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al hospitalizar: {e}', 'danger')
    return redirect(url_for('hospitalizaciones'))

@app.route('/emergencias/<int:id>/quirofano', methods=['POST'])
@login_required
def quirofano_emergencia(id):
    """Cascada paso 2: la emergencia pasa a quirófano (crea la cirugía automáticamente)."""
    emergencia = Emergencia.query.get_or_404(id)
    if emergencia.estado in ('dado_de_alta', 'en_quirofano'):
        flash('Transición no válida para el estado actual.', 'warning')
        return redirect(url_for('buscar_emergencias'))

    try:
        tipo_cirugia = request.form.get('tipo_cirugia', 'Emergencia')
        dur_raw = request.form.get('duracion_horas', '1').strip()
        duracion = float(dur_raw) if dur_raw else 1
        enf_raw = request.form.get('enfermera_id', '').strip()
        enfermera_id = int(enf_raw) if enf_raw else None
        cama_id = request.form.get('cama_id', '').strip()
        
        # Procesar pool de médicos adicionales
        medicos_adicionales_str = request.form.get('medicos_adicionales', '')
        medicos_adicionales = []
        if medicos_adicionales_str:
            try:
                medicos_adicionales = json.loads(medicos_adicionales_str)
            except:
                pass

        # Procesar pool de enfermeras adicionales
        enfermeras_adicionales_str = request.form.get('enfermeras_adicionales', '')
        enfermeras_adicionales = []
        if enfermeras_adicionales_str:
            try:
                enfermeras_adicionales = json.loads(enfermeras_adicionales_str)
            except:
                pass

        # Procesar medicamentos seleccionados (checkboxes)
        medicamentos_seleccionados_str = request.form.get('medicamentos_seleccionados', '')
        medicamentos_data = []
        if medicamentos_seleccionados_str:
            try:
                medicamentos_data = json.loads(medicamentos_seleccionados_str)
            except:
                pass
        else:
            # Fallback: procesar medications[] del template anterior
            medicamentos_ids = request.form.getlist('medicamentos[]')
            for mid in medicamentos_ids:
                medicamento = Medicamento.query.get(int(mid))
                if medicamento:
                    medicamentos_data.append({"id": medicamento.id, "nombre": medicamento.nombre})

        # Procesar insumos seleccionados (checkboxes)
        insumos_seleccionados_str = request.form.get('insumos_seleccionados', '')
        insumos_data = []
        if insumos_seleccionados_str:
            try:
                insumos_data = json.loads(insumos_seleccionados_str)
            except:
                pass
        else:
            # Fallback: procesar insumos[] del template anterior
            insumos_ids = request.form.getlist('insumos[]')
            for iid in insumos_ids:
                insumo = Insumo.query.get(int(iid))
                if insumo:
                    insumos_data.append({"id": insumo.id, "nombre": insumo.nombre})

        # Actualizar cantidad_medicos para incluir los adicionales
        cantidad_total_medicos = 1 + len(medicos_adicionales)

        cirugia = Cirugia(
            paciente_id=emergencia.paciente_id,
            medico_id=emergencia.medico_id,
            enfermera_id=enfermera_id if enfermera_id else 1,
            emergencia_id=emergencia.id,  # Vincular cirugía a emergencia
            fecha_cirugia=datetime.utcnow(),
            tipo_cirugia=tipo_cirugia,
            duracion_horas=duracion,
            cantidad_medicos=cantidad_total_medicos,
            insumos_usados=json.dumps(insumos_data, ensure_ascii=False) if insumos_data else None,
            medicamentos_aplicados=json.dumps(medicamentos_data, ensure_ascii=False) if medicamentos_data else None,
            medicos_adicionales=json.dumps(medicos_adicionales, ensure_ascii=False) if medicos_adicionales else None,
            enfermeras_adicionales=json.dumps(enfermeras_adicionales, ensure_ascii=False) if enfermeras_adicionales else None,
            observaciones=f'Cirugía derivada de emergencia #{emergencia.id}',
            # Post-operatorio
            estado_post_operatorio=request.form.get('estado_post_operatorio', ''),
            insumos_quirofano=request.form.get('insumos_quirofano', ''),
            tratamientos_inmediatos=request.form.get('tratamientos_inmediatos', ''),
            observaciones_egreso=request.form.get('observaciones_egreso', '')
        )
        db.session.add(cirugia)
        db.session.flush()

        # Registrar medicamentos en la historia del paciente
        if medicamentos_data:
            historial = HistorialMedico(
                paciente_id=emergencia.paciente_id,
                medico_id=emergencia.medico_id,
                fecha_consulta=datetime.utcnow(),
                sintomas=f"Aplicación de medicamentos durante cirugía de emergencia #{emergencia.id}",
                diagnostico=f"Cirugía: {tipo_cirugia}",
                tratamiento=f"Medicamentos aplicados: {', '.join([m['nombre'] for m in medicamentos_data])}",
                observaciones=f"Registrado durante procedimiento quirúrgico de emergencia"
            )
            db.session.add(historial)
            
            # Crear cargo por cada medicamento aplicado en cirugía
            for med in medicamentos_data:
                medicamento = Medicamento.query.get(int(med['id']))
                if medicamento and medicamento.precio_unitario:
                    _crear_cargo(
                        paciente_id=emergencia.paciente_id,
                        concepto=f'Medicamento: {medicamento.nombre} - Cirugía #{cirugia.id}',
                        busqueda_servicio='medicamento',
                        monto_manual=medicamento.precio_unitario,
                        emergencia_id=emergencia.id
                    )
        
        # Crear cargo por cada insumo utilizado en cirugía
        if insumos_data:
            for ins in insumos_data:
                insumo = Insumo.query.get(int(ins['id']))
                if insumo and insumo.precio_unitario:
                    _crear_cargo(
                        paciente_id=emergencia.paciente_id,
                        concepto=f'Insumo: {insumo.nombre} - Cirugía #{cirugia.id}',
                        busqueda_servicio='insumo',
                        monto_manual=insumo.precio_unitario,
                        emergencia_id=emergencia.id
                    )

        _crear_cargo(emergencia.paciente_id,
                     f'Cirugía: {tipo_cirugia} - Emergencia #{emergencia.id}',
                     'cirugia', emergencia_id=emergencia.id)

        emergencia.cirugia_id = cirugia.id
        emergencia.estado = 'en_quirofano'
        emergencia.fecha_quirofano = datetime.utcnow()
        
        # Reservar cama si se seleccionó
        if cama_id:
            cama = Cama.query.get(int(cama_id))
            if cama and not cama.ocupada:
                cama.ocupada = True
                cama.paciente_id = emergencia.paciente_id
                cama.fecha_ocupacion = datetime.utcnow()
        
        db.session.commit()
        flash(f'Cirugía #{cirugia.id} creada automáticamente y cargo registrado.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al pasar a quirófano: {e}', 'danger')
    return redirect(url_for('cirugias'))

@app.route('/emergencias/<int:id>/cuarto', methods=['POST'])
@login_required
def cuarto_emergencia(id):
    """Cascada paso 3: tras quirófano, el paciente pasa a cuarto (recuperación)."""
    emergencia = Emergencia.query.get_or_404(id)
    if emergencia.estado in ('dado_de_alta', 'en_cuarto'):
        flash('Transición no válida para el estado actual.', 'warning')
        return redirect(url_for('buscar_emergencias'))

    try:
        dias_raw = request.form.get('dias_recuperacion', '1').strip()
        dias = int(dias_raw) if dias_raw else 1
        habitacion_id = request.form.get('habitacion_id', '').strip()

        hosp = None
        if emergencia.hospitalizacion_id:
            hosp = Hospitalizacion.query.get(emergencia.hospitalizacion_id)

        if not hosp:
            # Vino directo de la emergencia (sin hospitalización previa): se crea
            # la hospitalización con cama para que el caso quede en el módulo.
            hospitalizacion = Hospitalizacion(
                paciente_id=emergencia.paciente_id,
                medico_id=emergencia.medico_id,
                enfermera_id=1,
                fecha_ingreso=datetime.utcnow(),
                dias_hospitalizado=dias,
                observaciones=f'Paciente enviado a cuarto desde emergencia #{emergencia.id}',
                estado='activa',
                emergencia_id=emergencia.id
            )
            db.session.add(hospitalizacion)
            db.session.flush()
            cama = _asignar_cama_disponible(emergencia.paciente_id)
            if cama:
                hospitalizacion.cama_id = cama.id
            emergencia.hospitalizacion_id = hospitalizacion.id
            emergencia.fecha_hospitalizacion = datetime.utcnow()
            _crear_cargo(emergencia.paciente_id,
                         f'Hospitalización + cuarto ({dias} día(s)) - Emergencia #{emergencia.id}',
                         'hospitalizacion', cantidad=dias, emergencia_id=emergencia.id)
        else:
            hospitalizacion = hosp

        # Asignar/trasladar a una cama de la habitación seleccionada (si aplica)
        if habitacion_id:
            try:
                hid = int(habitacion_id)
            except (ValueError, TypeError):
                hid = None
            if hid:
                cama_hosp = Cama.query.filter_by(ocupada=False, habitacion_id=hid).first()
                if not cama_hosp:
                    cama_hosp = Cama.query.filter_by(ocupada=False).first()
                if cama_hosp:
                    # Liberar la cama anterior si el paciente ya tenía una
                    if hospitalizacion.cama_id and hospitalizacion.cama_id != cama_hosp.id:
                        cama_anterior = Cama.query.get(hospitalizacion.cama_id)
                        if cama_anterior and cama_anterior.paciente_id == emergencia.paciente_id:
                            cama_anterior.ocupada = False
                            cama_anterior.paciente_id = None
                            cama_anterior.fecha_ocupacion = None
                    cama_hosp.ocupada = True
                    cama_hosp.paciente_id = emergencia.paciente_id
                    cama_hosp.fecha_ocupacion = datetime.utcnow()
                    hospitalizacion.cama_id = cama_hosp.id
                    if not hospitalizacion.emergencia_id:
                        hospitalizacion.emergencia_id = emergencia.id

        _crear_cargo(emergencia.paciente_id,
                     f'Recuperación en cuarto ({dias} día(s)) - Emergencia #{emergencia.id}',
                     'cuarto', cantidad=dias, emergencia_id=emergencia.id)
        
        # Cambiar estado a en_cuarto y asegurarse de que no esté en quirófano
        emergencia.estado = 'en_cuarto'
        emergencia.fecha_cuarto = datetime.utcnow()
        
        db.session.commit()
        flash('Paciente trasladado a cuarto y cargo de recuperación registrado.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al pasar a cuarto: {e}', 'danger')
    return redirect(url_for('hospitalizaciones'))

@app.route('/emergencias/<int:id>/dar_alta', methods=['POST'])
@login_required
def dar_alta_emergencia(id):
    """Cascada paso 4: alta del paciente (libera cama y cierra hospitalización)."""
    emergencia = Emergencia.query.get_or_404(id)
    if emergencia.estado == 'dado_de_alta':
        flash('El paciente ya fue dado de alta.', 'warning')
        return redirect(url_for('buscar_emergencias'))

    try:
        if emergencia.hospitalizacion_id:
            hosp = Hospitalizacion.query.get(emergencia.hospitalizacion_id)
            if hosp:
                hosp.estado = 'completada'
                hosp.fecha_egreso = datetime.utcnow()
                if hosp.cama_id:
                    cama = Cama.query.get(hosp.cama_id)
                    if cama:
                        cama.ocupada = False
                        cama.paciente_id = None
                        cama.fecha_ocupacion = None

        # La atención de emergencia ya genera su cargo al registrarse la
        # emergencia (nueva_emergencia). Solo se crea aquí si falta (p. ej.
        # emergencias creadas por otros flujos).
        ya_tiene_cargo = CuentaPorCobrar.query.filter(
            CuentaPorCobrar.emergencia_id == emergencia.id,
            CuentaPorCobrar.concepto.ilike('%Atenci%n de emergencia%')
        ).first()
        if not ya_tiene_cargo:
            _crear_cargo(emergencia.paciente_id,
                         f'Atención de emergencia #{emergencia.id}',
                         'emergencia', emergencia_id=emergencia.id)

        emergencia.estado = 'dado_de_alta'
        emergencia.fecha_alta = datetime.utcnow()
        db.session.commit()
        flash('Paciente dado de alta. Recordatorio: emita la factura de los cargos acumulados.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al dar de alta: {e}', 'danger')
    return redirect(url_for('hospitalizaciones'))

@app.route('/emergencias/<int:id>/pre_facturar', methods=['GET'])
@login_required
def pre_facturar_emergencia(id):
    """Muestra pantalla de pre-facturación con todos los cargos pendientes."""
    emergencia = Emergencia.query.get_or_404(id)
    cargos = _cargos_pendientes(emergencia.paciente_id, emergencia_id=emergencia.id)

    if not cargos:
        flash('No hay cargos pendientes para facturar.', 'warning')
        return redirect(url_for('buscar_emergencias'))

    # Calcular totales
    subtotal = round(sum(c.monto_total for c in cargos), 2)
    impuesto = 16.0
    total = round(subtotal + (subtotal * impuesto / 100), 2)

    # Obtener detalles de procedimientos
    hospitalizacion = None
    cirugia = None
    tratamiento = None

    if emergencia.hospitalizacion_id:
        hospitalizacion = Hospitalizacion.query.get(emergencia.hospitalizacion_id)
    if emergencia.cirugia_id:
        cirugia = Cirugia.query.get(emergencia.cirugia_id)
    if emergencia.tratamiento_id:
        tratamiento = Tratamiento.query.get(emergencia.tratamiento_id)

    return render_template('facturacion/pre_facturar.html',
                           emergencia=emergencia,
                           cargos=cargos,
                           subtotal=subtotal,
                           impuesto=impuesto,
                           total=total,
                           hospitalizacion=hospitalizacion,
                           cirugia=cirugia,
                           tratamiento=tratamiento)

@app.route('/emergencias/<int:id>/facturar', methods=['POST'])
@login_required
def facturar_emergencia(id):
    """Cascada paso final: genera la factura con todos los cargos acumulados del caso."""
    emergencia = Emergencia.query.get_or_404(id)
    cargos = _cargos_pendientes(emergencia.paciente_id, emergencia_id=emergencia.id)
    if not cargos:
        flash('No hay cargos pendientes para facturar.', 'warning')
        return redirect(url_for('buscar_emergencias'))

    try:
        # Obtener detalles de procedimientos asociados
        hospitalizacion = None
        cirugia = None
        tratamiento = None

        if emergencia.hospitalizacion_id:
            hospitalizacion = Hospitalizacion.query.get(emergencia.hospitalizacion_id)
        if emergencia.cirugia_id:
            cirugia = Cirugia.query.get(emergencia.cirugia_id)
        if emergencia.tratamiento_id:
            tratamiento = Tratamiento.query.get(emergencia.tratamiento_id)

        subtotal = round(sum(c.monto_total for c in cargos), 2)
        impuesto = 16.0
        total = round(subtotal + (subtotal * impuesto / 100), 2)

        # Construir observaciones detalladas con información de procedimientos
        obs_detalles = [f'Factura generada por flujo de emergencia #{emergencia.id}']
        if hospitalizacion:
            obs_detalles.append(f'Hospitalización #{hospitalizacion.id}: {hospitalizacion.dias_hospitalizado} día(s)')
        if cirugia:
            obs_detalles.append(f'Cirugía #{cirugia.id}: {cirugia.tipo_cirugia} ({cirugia.duracion_horas}h)')
        if tratamiento:
            obs_detalles.append(f'Tratamiento #{tratamiento.id}: {tratamiento.estado}')

        _num_fact, _ctl_fact = _generar_numero_factura()
        factura = Factura(
            numero_factura=_num_fact,
            numero_control=_ctl_fact,
            paciente_id=emergencia.paciente_id,
            medico_id=emergencia.medico_id,
            subtotal=subtotal,
            descuento=0.0,
            impuesto=impuesto,
            total=total,
            monto_pagado=0.0,
            metodo_pago='efectivo',
            estado='emitida',
            observaciones=' | '.join(obs_detalles),
            creado_por_id=current_user.id
        )
        db.session.add(factura)
        db.session.flush()

        for cargo in cargos:
            # Mejorar la descripción del item con más detalles
            descripcion = cargo.concepto

            # Agregar detalles específicos según el tipo de cargo
            if 'hospitalizacion' in cargo.concepto.lower() and hospitalizacion:
                descripcion += f' (Cama: {hospitalizacion.cama.numero if hospitalizacion.cama else "N/A"})'
            elif 'cirugia' in cargo.concepto.lower() and cirugia:
                descripcion += f' - {cirugia.tipo_cirugia}'
                if cirugia.medicamentos_aplicados:
                    meds = json.loads(cirugia.medicamentos_aplicados) if cirugia.medicamentos_aplicados else []
                    if meds:
                        nombres_meds = [m.get('nombre', 'N/A') for m in meds]
                        descripcion += f' | Meds: {", ".join(nombres_meds[:3])}'
            elif 'tratamiento' in cargo.concepto.lower() and tratamiento:
                descripcion += f' - {tratamiento.estado}'

            item = FacturaItem(
                factura_id=factura.id,
                descripcion=descripcion,
                cantidad=1,
                precio_unitario=cargo.monto_total,
                subtotal=cargo.monto_total,
                es_honorario=bool(getattr(cargo, 'honorario_tipo', None)),
                honorario_tipo=getattr(cargo, 'honorario_tipo', None),
                honorario_profesional_id=getattr(cargo, 'honorario_profesional_id', None)
            )
            db.session.add(item)
            cargo.factura_id = factura.id
            cargo.estado = 'facturado'
            cargo.fecha_vencimiento = datetime.utcnow().date() + timedelta(days=30)

        db.session.flush()
        _sincronizar_honorarios_factura(factura)
        db.session.commit()
        flash(f'Factura {factura.numero_factura} emitida con {len(cargos)} cargos.', 'success')
        return redirect(url_for('detalle_factura', id=factura.id,
                                volver=url_for('buscar_emergencias')))
    except Exception as e:
        db.session.rollback()
        flash(f'Error al facturar: {e}', 'danger')
    return redirect(url_for('buscar_emergencias'))

@app.route('/emergencias/<int:id>/aplicar_tratamiento', methods=['POST'])
@login_required
def aplicar_tratamiento_emergencia(id):
    """Aplica un tratamiento prescrito durante la recuperación en cuarto."""
    emergencia = Emergencia.query.get_or_404(id)
    
    try:
        tratamiento_id = request.form.get('tratamiento_id')
        observaciones = request.form.get('observaciones_aplicacion', '')
        completado = request.form.get('completado') == '1'
        
        if not tratamiento_id:
            flash('Debe seleccionar un tratamiento.', 'warning')
            return redirect(url_for('hospitalizaciones'))
        
        tratamiento = Tratamiento.query.get(int(tratamiento_id))
        if not tratamiento:
            flash('Tratamiento no encontrado.', 'danger')
            return redirect(url_for('hospitalizaciones'))
        
        # Actualizar estado del tratamiento
        if completado:
            tratamiento.estado = 'completado'
            tratamiento.fecha_fin = datetime.utcnow()
        
        # Agregar observaciones
        if tratamiento.descripcion:
            tratamiento.descripcion += f"\n\nAplicado en cuarto: {observaciones}"
        else:
            tratamiento.descripcion = f"Aplicado en cuarto: {observaciones}"
        
        # Registrar en historial médico
        historial = HistorialMedico(
            paciente_id=emergencia.paciente_id,
            medico_id=emergencia.medico_id,
            fecha_consulta=datetime.utcnow(),
            sintomas=f"Aplicación de tratamiento #{tratamiento.id} en cuarto",
            diagnostico=f"Recuperación post-procedimiento - Emergencia #{emergencia.id}",
            tratamiento=f"Tratamiento: {tratamiento.nombre_tratamiento} - {'Completado' if completado else 'En proceso'}",
            observaciones=f"Aplicado por enfermería: {observaciones}"
        )
        db.session.add(historial)
        
        db.session.commit()
        flash(f'Tratamiento aplicado correctamente y registrado en la historia del paciente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al aplicar tratamiento: {e}', 'danger')
    
    return redirect(url_for('hospitalizaciones'))

@app.route('/emergencias/<int:id>/cargos')
@login_required
def cargos_emergencia(id):
    """Devuelve los cargos acumulados y facturas del paciente del caso (JSON para el modal)."""
    emergencia = Emergencia.query.get_or_404(id)
    # Filtrar cargos por emergencia_id para mostrar solo los relevantes a este caso
    cargos = CuentaPorCobrar.query.filter_by(
        paciente_id=emergencia.paciente_id,
        emergencia_id=emergencia.id
    ).order_by(CuentaPorCobrar.fecha.desc()).all()
    facturas = Factura.query.filter_by(paciente_id=emergencia.paciente_id).order_by(Factura.fecha_emision.desc()).all()
    return jsonify({
        'emergencia_id': emergencia.id,
        'estado': emergencia.estado,
        'cargos': [{
            'concepto': c.concepto,
            'monto_total': c.monto_total,
            'monto_pendiente': c.monto_pendiente,
            'estado': c.estado,
            'factura_id': c.factura_id,
            'origen': _clasificar_origen_cargo(c.concepto),
            'origen_label': ORIGENES_CARGO[_clasificar_origen_cargo(c.concepto)]['label'],
            'fecha': c.fecha.strftime('%d/%m/%Y %H:%M') if c.fecha else ''
        } for c in cargos],
        'facturas': [{
            'id': f.id,
            'numero': f.numero_factura,
            'total': f.total,
            'estado': f.estado,
            'fecha': f.fecha_emision.strftime('%d/%m/%Y')
        } for f in facturas]
    })

# ==================== FIN FLUJO EN CASCADA ====================

@app.route('/emergencias/buscar')
@login_required
def buscar_emergencias():
    paciente_id = request.args.get('paciente_id', type=int)
    medico_id = request.args.get('medico_id', type=int)
    fecha_desde = request.args.get('fecha_desde')
    fecha_hasta = request.args.get('fecha_hasta')
    
    query = Emergencia.query

    # Solo se muestran las emergencias pendientes de trámite;
    # las que están hospitalizadas, en quirófano, en cuarto o dadas de alta se gestionan en su módulo.
    query = query.filter(db.or_(Emergencia.estado.is_(None),
                                Emergencia.estado == 'pendiente'))
    
    if paciente_id:
        query = query.filter(Emergencia.paciente_id == paciente_id)
    if medico_id:
        query = query.filter(Emergencia.medico_id == medico_id)
    if fecha_desde:
        query = query.filter(Emergencia.fecha_emergencia >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
    if fecha_hasta:
        query = query.filter(Emergencia.fecha_emergencia <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
    
    emergencias_list = query.all()
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    medicamentos_list = Medicamento.query.all()
    insumos_list = Insumo.query.all()
    camas_list = Cama.query.all()
    cargos_pendientes = {c.paciente_id for c in CuentaPorCobrar.query.filter_by(factura_id=None).all()}
    # Calcular fecha límite para emergencias recientes (24 horas atrás)
    fecha_limite = datetime.now() - timedelta(hours=24)
    return render_template('emergencias/index.html', emergencias=emergencias_list, pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list, medicamentos=medicamentos_list, insumos=insumos_list, camas=camas_list, fecha_limite=fecha_limite, cargos_pendientes=cargos_pendientes)

# Rutas para Tratamientos
@app.route('/tratamientos')
@login_required
def tratamientos():
    # Obtener pacientes activos en hospitalización o emergencia
    hospitalizaciones_activas = Hospitalizacion.query.filter_by(estado='activa').all()
    emergencias_activas = Emergencia.query.filter(
        db.or_(
            Emergencia.estado == 'hospitalizado',
            Emergencia.estado == 'en_quirofano',
            Emergencia.estado == 'en_cuarto'
        )
    ).all()
    
    # Obtener pacientes únicos
    pacientes_ids = set()
    for hosp in hospitalizaciones_activas:
        pacientes_ids.add(hosp.paciente_id)
    for emg in emergencias_activas:
        pacientes_ids.add(emg.paciente_id)
    
    pacientes_activos = Paciente.query.filter(Paciente.id.in_(pacientes_ids)).all() if pacientes_ids else []
    
    # Obtener tratamientos asociados a estos pacientes
    tratamientos_list = Tratamiento.query.filter(Tratamiento.paciente_id.in_(pacientes_ids)).all() if pacientes_ids else []
    medicamentos_list = Medicamento.query.all()
    
    return render_template('tratamientos/index.html', 
                         tratamientos=tratamientos_list,
                         medicamentos_list=medicamentos_list,
                         pacientes_activos=pacientes_activos)

@app.route('/tratamientos/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_tratamiento():
    from datetime import datetime
    if request.method == 'POST':
        # Procesar medicamentos del formulario
        medicamentos_data = []
        medicamentos_ids = request.form.getlist('medicamento_id[]')
        dosis = request.form.getlist('dosis[]')
        frecuencia = request.form.getlist('frecuencia[]')
        comentarios = request.form.getlist('comentarios[]')
        forma_suministro = request.form.getlist('forma_suministro[]')
        estatus = request.form.getlist('estatus[]')
        
        for i in range(len(medicamentos_ids)):
            if medicamentos_ids[i]:  # Solo agregar si hay medicamento seleccionado
                medicamento_info = {
                    'id': medicamentos_ids[i],
                    'dosis': dosis[i],
                    'frecuencia': frecuencia[i],
                    'comentarios': comentarios[i],
                    'forma_suministro': forma_suministro[i],
                    'estatus': estatus[i]
                }
                medicamentos_data.append(medicamento_info)
        
        # Procesar insumos del formulario
        insumos_data = []
        insumos_ids = request.form.getlist('insumo_id[]')
        cantidades = request.form.getlist('cantidad[]')
        unidades = request.form.getlist('unidad[]')
        comentarios_insumos = request.form.getlist('comentarios_insumo[]')
        
        for i in range(len(insumos_ids)):
            if insumos_ids[i]:  # Solo agregar si hay insumo seleccionado
                insumo_info = {
                    'id': insumos_ids[i],
                    'cantidad': cantidades[i],
                    'unidad': unidades[i],
                    'comentarios': comentarios_insumos[i]
                }
                insumos_data.append(insumo_info)
        
        # Convertir a JSON para almacenar en la base de datos
        import json
        medicamentos_json = json.dumps(medicamentos_data, ensure_ascii=False)
        insumos_json = json.dumps(insumos_data, ensure_ascii=False)
        
        # Procesar fecha de inicio
        fecha_inicio_str = request.form['fecha_inicio']
        if fecha_inicio_str:
            # Convertir formato datetime-local a datetime
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%dT%H:%M')
        else:
            fecha_inicio = datetime.now()
        
        tratamiento = Tratamiento(
            paciente_id=int(request.form['paciente_id']),
            medico_id=int(request.form['medico_id']),
            enfermera_id=(_enfermera_fijada().id if _enfermera_fijada() else int(request.form['enfermera_id'])),
            fecha_inicio=fecha_inicio,
            medicamentos_suministrados=medicamentos_json,
            instrumentos_utilizados=insumos_json,  # Ahora almacena los insumos
            estado=request.form['estado'],
            observaciones=request.form['observaciones']
        )
        
        if request.form.get('fecha_fin'):
            tratamiento.fecha_fin = datetime.strptime(request.form['fecha_fin'], '%Y-%m-%dT%H:%M')
        
        db.session.add(tratamiento)
        db.session.commit()
        flash('Tratamiento registrado exitosamente')
        return redirect(url_for('tratamientos'))
    
    # Obtener pacientes activos en hospitalización o emergencia
    hospitalizaciones_activas = Hospitalizacion.query.filter_by(estado='activa').all()
    emergencias_activas = Emergencia.query.filter(
        db.or_(
            Emergencia.estado == 'hospitalizado',
            Emergencia.estado == 'en_quirofano',
            Emergencia.estado == 'en_cuarto'
        )
    ).all()
    
    # Obtener pacientes únicos
    pacientes_ids = set()
    for hosp in hospitalizaciones_activas:
        pacientes_ids.add(hosp.paciente_id)
    for emg in emergencias_activas:
        pacientes_ids.add(emg.paciente_id)
    
    pacientes_activos = Paciente.query.filter(Paciente.id.in_(pacientes_ids)).all() if pacientes_ids else []
    
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    medicamentos_list = Medicamento.query.all()
    insumos_list = Insumo.query.all()
    from datetime import datetime
    now = datetime.now().strftime('%Y-%m-%dT%H:%M')
    return render_template('tratamientos/nuevo.html', 
                         pacientes=pacientes_activos, 
                         medicos=medicos_list, 
                         enfermeras=enfermeras_list,
                         medicamentos=medicamentos_list,
                         insumos=insumos_list)

# Rutas para Exámenes
@app.route('/examenes')
@login_required
def examenes():
    examenes_list = Examen.query.all()
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    return render_template('examenes/index.html', 
                         examenes=examenes_list,
                         pacientes=pacientes_list,
                         medicos=medicos_list)

@app.route('/examenes/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_examen():
    if request.method == 'POST':
        # Procesar múltiples exámenes
        examenes_data = request.form.getlist('examenes[]')
        paciente_id = int(request.form['paciente_id'])
        medico_solicitante_id = int(request.form['medico_solicitante_id'])
        motivo = request.form['motivo']
        observaciones = request.form['observaciones']
        
        for examen_data in examenes_data:
            if examen_data.strip():
                # Parsear los datos del examen (formato: tipo_examen|valores_resultados)
                partes = examen_data.split('|')
                tipo_examen = partes[0]
                valores_resultados = partes[1] if len(partes) > 1 else ""
                
                examen = Examen(
                    paciente_id=paciente_id,
                    medico_solicitante_id=medico_solicitante_id,
                    motivo=motivo,
                    tipo_examen=tipo_examen,
                    valores_resultados=valores_resultados,
                    estado='solicitado',
                    observaciones=observaciones
                )
                db.session.add(examen)
        
        db.session.commit()
        flash('Exámenes registrados exitosamente')
        return redirect(url_for('examenes'))
    
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    tipos_examen_list = TipoExamen.query.filter_by(activo=True).all()
    return render_template('examenes/nuevo.html', 
                         pacientes=pacientes_list, 
                         medicos=medicos_list,
                         tipos_examen=tipos_examen_list)

@app.route('/examenes/obtener_tipos')
@login_required
def obtener_tipos_examen():
    """API para obtener tipos de examen agrupados por categoría"""
    tipos = TipoExamen.query.filter_by(activo=True).all()
    
    # Agrupar por categoría
    categorias = {}
    for tipo in tipos:
        if tipo.categoria not in categorias:
            categorias[tipo.categoria] = []
        categorias[tipo.categoria].append({
            'id': tipo.id,
            'codigo': tipo.codigo,
            'nombre': tipo.nombre,
            'descripcion': tipo.descripcion,
            'precio': tipo.precio,
            'tiempo_estimado': tipo.tiempo_estimado,
            'preparacion_requerida': tipo.preparacion_requerida
        })
    
    return jsonify(categorias)

# Rutas para Tipos de Examen
@app.route('/tipos_examen')
@login_required
def tipos_examen():
    tipos_list = TipoExamen.query.all()
    return render_template('tipos_examen/index.html', tipos=tipos_list)

@app.route('/tipos_examen/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_tipo_examen():
    if request.method == 'POST':
        tipo_examen = TipoExamen(
            codigo=request.form['codigo'],
            nombre=request.form['nombre'],
            descripcion=request.form['descripcion'],
            categoria=request.form['categoria'],
            precio=float(request.form['precio']),
            tiempo_estimado=request.form['tiempo_estimado'],
            preparacion_requerida=request.form['preparacion_requerida']
        )
        db.session.add(tipo_examen)
        db.session.commit()
        flash('Tipo de examen registrado exitosamente')
        return redirect(url_for('tipos_examen'))
    
    return render_template('tipos_examen/nuevo.html')

@app.route('/tipos_examen/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_tipo_examen(id):
    tipo_examen = TipoExamen.query.get_or_404(id)
    if request.method == 'POST':
        tipo_examen.codigo = request.form['codigo']
        tipo_examen.nombre = request.form['nombre']
        tipo_examen.descripcion = request.form['descripcion']
        tipo_examen.categoria = request.form['categoria']
        tipo_examen.precio = float(request.form['precio'])
        tipo_examen.tiempo_estimado = request.form['tiempo_estimado']
        tipo_examen.preparacion_requerida = request.form['preparacion_requerida']
        tipo_examen.activo = 'activo' in request.form
        
        db.session.commit()
        flash('Tipo de examen actualizado exitosamente')
        return redirect(url_for('tipos_examen'))
    
    return render_template('tipos_examen/editar.html', tipo_examen=tipo_examen)

@app.route('/tipos_examen/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_tipo_examen(id):
    tipo_examen = TipoExamen.query.get_or_404(id)
    db.session.delete(tipo_examen)
    db.session.commit()
    flash('Tipo de examen eliminado exitosamente')
    return redirect(url_for('tipos_examen'))

# ==================== RUTAS PARA LABORATORIO ====================

@app.route('/laboratorio')
@login_required
def laboratorio():
    """Cola de trabajo de laboratorio"""
    # Obtener órdenes de laboratorio filtrables
    filtro_estado = request.args.get('estado', '')
    filtro_origen = request.args.get('origen', '')
    filtro_prioridad = request.args.get('prioridad', '')
    
    query = OrdenLaboratorio.query
    
    if filtro_estado:
        query = query.filter_by(estado=filtro_estado)
    if filtro_origen:
        query = query.filter_by(origen_paciente=filtro_origen)
    if filtro_prioridad:
        query = query.filter_by(prioridad=filtro_prioridad)
    
    ordenes = query.order_by(OrdenLaboratorio.fecha_solicitud.desc()).all()
    tipos_examen = TipoExamen.query.filter_by(servicio='laboratorio', activo=True).all()
    bioanalistas = Bioanalista.query.all()
    
    return render_template('laboratorio/index.html',
                         ordenes=ordenes,
                         tipos_examen=tipos_examen,
                         bioanalistas=bioanalistas)

@app.route('/laboratorio/nueva_orden', methods=['GET', 'POST'])
@login_required
def nueva_orden_laboratorio():
    """Crear nueva orden de laboratorio"""
    if request.method == 'POST':
        try:
            # Determinar origen del paciente
            origen_paciente = request.form.get('origen_paciente', 'interno')
            paciente_id = request.form.get('paciente_id')
            
            # Si es paciente externo, crear paciente temporal o buscar si existe
            if origen_paciente == 'externo':
                # Buscar paciente por datos básicos o crear nuevo
                dni = request.form.get('dni')
                nombre = request.form.get('nombre')
                apellido = request.form.get('apellido')
                
                paciente = Paciente.query.filter_by(dni=dni).first()
                if not paciente:
                    # Valores por defecto para campos obligatorios
                    from datetime import date
                    fecha_nacimiento = request.form.get('fecha_nacimiento')
                    if not fecha_nacimiento:
                        fecha_nacimiento = date(1970, 1, 1)  # Fecha por defecto
                    
                    genero = request.form.get('genero', 'M')
                    
                    paciente = Paciente(
                        dni=dni,
                        nombre=nombre,
                        apellido=apellido,
                        fecha_nacimiento=fecha_nacimiento,
                        genero=genero,
                        telefono=request.form.get('telefono', ''),
                        email=request.form.get('email', ''),
                        direccion=request.form.get('direccion', '')
                    )
                    db.session.add(paciente)
                    db.session.commit()
            
            # Crear órdenes de laboratorio (una por cada tipo de examen seleccionado)
            tipos_examen_ids = request.form.getlist('tipos_examen[]')
            
            if not tipos_examen_ids:
                flash('Debe seleccionar al menos un tipo de examen', 'warning')
                return redirect(url_for('laboratorio'))
            
            for tipo_examen_id in tipos_examen_ids:
                orden = OrdenLaboratorio(
                    paciente_id=paciente_id if origen_paciente == 'interno' else paciente.id,
                    medico_solicitante_id=request.form.get('medico_solicitante_id'),
                    tipo_examen_id=int(tipo_examen_id),
                    motivo=request.form['motivo'],
                    observaciones=request.form['observaciones'],
                    prioridad=request.form.get('prioridad', 'normal'),
                    origen_paciente=origen_paciente,
                    servicio_origen='externo',
                    orden_medica_externa=request.form.get('orden_medica_externa') if origen_paciente == 'externo' else None
                )
                db.session.add(orden)
            
            db.session.commit()
            
            flash(f'{len(tipos_examen_ids)} órdenes de laboratorio creadas exitosamente', 'success')
            return redirect(url_for('laboratorio'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear orden: {e}', 'danger')
    
    pacientes = Paciente.query.all()
    medicos = Medico.query.all()
    tipos_examen = TipoExamen.query.filter_by(servicio='laboratorio', activo=True).all()
    
    return render_template('laboratorio/nueva_orden.html',
                         pacientes=pacientes,
                         medicos=medicos,
                         tipos_examen=tipos_examen)

@app.route('/laboratorio/cargar_resultados/<int:orden_id>', methods=['GET', 'POST'])
@login_required
def cargar_resultados_laboratorio(orden_id):
    """Cargar resultados de laboratorio"""
    orden = OrdenLaboratorio.query.get_or_404(orden_id)
    tipo_examen = orden.tipo_examen
    
    if request.method == 'POST':
        try:
            # Marcar orden como en proceso
            orden.estado = 'en_proceso'
            orden.bioanalista_id = request.form.get('bioanalista_id')
            orden.fecha_toma_muestra = datetime.utcnow()
            
            # Verificar si se debe marcar como completado
            marcar_completado = request.form.get('marcar_completado') == 'true'
            
            # Cargar parámetros de resultados
            parametros_data = request.form.getlist('parametro[]')
            valores_data = request.form.getlist('valor[]')
            unidades_data = request.form.getlist('unidad[]')
            
            # Eliminar resultados anteriores
            ResultadoLaboratorio.query.filter_by(orden_laboratorio_id=orden_id).delete()
            
            # Guardar nuevos resultados
            for i, parametro in enumerate(parametros_data):
                if parametro and valores_data[i]:
                    resultado = ResultadoLaboratorio(
                        orden_laboratorio_id=orden_id,
                        parametro=parametro,
                        valor=valores_data[i],
                        unidad=unidades_data[i] if i < len(unidades_data) else None,
                        observaciones=request.form.get(f'observacion_{i}', '')
                    )
                    
                    # Verificar si es anormal según rangos de referencia
                    if tipo_examen.rangos_referencia:
                        rangos = json.loads(tipo_examen.rangos_referencia)
                        if parametro in rangos:
                            rango = rangos[parametro]
                            try:
                                valor_num = float(valores_data[i])
                                if rango.get('min') and valor_num < rango['min']:
                                    resultado.anormal = True
                                elif rango.get('max') and valor_num > rango['max']:
                                    resultado.anormal = True
                            except ValueError:
                                pass
                    
                    db.session.add(resultado)
            
            # Marcar como completado si se solicitó
            if marcar_completado:
                orden.estado = 'completado'
            
            db.session.commit()
            flash('Resultados cargados exitosamente', 'success')
            return redirect(url_for('laboratorio'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al cargar resultados: {e}', 'danger')
    
    # Obtener parámetros del tipo de examen
    parametros = []
    if tipo_examen.parametros:
        parametros = json.loads(tipo_examen.parametros)
    
    rangos_referencia = {}
    if tipo_examen.rangos_referencia:
        rangos_referencia = json.loads(tipo_examen.rangos_referencia)
    
    bioanalistas = Bioanalista.query.all()
    resultados_existentes = ResultadoLaboratorio.query.filter_by(orden_laboratorio_id=orden_id).all()
    
    return render_template('laboratorio/cargar_resultados.html',
                         orden=orden,
                         tipo_examen=tipo_examen,
                         parametros=parametros,
                         rangos_referencia=rangos_referencia,
                         bioanalistas=bioanalistas,
                         resultados_existentes=resultados_existentes)

@app.route('/laboratorio/validar/<int:orden_id>', methods=['POST'])
@login_required
def validar_orden_laboratorio(orden_id):
    """Validar orden de laboratorio y enviar a historia médica"""
    orden = OrdenLaboratorio.query.get_or_404(orden_id)
    
    try:
        # Marcar como validado
        orden.estado = 'validado'
        orden.fecha_validacion = datetime.utcnow()
        orden.validado_por_id = current_user.id
        
        # Agregar a historial médico del paciente
        historial = HistorialMedico(
            paciente_id=orden.paciente_id,
            medico_id=orden.medico_solicitante_id,
            observaciones=f'Tipo: Resultado Laboratorio - {orden.tipo_examen.nombre}',
            diagnostico=f'Orden ID: {orden.id}, Fecha: {orden.fecha_validacion.strftime("%d/%m/%Y %H:%M")}',
            tratamiento=json.dumps({
                'orden_id': orden.id,
                'tipo_examen': orden.tipo_examen.nombre,
                'fecha_solicitud': orden.fecha_solicitud.isoformat(),
                'fecha_validacion': orden.fecha_validacion.isoformat()
            })
        )
        db.session.add(historial)
        
        db.session.commit()
        flash('Orden validada y agregada a historia médica del paciente', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error al validar orden: {e}', 'danger')
    
    return redirect(url_for('laboratorio'))

@app.route('/laboratorio/marcar_completado/<int:orden_id>', methods=['POST'])
@login_required
def marcar_completado_laboratorio(orden_id):
    """Marcar orden de laboratorio como completada"""
    orden = OrdenLaboratorio.query.get_or_404(orden_id)
    
    try:
        orden.estado = 'completado'
        db.session.commit()
        flash('Orden marcada como completada', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al marcar orden como completada: {e}', 'danger')
    
    return redirect(url_for('laboratorio'))

@app.route('/laboratorio/imprimir/<int:orden_id>')
@login_required
def imprimir_resultados_laboratorio(orden_id):
    """Imprimir resultados de laboratorio en PDF usando reportlab"""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Frame
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    
    orden = OrdenLaboratorio.query.get_or_404(orden_id)
    resultados = ResultadoLaboratorio.query.filter_by(orden_laboratorio_id=orden_id).all()
    
    try:
        # Crear archivo temporal
        temp = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        temp.close()
        
        # Crear documento PDF
        doc = SimpleDocTemplate(temp.name, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
        elements = []
        styles = getSampleStyleSheet()
        
        # Estilos personalizados
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#2c3e50'),
            alignment=TA_CENTER,
            spaceAfter=20
        )
        
        header_style = ParagraphStyle(
            'CustomHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#34495e'),
            spaceAfter=10
        )
        
        # Encabezado con logo y título
        header = Paragraph("DIMA CLINIC - Sistema de Gestión Médica", ParagraphStyle('Header', 
            fontSize=10, textColor=colors.grey, alignment=TA_CENTER))
        elements.append(header)
        elements.append(Spacer(1, 0.1*inch))
        
        # Título principal
        title = Paragraph("RESULTADOS DE LABORATORIO", title_style)
        elements.append(title)
        elements.append(Spacer(1, 0.2*inch))
        
        # Línea separadora
        elements.append(Paragraph("<u></u>", styles['Normal']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Información del paciente
        elements.append(Paragraph("<b>INFORMACIÓN DEL PACIENTE</b>", header_style))
        paciente_data = [
            ['Nombre:', f'{orden.paciente.nombre} {orden.paciente.apellido}'],
            ['Cédula/RIF:', orden.paciente.dni],
            ['Email:', orden.paciente.email or 'No especificado']
        ]
        paciente_table = Table(paciente_data, colWidths=[1.5*inch, 4*inch])
        paciente_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#7f8c8d')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(paciente_table)
        elements.append(Spacer(1, 0.2*inch))
        
        # Información del examen
        elements.append(Paragraph("<b>INFORMACIÓN DEL EXAMEN</b>", header_style))
        examen_data = [
            ['Tipo de Examen:', orden.tipo_examen.nombre],
            ['Código:', orden.tipo_examen.codigo],
            ['Fecha Solicitud:', orden.fecha_solicitud.strftime('%d/%m/%Y %H:%M')],
            ['Fecha Toma Muestra:', orden.fecha_toma_muestra.strftime('%d/%m/%Y %H:%M') if orden.fecha_toma_muestra else 'Pendiente'],
            ['Bioanalista:', f'{orden.bioanalista.nombre} {orden.bioanalista.apellido}' if orden.bioanalista else 'No asignado'],
            ['Prioridad:', orden.prioridad.capitalize()]
        ]
        examen_table = Table(examen_data, colWidths=[1.5*inch, 4*inch])
        examen_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#7f8c8d')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(examen_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Tabla de resultados
        elements.append(Paragraph("<b>RESULTADOS DEL ANÁLISIS</b>", header_style))
        if resultados:
            data = [['Parámetro', 'Valor', 'Unidad', 'Rango Referencia', 'Estado']]
            for resultado in resultados:
                estado = '⚠️ ANORMAL' if resultado.anormal else '✓ Normal'
                estado_color = colors.HexColor('#e74c3c') if resultado.anormal else colors.HexColor('#27ae60')
                data.append([
                    resultado.parametro,
                    resultado.valor,
                    resultado.unidad or '-',
                    resultado.rango_referencia or '-',
                    estado
                ])
            
            table = Table(data, colWidths=[2*inch, 1.5*inch, 1*inch, 1.5*inch, 1*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
                ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#bdc3c7')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#ffffff'), colors.HexColor('#f2f2f2')]),
            ]))
            elements.append(table)
        else:
            elements.append(Paragraph("No hay resultados registrados", styles['Normal']))
        
        elements.append(Spacer(1, 0.5*inch))
        
        # Pie de página
        footer = Paragraph(f"<b>Generado:</b> {datetime.utcnow().strftime('%d/%m/%Y %H:%M')} | Dima Clinic - Sistema de Gestión Médica", 
                          ParagraphStyle('Footer', fontSize=9, textColor=colors.grey, alignment=TA_CENTER))
        elements.append(footer)
        
        # Generar PDF
        doc.build(elements)
        
        return send_file(temp.name, as_attachment=True, download_name=f'resultados_laboratorio_{orden.id}.pdf')
        
    except Exception as e:
        flash(f'Error al generar PDF: {e}', 'danger')
        return redirect(url_for('laboratorio'))

@app.route('/laboratorio/enviar/<int:orden_id>', methods=['POST'])
@login_required
def enviar_resultados_laboratorio(orden_id):
    """Enviar resultados de laboratorio por correo"""
    orden = OrdenLaboratorio.query.get_or_404(orden_id)
    
    try:
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        from email.utils import formatdate
        
        if not orden.paciente.email:
            flash('El paciente no tiene email registrado', 'warning')
            return redirect(url_for('laboratorio'))
        
        # Configurar email
        remitente = 'noreply@dimasoft.com'
        destinatario = orden.paciente.email
        asunto = f'Resultados de Laboratorio - {orden.tipo_examen.nombre}'
        
        # Crear mensaje
        mensaje = MIMEMultipart()
        mensaje['From'] = remitente
        mensaje['To'] = destinatario
        mensaje['Subject'] = asunto
        mensaje['Date'] = formatdate(localtime=True)
        
        # Cuerpo del mensaje
        cuerpo = f'''
        Estimado/a {orden.paciente.nombre} {orden.paciente.apellido},
        
        Se han completado los resultados de su examen de laboratorio: {orden.tipo_examen.nombre}
        
        Puede acceder a sus resultados en el sistema o solicitar una copia impresa en la clínica.
        
        Fecha de emisión: {orden.fecha_toma_muestra.strftime('%d/%m/%Y') if orden.fecha_toma_muestra else datetime.utcnow().strftime('%d/%m/%Y')}
        
        Atentamente,
        Dima Clinic
        '''
        
        mensaje.attach(MIMEText(cuerpo, 'plain'))
        
        # Enviar email (simulado - requiere configuración SMTP real)
        # Aquí se agregaría la lógica real de envío SMTP
        flash(f'Resultados enviados exitosamente a {orden.paciente.email}', 'success')
        
    except Exception as e:
        flash(f'Error al enviar resultados: {e}', 'danger')
    
    return redirect(url_for('laboratorio'))

@app.route('/laboratorio/facturar/<int:orden_id>', methods=['GET', 'POST'])
@login_required
def facturar_orden_laboratorio(orden_id):
    """Generar factura para orden de laboratorio"""
    orden = OrdenLaboratorio.query.get_or_404(orden_id)
    
    if request.method == 'POST':
        try:
            # Generar número de factura
            ultima_factura = Factura.query.order_by(Factura.id.desc()).first()
            numero_factura = f"FAC-{(ultima_factura.id + 1) if ultima_factura else 1:05d}"
            
            # Calcular subtotal usando el precio del tipo de examen
            precio = orden.tipo_examen.precio if orden.tipo_examen.precio else 0.0
            subtotal = precio
            impuesto = subtotal * 0.16  # 16% IVA
            total = subtotal + impuesto
            
            # Crear factura
            factura = Factura(
                numero_factura=numero_factura,
                paciente_id=orden.paciente_id,
                medico_id=orden.medico_solicitante_id,
                subtotal=subtotal,
                impuesto=16.0,
                total=total
            )
            db.session.add(factura)
            db.session.flush()  # Para obtener el ID de la factura
            
            # Crear ítem de factura
            factura_item = FacturaItem(
                factura_id=factura.id,
                descripcion=f"Examen de Laboratorio: {orden.tipo_examen.nombre}",
                cantidad=1.0,
                precio_unitario=precio,
                subtotal=subtotal
            )
            db.session.add(factura_item)
            
            # Marcar orden como facturada (opcional, agregar campo si es necesario)
            # orden.facturada = True
            # orden.factura_id = factura.id
            
            db.session.commit()
            flash(f'Factura {numero_factura} generada exitosamente', 'success')
            return redirect(url_for('facturacion'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al generar factura: {e}', 'danger')
    
    return render_template('laboratorio/facturar.html', orden=orden)

# ==================== RUTAS PARA IMAGENOLOGÍA ====================

@app.route('/imagenologia')
@login_required
def imagenologia():
    """Cola de trabajo de imagenología"""
    # Obtener órdenes de imagenología filtrables
    filtro_estado = request.args.get('estado', '')
    filtro_origen = request.args.get('origen', '')
    filtro_prioridad = request.args.get('prioridad', '')
    
    query = OrdenImagenologia.query
    
    if filtro_estado:
        query = query.filter_by(estado=filtro_estado)
    if filtro_origen:
        query = query.filter_by(origen_paciente=filtro_origen)
    if filtro_prioridad:
        query = query.filter_by(prioridad=filtro_prioridad)
    
    ordenes = query.order_by(OrdenImagenologia.fecha_solicitud.desc()).all()
    tipos_examen = TipoExamen.query.filter_by(servicio='imagenologia', activo=True).all()
    tecnicos = Enfermera.query.all()
    
    return render_template('imagenologia/index.html',
                         ordenes=ordenes,
                         tipos_examen=tipos_examen,
                         tecnicos=tecnicos)

@app.route('/imagenologia/nueva_orden', methods=['GET', 'POST'])
@login_required
def nueva_orden_imagenologia():
    """Crear nueva orden de imagenología"""
    if request.method == 'POST':
        try:
            # Determinar origen del paciente
            origen_paciente = request.form.get('origen_paciente', 'interno')
            paciente_id = request.form.get('paciente_id')
            
            # Si es paciente externo, crear paciente temporal o buscar si existe
            if origen_paciente == 'externo':
                dni = request.form.get('dni')
                nombre = request.form.get('nombre')
                apellido = request.form.get('apellido')
                
                paciente = Paciente.query.filter_by(dni=dni).first()
                if not paciente:
                    # Valores por defecto para campos obligatorios
                    from datetime import date
                    fecha_nacimiento = request.form.get('fecha_nacimiento')
                    if not fecha_nacimiento:
                        fecha_nacimiento = date(1970, 1, 1)  # Fecha por defecto
                    
                    genero = request.form.get('genero', 'M')
                    
                    paciente = Paciente(
                        dni=dni,
                        nombre=nombre,
                        apellido=apellido,
                        fecha_nacimiento=fecha_nacimiento,
                        genero=genero,
                        telefono=request.form.get('telefono', ''),
                        email=request.form.get('email', ''),
                        direccion=request.form.get('direccion', '')
                    )
                    db.session.add(paciente)
                    db.session.commit()
            
            # Crear orden de imagenología
            orden = OrdenImagenologia(
                paciente_id=paciente_id if origen_paciente == 'interno' else paciente.id,
                medico_solicitante_id=request.form.get('medico_solicitante_id'),
                tipo_examen_id=request.form.get('tipo_examen_id'),
                motivo=request.form.get('motivo'),
                observaciones=request.form.get('observaciones'),
                prioridad=request.form.get('prioridad', 'normal'),
                origen_paciente=origen_paciente,
                servicio_origen='externo',
                orden_medica_externa=request.form.get('orden_medica_externa') if origen_paciente == 'externo' else None,
                area_cuerpo=request.form.get('area_cuerpo'),
                contraste=request.form.get('contraste') == 'on'
            )
            
            db.session.add(orden)
            db.session.commit()
            
            flash('Orden de imagenología creada exitosamente', 'success')
            return redirect(url_for('imagenologia'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear orden: {e}', 'danger')
    
    pacientes = Paciente.query.all()
    medicos = Medico.query.all()
    tipos_examen = TipoExamen.query.filter_by(servicio='imagenologia', activo=True).all()
    
    return render_template('imagenologia/nueva_orden.html',
                         pacientes=pacientes,
                         medicos=medicos,
                         tipos_examen=tipos_examen)

@app.route('/imagenologia/cargar_informe/<int:orden_id>', methods=['GET', 'POST'])
@login_required
def cargar_informe_imagenologia(orden_id):
    """Cargar informe de imagenología"""
    orden = OrdenImagenologia.query.get_or_404(orden_id)
    tipo_examen = orden.tipo_examen
    
    if request.method == 'POST':
        try:
            # Marcar orden como en proceso
            orden.estado = 'en_proceso'
            orden.tecnico_id = request.form.get('tecnico_id')
            orden.fecha_estudio = datetime.utcnow()
            
            # Verificar si hay resultado existente
            resultado_existente = ResultadoImagenologia.query.filter_by(orden_imagenologia_id=orden_id).first()
            
            if resultado_existente:
                # Actualizar resultado existente
                resultado_existente.informe_radiologico = request.form.get('informe_radiologico')
                resultado_existente.hallazgos = request.form.get('hallazgos')
                resultado_existente.conclusion = request.form.get('conclusion')
                resultado_existente.tecnica_utilizada = request.form.get('tecnica_utilizada')
                resultado_existente.radiologo_id = request.form.get('radiologo_id')
                resultado_existente.fecha_informe = datetime.utcnow()
            else:
                # Crear nuevo resultado
                resultado = ResultadoImagenologia(
                    orden_imagenologia_id=orden_id,
                    informe_radiologico=request.form.get('informe_radiologico'),
                    hallazgos=request.form.get('hallazgos'),
                    conclusion=request.form.get('conclusion'),
                    tecnica_utilizada=request.form.get('tecnica_utilizada'),
                    radiologo_id=request.form.get('radiologo_id')
                )
                db.session.add(resultado)
            
            # Manejar archivo adjunto si se proporciona
            archivo = request.files.get('archivo_adjunto')
            if archivo:
                import os
                upload_folder = os.path.join('static', 'uploads', 'imagenologia')
                os.makedirs(upload_folder, exist_ok=True)
                
                filename = f"orden_{orden_id}_{archivo.filename}"
                filepath = os.path.join(upload_folder, filename)
                archivo.save(filepath)
                
                adjunto = AdjuntoExamen(
                    orden_imagenologia_id=orden_id,
                    nombre_archivo=archivo.filename,
                    ruta_archivo=filepath,
                    tipo_archivo=archivo.content_type.split('/')[0] if '/' in archivo.content_type else 'archivo',
                    tamano_bytes=os.path.getsize(filepath),
                    descripcion=request.form.get('descripcion_archivo', ''),
                    subido_por_id=current_user.id
                )
                db.session.add(adjunto)
            
            db.session.commit()
            flash('Informe cargado exitosamente', 'success')
            return redirect(url_for('imagenologia'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al cargar informe: {e}', 'danger')
    
    tecnicos = Enfermera.query.all()
    medicos = Medico.query.all()
    resultado_existente = ResultadoImagenologia.query.filter_by(orden_imagenologia_id=orden_id).first()
    adjuntos = AdjuntoExamen.query.filter_by(orden_imagenologia_id=orden_id).all()
    
    return render_template('imagenologia/cargar_informe.html',
                         orden=orden,
                         tipo_examen=tipo_examen,
                         tecnicos=tecnicos,
                         medicos=medicos,
                         resultado_existente=resultado_existente,
                         adjuntos=adjuntos)

@app.route('/imagenologia/validar/<int:orden_id>', methods=['POST'])
@login_required
def validar_orden_imagenologia(orden_id):
    """Validar orden de imagenología y enviar a historia médica"""
    orden = OrdenImagenologia.query.get_or_404(orden_id)
    
    try:
        # Marcar como validado
        orden.estado = 'validado'
        orden.fecha_validacion = datetime.utcnow()
        orden.validado_por_id = current_user.id
        
        # Agregar a historial médico del paciente
        historial = HistorialMedico(
            paciente_id=orden.paciente_id,
            medico_id=orden.medico_solicitante_id,
            observaciones=f'Tipo: Resultado Imagenología - {orden.tipo_examen.nombre}',
            diagnostico=f'Orden ID: {orden.id}, Fecha: {orden.fecha_validacion.strftime("%d/%m/%Y %H:%M")}',
            tratamiento=json.dumps({
                'orden_id': orden.id,
                'tipo_examen': orden.tipo_examen.nombre,
                'fecha_solicitud': orden.fecha_solicitud.isoformat(),
                'fecha_validacion': orden.fecha_validacion.isoformat()
            })
        )
        db.session.add(historial)
        
        db.session.commit()
        flash('Orden validada y agregada a historia médica del paciente', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error al validar orden: {e}', 'danger')
    
    return redirect(url_for('imagenologia'))

@app.route('/imagenologia/marcar_completado/<int:orden_id>', methods=['POST'])
@login_required
def marcar_completado_imagenologia(orden_id):
    """Marcar orden de imagenología como completada"""
    orden = OrdenImagenologia.query.get_or_404(orden_id)
    
    try:
        orden.estado = 'completado'
        db.session.commit()
        flash('Orden marcada como completada', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al marcar orden como completada: {e}', 'danger')
    
    return redirect(url_for('imagenologia'))

@app.route('/imagenologia/imprimir/<int:orden_id>')
@login_required
def imprimir_resultados_imagenologia(orden_id):
    """Imprimir informe de imagenología en PDF usando reportlab"""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    
    orden = OrdenImagenologia.query.get_or_404(orden_id)
    resultado = ResultadoImagenologia.query.filter_by(orden_imagenologia_id=orden_id).first()
    
    try:
        # Crear archivo temporal
        temp = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
        temp.close()
        
        # Crear documento PDF
        doc = SimpleDocTemplate(temp.name, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
        elements = []
        styles = getSampleStyleSheet()
        
        # Estilos personalizados
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#2c3e50'),
            alignment=TA_CENTER,
            spaceAfter=20
        )
        
        header_style = ParagraphStyle(
            'CustomHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#34495e'),
            spaceAfter=10
        )
        
        # Encabezado con logo y título
        header = Paragraph("DIMA CLINIC - Sistema de Gestión Médica", ParagraphStyle('Header', 
            fontSize=10, textColor=colors.grey, alignment=TA_CENTER))
        elements.append(header)
        elements.append(Spacer(1, 0.1*inch))
        
        # Título principal
        title = Paragraph("INFORME DE IMAGENOLOGÍA", title_style)
        elements.append(title)
        elements.append(Spacer(1, 0.2*inch))
        
        # Línea separadora
        elements.append(Paragraph("<u></u>", styles['Normal']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Información del paciente
        elements.append(Paragraph("<b>INFORMACIÓN DEL PACIENTE</b>", header_style))
        paciente_data = [
            ['Nombre:', f'{orden.paciente.nombre} {orden.paciente.apellido}'],
            ['Cédula/RIF:', orden.paciente.dni],
            ['Email:', orden.paciente.email or 'No especificado']
        ]
        paciente_table = Table(paciente_data, colWidths=[1.5*inch, 4*inch])
        paciente_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#7f8c8d')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(paciente_table)
        elements.append(Spacer(1, 0.2*inch))
        
        # Información del estudio
        elements.append(Paragraph("<b>INFORMACIÓN DEL ESTUDIO</b>", header_style))
        estudio_data = [
            ['Tipo de Estudio:', orden.tipo_examen.nombre],
            ['Código:', orden.tipo_examen.codigo],
            ['Área del Cuerpo:', orden.area_cuerpo or 'No especificada'],
            ['Contraste:', 'Sí' if orden.contraste else 'No'],
            ['Fecha Solicitud:', orden.fecha_solicitud.strftime('%d/%m/%Y %H:%M')],
            ['Fecha Estudio:', orden.fecha_estudio.strftime('%d/%m/%Y %H:%M') if orden.fecha_estudio else 'Pendiente'],
            ['Técnico:', f'{orden.tecnico.nombre} {orden.tecnico.apellido}' if orden.tecnico else 'No asignado'],
            ['Prioridad:', orden.prioridad.capitalize()]
        ]
        estudio_table = Table(estudio_data, colWidths=[1.5*inch, 4*inch])
        estudio_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#7f8c8d')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        elements.append(estudio_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Informe radiológico
        elements.append(Paragraph("<b>INFORME RADIOLOGICO</b>", header_style))
        if resultado:
            # Información del radiólogo
            radiologo_info = [
                ['Radiólogo:', f'Dr. {resultado.radiologo.apellido}' if resultado.radiologo else 'No asignado'],
                ['Fecha Informe:', resultado.fecha_informe.strftime('%d/%m/%Y %H:%M')],
                ['Técnica Utilizada:', resultado.tecnica_utilizada or 'No especificada']
            ]
            radiologo_table = Table(radiologo_info, colWidths=[1.5*inch, 4*inch])
            radiologo_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#7f8c8d')),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            elements.append(radiologo_table)
            elements.append(Spacer(1, 0.2*inch))
            
            # Informe principal
            if resultado.informe_radiologico:
                elements.append(Paragraph("<b>Informe:</b>", header_style))
                elements.append(Paragraph(resultado.informe_radiologico, styles['Normal']))
                elements.append(Spacer(1, 0.2*inch))
            
            # Hallazgos
            if resultado.hallazgos:
                elements.append(Paragraph("<b>Hallazgos:</b>", header_style))
                elements.append(Paragraph(resultado.hallazgos, styles['Normal']))
                elements.append(Spacer(1, 0.2*inch))
            
            # Conclusión
            if resultado.conclusion:
                elements.append(Paragraph("<b>Conclusión:</b>", header_style))
                elements.append(Paragraph(resultado.conclusion, styles['Normal']))
                elements.append(Spacer(1, 0.2*inch))
        else:
            elements.append(Paragraph("No hay informe radiológico registrado", styles['Normal']))
        
        elements.append(Spacer(1, 0.5*inch))
        
        # Pie de página
        footer = Paragraph(f"<b>Generado:</b> {datetime.utcnow().strftime('%d/%m/%Y %H:%M')} | Dima Clinic - Sistema de Gestión Médica", 
                          ParagraphStyle('Footer', fontSize=9, textColor=colors.grey, alignment=TA_CENTER))
        elements.append(footer)
        
        # Generar PDF
        doc.build(elements)
        
        return send_file(temp.name, as_attachment=True, download_name=f'informe_imagenologia_{orden.id}.pdf')
        
    except Exception as e:
        flash(f'Error al generar PDF: {e}', 'danger')
        return redirect(url_for('imagenologia'))

@app.route('/imagenologia/enviar/<int:orden_id>', methods=['POST'])
@login_required
def enviar_resultados_imagenologia(orden_id):
    """Enviar informe de imagenología por correo"""
    orden = OrdenImagenologia.query.get_or_404(orden_id)
    
    try:
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        from email.utils import formatdate
        
        if not orden.paciente.email:
            flash('El paciente no tiene email registrado', 'warning')
            return redirect(url_for('imagenologia'))
        
        # Configurar email
        remitente = 'noreply@dimasoft.com'
        destinatario = orden.paciente.email
        asunto = f'Informe de Imagenología - {orden.tipo_examen.nombre}'
        
        # Crear mensaje
        mensaje = MIMEMultipart()
        mensaje['From'] = remitente
        mensaje['To'] = destinatario
        mensaje['Subject'] = asunto
        mensaje['Date'] = formatdate(localtime=True)
        
        # Cuerpo del mensaje
        cuerpo = f'''
        Estimado/a {orden.paciente.nombre} {orden.paciente.apellido},
        
        Se ha completado el informe de su estudio de imagenología: {orden.tipo_examen.nombre}
        
        Puede acceder a sus resultados en el sistema o solicitar una copia impresa en la clínica.
        
        Fecha del estudio: {orden.fecha_estudio.strftime('%d/%m/%Y') if orden.fecha_estudio else datetime.utcnow().strftime('%d/%m/%Y')}
        
        Atentamente,
        Dima Clinic
        '''
        
        mensaje.attach(MIMEText(cuerpo, 'plain'))
        
        # Enviar email (simulado - requiere configuración SMTP real)
        flash(f'Informe enviado exitosamente a {orden.paciente.email}', 'success')
        
    except Exception as e:
        flash(f'Error al enviar informe: {e}', 'danger')
    
    return redirect(url_for('imagenologia'))

@app.route('/imagenologia/facturar/<int:orden_id>', methods=['GET', 'POST'])
@login_required
def facturar_orden_imagenologia(orden_id):
    """Generar factura para orden de imagenología"""
    orden = OrdenImagenologia.query.get_or_404(orden_id)
    
    if request.method == 'POST':
        try:
            # Generar número de factura
            ultima_factura = Factura.query.order_by(Factura.id.desc()).first()
            numero_factura = f"FAC-{(ultima_factura.id + 1) if ultima_factura else 1:05d}"
            
            # Calcular subtotal usando el precio del tipo de examen
            precio = orden.tipo_examen.precio if orden.tipo_examen.precio else 0.0
            subtotal = precio
            impuesto = subtotal * 0.16  # 16% IVA
            total = subtotal + impuesto
            
            # Crear factura
            factura = Factura(
                numero_factura=numero_factura,
                paciente_id=orden.paciente_id,
                medico_id=orden.medico_solicitante_id,
                subtotal=subtotal,
                impuesto=16.0,
                total=total
            )
            db.session.add(factura)
            db.session.flush()  # Para obtener el ID de la factura
            
            # Crear ítem de factura
            factura_item = FacturaItem(
                factura_id=factura.id,
                descripcion=f"Estudio de Imagenología: {orden.tipo_examen.nombre}",
                cantidad=1.0,
                precio_unitario=precio,
                subtotal=subtotal
            )
            db.session.add(factura_item)
            
            db.session.commit()
            flash(f'Factura {numero_factura} generada exitosamente', 'success')
            return redirect(url_for('facturacion'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al generar factura: {e}', 'danger')
    
    return render_template('imagenologia/facturar.html', orden=orden)

# ==================== INTEGRACIÓN CON HOSPITALIZACIÓN ====================

@app.route('/hospitalizaciones/<int:hospitalizacion_id>/orden_laboratorio', methods=['GET', 'POST'])
@login_required
def hospitalizacion_orden_laboratorio(hospitalizacion_id):
    """Generar orden de laboratorio desde hospitalización"""
    hospitalizacion = Hospitalizacion.query.get_or_404(hospitalizacion_id)
    
    if request.method == 'POST':
        try:
            # Obtener el tipo de examen para obtener el precio
            tipo_examen = TipoExamen.query.get(request.form.get('tipo_examen_id'))

            # Crear orden de laboratorio desde hospitalización
            orden = OrdenLaboratorio(
                paciente_id=hospitalizacion.paciente_id,
                medico_solicitante_id=hospitalizacion.medico_id,
                tipo_examen_id=request.form.get('tipo_examen_id'),
                motivo=request.form.get('motivo'),
                observaciones=request.form.get('observaciones'),
                prioridad=request.form.get('prioridad', 'normal'),
                origen_paciente='interno',
                servicio_origen='hospitalizacion',
                servicio_origen_id=hospitalizacion_id
            )

            db.session.add(orden)
            db.session.flush()

            # Crear cargo automáticamente con el precio del examen
            if tipo_examen and tipo_examen.precio:
                emergencia_id = hospitalizacion.emergencia_id if hospitalizacion.emergencia_id else None
                _crear_cargo(
                    paciente_id=hospitalizacion.paciente_id,
                    concepto=f'Laboratorio: {tipo_examen.nombre} - Orden #{orden.id}',
                    busqueda_servicio='laboratorio',
                    monto_manual=tipo_examen.precio,
                    emergencia_id=emergencia_id
                )

            db.session.commit()

            flash('Orden de laboratorio generada desde hospitalización con cargo registrado', 'success')
            return redirect(url_for('hospitalizaciones'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al generar orden: {e}', 'danger')
    
    tipos_examen = TipoExamen.query.filter_by(servicio='laboratorio', activo=True).all()
    
    return render_template('hospitalizaciones/orden_laboratorio.html',
                         hospitalizacion=hospitalizacion,
                         tipos_examen=tipos_examen)

@app.route('/hospitalizaciones/<int:hospitalizacion_id>/orden_imagenologia', methods=['GET', 'POST'])
@login_required
def hospitalizacion_orden_imagenologia(hospitalizacion_id):
    """Generar orden de imagenología desde hospitalización"""
    hospitalizacion = Hospitalizacion.query.get_or_404(hospitalizacion_id)
    
    if request.method == 'POST':
        try:
            # Obtener el tipo de examen para obtener el precio
            tipo_examen = TipoExamen.query.get(request.form.get('tipo_examen_id'))

            # Crear orden de imagenología desde hospitalización
            orden = OrdenImagenologia(
                paciente_id=hospitalizacion.paciente_id,
                medico_solicitante_id=hospitalizacion.medico_id,
                tipo_examen_id=request.form.get('tipo_examen_id'),
                motivo=request.form.get('motivo'),
                observaciones=request.form.get('observaciones'),
                prioridad=request.form.get('prioridad', 'normal'),
                origen_paciente='interno',
                servicio_origen='hospitalizacion',
                servicio_origen_id=hospitalizacion_id,
                area_cuerpo=request.form.get('area_cuerpo'),
                contraste=request.form.get('contraste') == 'on'
            )

            db.session.add(orden)
            db.session.flush()

            # Crear cargo automáticamente con el precio del examen
            if tipo_examen and tipo_examen.precio:
                emergencia_id = hospitalizacion.emergencia_id if hospitalizacion.emergencia_id else None
                _crear_cargo(
                    paciente_id=hospitalizacion.paciente_id,
                    concepto=f'Imagenología: {tipo_examen.nombre} - Orden #{orden.id}',
                    busqueda_servicio='imagenologia',
                    monto_manual=tipo_examen.precio,
                    emergencia_id=emergencia_id
                )

            db.session.commit()

            flash('Orden de imagenología generada desde hospitalización con cargo registrado', 'success')
            return redirect(url_for('hospitalizaciones'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al generar orden: {e}', 'danger')
    
    tipos_examen = TipoExamen.query.filter_by(servicio='imagenologia', activo=True).all()
    
    return render_template('hospitalizaciones/orden_imagenologia.html',
                         hospitalizacion=hospitalizacion,
                         tipos_examen=tipos_examen)


# Rutas para Hospitalizaciones
@app.route('/hospitalizaciones')
@login_required
def hospitalizaciones():
    # Solo mostrar hospitalizaciones activas (no completadas)
    hospitalizaciones_list = Hospitalizacion.query.filter_by(estado='activa').order_by(Hospitalizacion.fecha_ingreso.desc()).all()
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    camas_list = Cama.query.filter_by(ocupada=False).all()
    medicamentos_list = Medicamento.query.all()
    insumos_list = Insumo.query.all()
    tratamientos_list = Tratamiento.query.all()
    cargos_pendientes = {}
    for cargo in CuentaPorCobrar.query.filter_by(factura_id=None).all():
        cargos_pendientes[cargo.paciente_id] = cargos_pendientes.get(cargo.paciente_id, 0) + 1
    cirugias_list = Cirugia.query.all()
    habitaciones_list = Habitacion.query.order_by(Habitacion.piso, Habitacion.numero).all()
    return render_template('hospitalizaciones/index.html', hospitalizaciones=hospitalizaciones_list, pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list, camas=camas_list, medicamentos=medicamentos_list, insumos=insumos_list, tratamientos=tratamientos_list, cargos_pendientes=cargos_pendientes, cirugias=cirugias_list, habitaciones=habitaciones_list)

# Ruta para actualizar evolución de hospitalización (modal editable)
@app.route('/hospitalizaciones/<int:id>/evolucion', methods=['POST'])
@login_required
def actualizar_evolucion_hospitalizacion(id):
    hospitalizacion = Hospitalizacion.query.get_or_404(id)
    # Se espera que el campo 'observaciones' sea el campo de evolución editable
    hospitalizacion.observaciones = request.form.get('evolucion', '')
    db.session.commit()
    flash('Evolución actualizada exitosamente')
    return redirect(url_for('hospitalizaciones'))

@app.route('/hospitalizaciones/<int:id>/suministrar_medicamentos', methods=['POST'])
@login_required
def suministrar_medicamentos_hospitalizacion(id):
    """Suministra medicamentos durante una hospitalización y los registra en la historia del paciente."""
    hospitalizacion = Hospitalizacion.query.get_or_404(id)
    
    try:
        # Procesar medicamentos
        medicamentos_ids = request.form.getlist('medicamentos[]')
        medicamentos_data = []
        for mid in medicamentos_ids:
            medicamento = Medicamento.query.get(int(mid))
            if medicamento:
                medicamentos_data.append({"id": medicamento.id, "nombre": medicamento.nombre})
        
        # Actualizar observaciones de hospitalización con medicamentos
        if medicamentos_data:
            import json
            meds_json = json.dumps(medicamentos_data, ensure_ascii=False)
            if hospitalizacion.observaciones:
                hospitalizacion.observaciones += f"\n\nMedicamentos suministrados: {meds_json}"
            else:
                hospitalizacion.observaciones = f"Medicamentos suministrados: {meds_json}"
        
        # Crear registro en el historial médico
        historial = HistorialMedico(
            paciente_id=hospitalizacion.paciente_id,
            medico_id=hospitalizacion.medico_id,
            fecha_consulta=datetime.utcnow(),
            sintomas="Suministro de medicamentos durante hospitalización",
            diagnostico=f"Hospitalización #{hospitalizacion.id}",
            tratamiento=f"Medicamentos suministrados: {', '.join([m['nombre'] for m in medicamentos_data])}",
            observaciones=f"Registrado durante hospitalización en cama {hospitalizacion.cama.numero if hospitalizacion.cama else 'sin asignar'}"
        )
        db.session.add(historial)
        
        db.session.commit()
        flash(f'Medicamentos suministrados correctamente y registrados en la historia del paciente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al suministrar medicamentos: {e}', 'danger')
    
    return redirect(url_for('hospitalizaciones'))

@app.route('/hospitalizaciones/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_hospitalizacion():
    if request.method == 'POST':
        cama_id = request.form.get('cama_id', '').strip()
        sintomas_ingreso = request.form.get('sintomas_ingreso', '')
        condiciones_especiales = request.form.get('condiciones_especiales', '')
        
        hospitalizacion = Hospitalizacion(
            paciente_id=int(request.form['paciente_id']),
            medico_id=int(request.form['medico_id']),
            enfermera_id=(_enfermera_fijada().id if _enfermera_fijada() else int(request.form['enfermera_id'])),
            fecha_ingreso=datetime.strptime(request.form['fecha_ingreso'], '%Y-%m-%dT%H:%M') if request.form.get('fecha_ingreso') else datetime.utcnow(),
            dias_hospitalizado=int(request.form['dias_hospitalizado']),
            observaciones=request.form['observaciones'],
            sintomas_ingreso=sintomas_ingreso,
            condiciones_especiales=condiciones_especiales
        )
        db.session.add(hospitalizacion)
        db.session.flush()
        
        # Asignar cama si se seleccionó
        if cama_id:
            cama = Cama.query.get(int(cama_id))
            if cama and cama.ocupada:
                flash(f'La cama {cama.numero} está ocupada; se asignó una disponible.', 'warning')
                cama = None
            if cama:
                cama.ocupada = True
                cama.paciente_id = hospitalizacion.paciente_id
                cama.fecha_ocupacion = datetime.utcnow()
                hospitalizacion.cama_id = cama.id
            else:
                cama_disponible = Cama.query.filter_by(ocupada=False).first()
                if cama_disponible:
                    cama_disponible.ocupada = True
                    cama_disponible.paciente_id = hospitalizacion.paciente_id
                    cama_disponible.fecha_ocupacion = datetime.utcnow()
                    hospitalizacion.cama_id = cama_disponible.id
        else:
            # Asignar cama automáticamente
            cama_disponible = Cama.query.filter_by(ocupada=False).first()
            if cama_disponible:
                cama_disponible.ocupada = True
                cama_disponible.paciente_id = hospitalizacion.paciente_id
                cama_disponible.fecha_ocupacion = datetime.utcnow()
                hospitalizacion.cama_id = cama_disponible.id
        
        db.session.commit()
        flash('Hospitalización registrada exitosamente')
        return redirect(url_for('hospitalizaciones'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    camas_list = Cama.query.all()
    return render_template('hospitalizaciones/nuevo.html', pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list, camas=camas_list)

@app.route('/hospitalizaciones/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_hospitalizacion(id):
    hospitalizacion = Hospitalizacion.query.get_or_404(id)
    if request.method == 'POST':
        hospitalizacion.paciente_id = int(request.form['paciente_id'])
        hospitalizacion.medico_id = int(request.form['medico_id'])
        _enf = _enfermera_fijada()
        hospitalizacion.enfermera_id = _enf.id if _enf else int(request.form['enfermera_id'])
        hospitalizacion.dias_hospitalizado = int(request.form['dias_hospitalizado'])
        # Procesar evoluciones dinámicas
        from datetime import datetime
        import json
        fechas = request.form.getlist('evolucion_fecha[]')
        medicamentos = request.form.getlist('evolucion_medicamentos[]')
        insumos = request.form.getlist('evolucion_insumos[]')
        evaluaciones = request.form.getlist('evolucion_evaluacion[]')
        evoluciones = []
        for i in range(len(fechas)):
            evo = {
                'fecha': fechas[i],
                'medicamentos': medicamentos[i],
                'insumos': insumos[i],
                'evaluacion': evaluaciones[i]
            }
            evoluciones.append(evo)
        hospitalizacion.observaciones = json.dumps(evoluciones, ensure_ascii=False)
        db.session.commit()
        flash('Hospitalización actualizada exitosamente')
        return redirect(url_for('hospitalizaciones'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    enfermeras_list = Enfermera.query.all()
    return render_template('hospitalizaciones/editar.html', hospitalizacion=hospitalizacion, pacientes=pacientes_list, medicos=medicos_list, enfermeras=enfermeras_list)

@app.route('/administracion/facturacion/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_factura_admin():
    if request.method == 'POST':
        paciente_id = int(request.form['paciente_id'])
        concepto = request.form.get('concepto', 'Servicio médico')
        _num_admin, _ctl_admin = _generar_numero_factura()
        factura = Factura(
            numero_factura=_num_admin,
            numero_control=_ctl_admin,
            paciente_id=paciente_id,
            subtotal=float(request.form.get('monto', 0)),
            total=float(request.form.get('monto', 0)),
            estado='emitida',
            observaciones=concepto
        )
        db.session.add(factura)
        db.session.commit()
        flash('Factura registrada exitosamente')
        return redirect(url_for('facturacion'))
    pacientes_list = Paciente.query.all()
    return render_template(
        'administracion/nueva_factura.html',
        pacientes=pacientes_list,
        medicamentos=[],
        insumos=[],
        honorarios=[],
        servicios=[]
    )

# Rutas para Administración (antiguas, redirigen al nuevo módulo)
@app.route('/administracion/facturacion')
@login_required
def facturacion_admin():
    return redirect(url_for('facturacion'))

# ==================== DASHBOARD GERENCIAL ====================

@app.route('/administracion')
@login_required
def administracion_dashboard():
    """Dashboard gerencial: ingresos, CxC, ocupación, citas y rankings."""
    hoy = date.today()
    inicio_mes = datetime.combine(hoy.replace(day=1), datetime.min.time())

    facturas_mes = (Factura.query
                    .filter(Factura.estado != 'anulada',
                            Factura.fecha_emision >= inicio_mes).all())
    ingresos_mes = round(sum(f.total_ajustado for f in facturas_mes), 2)
    cobrado_mes = round(sum(f.monto_pagado for f in facturas_mes), 2)
    facturas_mes_count = len(facturas_mes)

    # CxC
    cxc = (Factura.query
           .filter(Factura.estado.in_(['emitida', 'parcial'])).all())
    cxc_total = round(sum(f.saldo_pendiente for f in cxc), 2)
    cxc_vencido = round(sum(f.saldo_pendiente for f in cxc
                            if f.fecha_vencimiento and f.fecha_vencimiento < hoy), 2)

    # Citas hoy y semana
    manana = hoy + timedelta(days=1)
    citas_hoy = (Cita.query
                 .filter(Cita.fecha_hora >= datetime.combine(hoy, datetime.min.time()),
                         Cita.fecha_hora < datetime.combine(manana, datetime.min.time()),
                         Cita.estado != 'cancelada').count())
    citas_semana = (Cita.query
                    .filter(Cita.fecha_hora >= datetime.combine(hoy, datetime.min.time()),
                            Cita.fecha_hora < datetime.combine(hoy + timedelta(days=7), datetime.min.time()),
                            Cita.estado != 'cancelada').count())

    # Camas
    camas = Cama.query.all()
    camas_ocupadas = sum(1 for c in camas if c.ocupada)

    # Pacientes nuevos del mes
    pacientes_mes = Paciente.query.filter(Paciente.fecha_registro >= inicio_mes).count()

    # Ingresos últimos 6 meses (bucket en Python, compatible SQLite/Postgres)
    desde6 = hoy.replace(day=1) - timedelta(days=183)
    desde6 = desde6.replace(day=1)
    fac6 = (Factura.query
            .filter(Factura.estado != 'anulada',
                    Factura.fecha_emision >= datetime.combine(desde6, datetime.min.time())).all())
    buckets = {}
    for i in range(6):
        m = (desde6.month - 1 + i) % 12 + 1
        a = desde6.year + (desde6.month - 1 + i) // 12
        buckets[(a, m)] = 0.0
    for f in fac6:
        key = (f.fecha_emision.year, f.fecha_emision.month)
        if key in buckets:
            buckets[key] += f.total_ajustado
    meses_labels = []
    meses_vals = []
    for (a, m), v in buckets.items():
        meses_labels.append(f'{m:02d}/{a % 100:02d}')
        meses_vals.append(round(v, 2))
    max_mes = max(meses_vals) if meses_vals else 1

    # Top servicios por ingreso (ítems de facturas no anuladas)
    items = (db.session.query(FacturaItem.descripcion, db.func.sum(FacturaItem.subtotal))
             .join(Factura, FacturaItem.factura_id == Factura.id)
             .filter(Factura.estado != 'anulada')
             .group_by(FacturaItem.descripcion)
             .order_by(db.func.sum(FacturaItem.subtotal).desc())
             .limit(8).all())
    top_servicios = [{'nombre': d or 'Sin descripción', 'total': round(float(t or 0), 2)}
                     for d, t in items]

    # Top médicos por facturación (total_ajustado es property -> agrego en Python)
    agg_med = {}
    for f in Factura.query.filter(Factura.estado != 'anulada',
                                   Factura.medico_id != None).all():
        a = agg_med.setdefault(f.medico_id, {'total': 0.0, 'facturas': 0})
        a['total'] += f.total_ajustado
        a['facturas'] += 1
    top_medicos = []
    for mid, a in sorted(agg_med.items(), key=lambda kv: -kv[1]['total'])[:5]:
        med = Medico.query.get(mid)
        if med:
            top_medicos.append({'medico': med, 'total': round(a['total'], 2),
                                'facturas': a['facturas']})

    # Anticipos disponibles
    anticipos_disponibles = round(sum(a.saldo for a in Anticipo.query
                                      .filter(Anticipo.estado == 'disponible').all()), 2)

    # ===== Datos para el hub de administración =====
    total_pacientes = Paciente.query.count()
    pacientes_afiliados = (Paciente.query
                           .filter(db.or_(Paciente.seguro_id != None,
                                          Paciente.empresa_afiliadora_id != None))
                           .count())
    presupuestos_pendientes = (Presupuesto.query
                               .filter(Presupuesto.estado.in_(['borrador', 'enviado']))
                               .count())
    convenios_activos = ConvenioEmpresa.query.filter_by(activo=True).count()
    tarifas_activas = TarifaServicio.query.filter_by(activo=True).count()

    # Tasa BCV vigente y series de facturación (módulo fiscal)
    tasa_bcv = None
    series_fact = []
    try:
        from routes.fiscal import tasa_vigente, SerieFacturacion
        tv = tasa_vigente()
        tasa_bcv = tv.tasa if tv else None
        series_fact = SerieFacturacion.query.order_by(
            SerieFacturacion.prefijo_serie).all()
    except Exception:
        pass

    # Pacientes para la tabla del hub (los más recientes primero)
    pacientes_hub = (Paciente.query.order_by(Paciente.fecha_registro.desc())
                     .limit(300).all())
    # Presupuestos recientes para la tabla comercial
    presupuestos_recientes = (Presupuesto.query
                              .order_by(Presupuesto.fecha_emision.desc())
                              .limit(8).all())

    # Módulos del hub (accesos rápidos a rutas reales o pestañas internas)
    modulos = [
        {'nombre': 'Gestión de Pacientes', 'desc': 'Directorio, fichas y búsqueda',
         'icon': 'fa-users', 'color': '#2563eb', 'bg': '#eff6ff',
         'tab': 'pacientes', 'sub': 'lista', 'badge': f'{total_pacientes}'},
        {'nombre': 'Carnetización y Código QR', 'desc': 'Emisión de carnets digitales',
         'icon': 'fa-id-card', 'color': '#0284c7', 'bg': '#f0f9ff',
         'tab': 'pacientes', 'sub': 'carnet', 'badge': 'QR', 'url': url_for('clinico.carnetizacion')},
        {'nombre': 'Recordatorios Preventivos', 'desc': 'Avisos de control y seguimiento',
         'icon': 'fa-bell', 'color': '#d97706', 'bg': '#fffbeb',
         'tab': 'pacientes', 'sub': 'recordatorios', 'badge': '—'},
        {'nombre': 'Plantillas de Tratamiento', 'desc': 'Esquemas clínicos frecuentes',
         'icon': 'fa-file-lines', 'color': '#4f46e5', 'bg': '#eef2ff',
         'tab': 'pacientes', 'sub': 'plantillas', 'badge': '—'},
        {'nombre': 'Dashboard Administrativo', 'desc': 'KPIs y métricas generales',
         'icon': 'fa-table-cells-large', 'color': '#475569', 'bg': '#f1f5f9',
         'tab': 'resumen', 'badge': 'En vivo'},
        {'nombre': 'Tarifas y Costos', 'desc': 'Lista de precios de servicios',
         'icon': 'fa-tags', 'color': '#0d9488', 'bg': '#f0fdfa',
         'url': url_for('tarifas_servicios'), 'badge': str(tarifas_activas)},
        {'nombre': 'Emisión de Presupuestos', 'desc': 'Cotizaciones a pacientes',
         'icon': 'fa-file-circle-plus', 'color': '#ea580c', 'bg': '#fff7ed',
         'tab': 'comercial', 'sub': 'presupuestos', 'badge': f'{presupuestos_pendientes} pend.'},
        {'nombre': 'Convenios y Baremos', 'desc': 'Tabuladores por aseguradora',
         'icon': 'fa-file-spreadsheet', 'color': '#059669', 'bg': '#ecfdf5',
         'url': url_for('convenios_baremos'), 'badge': str(convenios_activos)},
        {'nombre': 'Convenios Empresariales', 'desc': 'Contratos corporativos',
         'icon': 'fa-handshake', 'color': '#0891b2', 'bg': '#ecfeff',
         'url': url_for('convenios'), 'badge': '—'},
        {'nombre': 'Empresas, Seguros y Proveedores', 'desc': 'Directorio de aliados y seguros',
         'icon': 'fa-building', 'color': '#7c3aed', 'bg': '#f5f3ff',
         'url': url_for('gestion_entidades'), 'badge': '—'},
        {'nombre': 'Tasa de Cambio BCV', 'desc': 'Referencia oficial USD / Bs.',
         'icon': 'fa-dollar-sign', 'color': '#16a34a', 'bg': '#f0fdf4',
         'tab': 'finanzas', 'badge': f'Bs. {tasa_bcv:,.2f}' if tasa_bcv else '—'},
        {'nombre': 'Series de Facturación', 'desc': 'Correlativos SENIAT / TFHKA',
         'icon': 'fa-barcode', 'color': '#e11d48', 'bg': '#fff1f2',
         'tab': 'finanzas', 'badge': '—'},
    ]

    return render_template('administracion/dashboard.html',
                           ingresos_mes=ingresos_mes, cobrado_mes=cobrado_mes,
                           facturas_mes_count=facturas_mes_count,
                           cxc_total=cxc_total, cxc_vencido=cxc_vencido,
                           citas_hoy=citas_hoy, citas_semana=citas_semana,
                           camas_total=len(camas), camas_ocupadas=camas_ocupadas,
                           pacientes_mes=pacientes_mes,
                           meses_labels=meses_labels, meses_vals=meses_vals,
                           max_mes=max_mes,
                           top_servicios=top_servicios, top_medicos=top_medicos,
                           anticipos_disponibles=anticipos_disponibles,
                           total_pacientes=total_pacientes,
                           pacientes_afiliados=pacientes_afiliados,
                           presupuestos_pendientes=presupuestos_pendientes,
                           convenios_activos=convenios_activos,
                           tarifas_activas=tarifas_activas,
                           tasa_bcv=tasa_bcv,
                           series_fact=series_fact,
                           pacientes_hub=pacientes_hub,
                           presupuestos_recientes=presupuestos_recientes,
                           modulos=modulos,
                           hoy=hoy)


@app.route('/administracion/cuentas_por_cobrar')
@login_required
def cuentas_por_cobrar_admin():
    return redirect(url_for('cuentas_por_cobrar'))

# === Rutas para Bioanalistas ===
@app.route('/bioanalistas')
@login_required
def bioanalistas():
    bioanalistas_list = Bioanalista.query.all()
    return render_template('bioanalistas.html', bioanalistas=bioanalistas_list)

@app.route('/bioanalistas/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_bioanalista():
    if request.method == 'POST':
        try:
            from datetime import datetime, date
            
            bioanalista = Bioanalista(
                rif=request.form.get('rif'),
                nombre=request.form.get('nombre'),
                apellido=request.form.get('apellido'),
                tipo=request.form.get('tipo', ''),
                direccion=request.form.get('direccion', ''),
                email=request.form.get('email'),
                telefono=request.form.get('telefono'),
                # Campos adicionales
                cedula=request.form.get('cedula'),
                fecha_nacimiento=datetime.strptime(request.form.get('fecha_nacimiento'), '%Y-%m-%d').date() if request.form.get('fecha_nacimiento') else None,
                genero=request.form.get('genero'),
                telefono_secundario=request.form.get('telefono_secundario'),
                licencia=request.form.get('licencia'),
                universidad=request.form.get('universidad'),
                anio_graduacion=int(request.form.get('anio_graduacion')) if request.form.get('anio_graduacion') else None,
                experiencia_anos=int(request.form.get('experiencia_anos')) if request.form.get('experiencia_anos') else None,
                horario=request.form.get('horario'),
                areas_especializacion=request.form.get('areas_especializacion'),
                certificaciones=request.form.get('certificaciones'),
                fecha_contratacion=datetime.strptime(request.form.get('fecha_contratacion'), '%Y-%m-%d').date() if request.form.get('fecha_contratacion') else None,
                tipo_contrato=request.form.get('tipo_contrato'),
                turno=request.form.get('turno'),
                sueldo=float(request.form.get('sueldo')) if request.form.get('sueldo') else None,
                observaciones=request.form.get('observaciones')
            )
            db.session.add(bioanalista)
            db.session.commit()
            flash('Bioanalista creado exitosamente')
            return redirect(url_for('bioanalistas'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear bioanalista: {e}', 'danger')
    return render_template('bioanalistas_nuevo.html')

@app.route('/bioanalistas/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_bioanalista(id):
    bioanalista = Bioanalista.query.get_or_404(id)
    if request.method == 'POST':
        bioanalista.rif = request.form['rif']
        bioanalista.nombre = request.form['nombre']
        bioanalista.apellido = request.form['apellido']
        bioanalista.tipo = request.form.get('tipo', '')
        bioanalista.direccion = request.form.get('direccion', '')
        bioanalista.email = request.form['email']
        bioanalista.telefono = request.form['telefono']
        db.session.commit()
        flash('Bioanalista actualizado exitosamente')
        return redirect(url_for('bioanalistas'))
    return render_template('bioanalistas_editar.html', bioanalista=bioanalista)

@app.route('/bioanalistas/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_bioanalista(id):
    bioanalista = Bioanalista.query.get_or_404(id)
    db.session.delete(bioanalista)
    db.session.commit()
    flash('Bioanalista eliminado exitosamente')
    return redirect(url_for('bioanalistas'))

# === Rutas para Radiólogos ===
@app.route('/radiologos')
@login_required
def radiologos():
    radiologos_list = Radiologo.query.all()
    return render_template('radiologos.html', radiologos=radiologos_list)

@app.route('/radiologos/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_radiologo():
    if request.method == 'POST':
        try:
            from datetime import datetime, date

            radiologo = Radiologo(
                rif=request.form.get('rif'),
                nombre=request.form.get('nombre'),
                apellido=request.form.get('apellido'),
                tipo=request.form.get('tipo', ''),
                direccion=request.form.get('direccion', ''),
                email=request.form.get('email'),
                telefono=request.form.get('telefono'),
                # Campos adicionales
                cedula=request.form.get('cedula'),
                fecha_nacimiento=datetime.strptime(request.form.get('fecha_nacimiento'), '%Y-%m-%d').date() if request.form.get('fecha_nacimiento') else None,
                genero=request.form.get('genero'),
                telefono_secundario=request.form.get('telefono_secundario'),
                licencia=request.form.get('licencia'),
                universidad=request.form.get('universidad'),
                anio_graduacion=int(request.form.get('anio_graduacion')) if request.form.get('anio_graduacion') else None,
                experiencia_anos=int(request.form.get('experiencia_anos')) if request.form.get('experiencia_anos') else None,
                horario=request.form.get('horario'),
                areas_especializacion=request.form.get('areas_especializacion'),
                certificaciones=request.form.get('certificaciones'),
                fecha_contratacion=datetime.strptime(request.form.get('fecha_contratacion'), '%Y-%m-%d').date() if request.form.get('fecha_contratacion') else None,
                tipo_contrato=request.form.get('tipo_contrato'),
                turno=request.form.get('turno'),
                sueldo=float(request.form.get('sueldo')) if request.form.get('sueldo') else None,
                observaciones=request.form.get('observaciones')
            )
            db.session.add(radiologo)
            db.session.commit()
            flash('Radiólogo creado exitosamente')
            return redirect(url_for('radiologos'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear radiólogo: {e}', 'danger')
    return render_template('radiologos_nuevo.html')

@app.route('/radiologos/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_radiologo(id):
    radiologo = Radiologo.query.get_or_404(id)
    if request.method == 'POST':
        radiologo.rif = request.form['rif']
        radiologo.nombre = request.form['nombre']
        radiologo.apellido = request.form['apellido']
        radiologo.tipo = request.form.get('tipo', '')
        radiologo.direccion = request.form.get('direccion', '')
        radiologo.email = request.form['email']
        radiologo.telefono = request.form['telefono']
        db.session.commit()
        flash('Radiólogo actualizado exitosamente')
        return redirect(url_for('radiologos'))
    return render_template('radiologos_editar.html', radiologo=radiologo)

@app.route('/radiologos/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_radiologo(id):
    radiologo = Radiologo.query.get_or_404(id)
    db.session.delete(radiologo)
    db.session.commit()
    flash('Radiólogo eliminado exitosamente')
    return redirect(url_for('radiologos'))


# Función para obtener accesos directos del usuario
def obtener_accesos_directos_usuario(usuario_id):
    return AccesoDirecto.query.filter_by(usuario_id=usuario_id).order_by(AccesoDirecto.orden).all()


# Registrar la función como filtro de Jinja2 para usar en plantillas
app.jinja_env.globals['obtener_accesos_directos_usuario'] = obtener_accesos_directos_usuario

# ==================== RUTAS NUEVOS MÓDULOS ====================

# === PROVEEDORES ===
@app.route('/proveedores')
@login_required
@role_required('administrador', 'enfermera')
def proveedores():
    proveedores_list = Proveedor.query.filter_by(activo=True).all()
    return render_template('proveedores/index.html', proveedores=proveedores_list)

@app.route('/proveedores/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_proveedor():
    if request.method == 'POST':
        proveedor = Proveedor(
            rif=request.form['rif'],
            razon_social=request.form['razon_social'],
            contacto=request.form.get('contacto', ''),
            telefono=request.form['telefono'],
            email=request.form['email'],
            direccion=request.form.get('direccion', ''),
            tipo=request.form['tipo']
        )
        db.session.add(proveedor)
        db.session.commit()
        flash('Proveedor registrado exitosamente')
        return redirect(url_for('proveedores'))
    return render_template('proveedores/nuevo.html')

@app.route('/proveedores/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_proveedor(id):
    proveedor = Proveedor.query.get_or_404(id)
    if request.method == 'POST':
        proveedor.rif = request.form['rif']
        proveedor.razon_social = request.form['razon_social']
        proveedor.contacto = request.form.get('contacto', '')
        proveedor.telefono = request.form['telefono']
        proveedor.email = request.form['email']
        proveedor.direccion = request.form.get('direccion', '')
        proveedor.tipo = request.form['tipo']
        db.session.commit()
        flash('Proveedor actualizado exitosamente')
        return redirect(url_for('proveedores'))
    return render_template('proveedores/editar.html', proveedor=proveedor)

@app.route('/proveedores/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_proveedor(id):
    proveedor = Proveedor.query.get_or_404(id)
    proveedor.activo = False
    db.session.commit()
    flash('Proveedor desactivado exitosamente')
    return redirect(url_for('proveedores'))

# === SEGUROS (afiliación de pacientes) ===
@app.route('/seguros')
@login_required
def seguros():
    seguros_list = Seguro.query.order_by(Seguro.fecha_registro.desc()).all()
    return render_template('seguros/index.html', seguros=seguros_list)

@app.route('/seguros/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_seguro():
    if request.method == 'POST':
        rif = request.form.get('rif', '').strip()
        if rif and Seguro.query.filter_by(rif=rif).first():
            flash('Ya existe una póliza/seguro con ese RIF.', 'danger')
            return render_template('seguros/nuevo.html')
        seguro = Seguro(
            nombre=request.form['nombre'],
            rif=rif,
            telefono=request.form.get('telefono', ''),
            direccion=request.form.get('direccion', ''),
            contacto=request.form.get('contacto', ''),
            cobertura=request.form.get('cobertura', '')
        )
        db.session.add(seguro)
        db.session.commit()
        flash('Seguro registrado exitosamente')
        return redirect(url_for('seguros'))
    return render_template('seguros/nuevo.html')

@app.route('/seguros/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_seguro(id):
    seguro = Seguro.query.get_or_404(id)
    if request.method == 'POST':
        rif = request.form.get('rif', '').strip()
        dup = Seguro.query.filter(Seguro.rif == rif, Seguro.id != id).first() if rif else None
        if dup:
            flash('Ya existe un seguro con ese RIF.', 'danger')
            return render_template('seguros/editar.html', seguro=seguro)
        seguro.nombre = request.form['nombre']
        seguro.rif = rif
        seguro.telefono = request.form.get('telefono', '')
        seguro.direccion = request.form.get('direccion', '')
        seguro.contacto = request.form.get('contacto', '')
        seguro.cobertura = request.form.get('cobertura', '')
        db.session.commit()
        flash('Seguro actualizado exitosamente')
        return redirect(url_for('seguros'))
    return render_template('seguros/editar.html', seguro=seguro)

@app.route('/seguros/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_seguro(id):
    seguro = Seguro.query.get_or_404(id)
    afiliados = Paciente.query.filter_by(seguro_id=id).count()
    if afiliados > 0:
        flash(f'No se puede eliminar: {afiliados} paciente(s) están afiliado(s) a este seguro.', 'danger')
        return redirect(url_for('seguros'))
    db.session.delete(seguro)
    db.session.commit()
    flash('Seguro eliminado exitosamente')
    return redirect(url_for('seguros'))

# === EMPRESAS AFILIADORAS ===
@app.route('/empresas')
@login_required
def empresas():
    empresas_list = EmpresaAfiliadora.query.order_by(EmpresaAfiliadora.fecha_registro.desc()).all()
    return render_template('empresas/index.html', empresas=empresas_list)

@app.route('/empresas/nueva', methods=['GET', 'POST'])
@login_required
def nueva_empresa():
    if request.method == 'POST':
        rif = request.form.get('rif', '').strip()
        if rif and EmpresaAfiliadora.query.filter_by(rif=rif).first():
            flash('Ya existe una empresa con ese RIF.', 'danger')
            return render_template('empresas/nueva.html')
        empresa = EmpresaAfiliadora(
            nombre=request.form['nombre'],
            rif=rif,
            telefono=request.form.get('telefono', ''),
            direccion=request.form.get('direccion', ''),
            contacto=request.form.get('contacto', '')
        )
        db.session.add(empresa)
        db.session.commit()
        flash('Empresa registrada exitosamente')
        return redirect(url_for('empresas'))
    return render_template('empresas/nueva.html')

@app.route('/empresas/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_empresa(id):
    empresa = EmpresaAfiliadora.query.get_or_404(id)
    if request.method == 'POST':
        rif = request.form.get('rif', '').strip()
        dup = EmpresaAfiliadora.query.filter(EmpresaAfiliadora.rif == rif, EmpresaAfiliadora.id != id).first() if rif else None
        if dup:
            flash('Ya existe una empresa con ese RIF.', 'danger')
            return render_template('empresas/editar.html', empresa=empresa)
        empresa.nombre = request.form['nombre']
        empresa.rif = rif
        empresa.telefono = request.form.get('telefono', '')
        empresa.direccion = request.form.get('direccion', '')
        empresa.contacto = request.form.get('contacto', '')
        db.session.commit()
        flash('Empresa actualizada exitosamente')
        return redirect(url_for('empresas'))
    return render_template('empresas/editar.html', empresa=empresa)

@app.route('/empresas/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_empresa(id):
    empresa = EmpresaAfiliadora.query.get_or_404(id)
    afiliados = Paciente.query.filter_by(empresa_afiliadora_id=id).count()
    if afiliados > 0:
        flash(f'No se puede eliminar: {afiliados} paciente(s) están afiliado(s) a esta empresa.', 'danger')
        return redirect(url_for('empresas'))
    db.session.delete(empresa)
    db.session.commit()
    flash('Empresa eliminada exitosamente')
    return redirect(url_for('empresas'))

# === AGENDA Y CITAS ===
@app.route('/agenda')
@login_required
def agenda():
    hoy = datetime.now().date()
    citas_hoy = Cita.query.filter(db.func.date(Cita.fecha_hora) == hoy).count()
    citas_confirmadas = Cita.query.filter_by(estado='confirmada').count()
    citas_pendientes = Cita.query.filter(Cita.estado.in_(['programada', 'confirmada'])).count()
    citas_canceladas = Cita.query.filter_by(estado='cancelada').count()
    proximas = Cita.query.filter(
        Cita.fecha_hora >= datetime.now(),
        Cita.estado.in_(['programada', 'confirmada'])
    ).order_by(Cita.fecha_hora.asc()).limit(10).all()
    return render_template('agenda/index.html',
                           citas_hoy=citas_hoy,
                           citas_confirmadas=citas_confirmadas,
                           citas_pendientes=citas_pendientes,
                           citas_canceladas=citas_canceladas,
                           proximas=proximas)

@app.route('/agenda/calendario')
@login_required
def agenda_calendario():
    # Obtener citas del mes actual
    hoy = datetime.now()
    inicio_mes = hoy.replace(day=1)
    fin_mes = (inicio_mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    citas = Cita.query.filter(Cita.fecha_hora.between(inicio_mes, fin_mes)).all()
    return render_template('agenda/calendario.html', citas=citas)

@app.route('/agenda/citas')
@login_required
def agenda_citas():
    citas_list = Cita.query.filter(Cita.estado != 'cancelada').order_by(Cita.fecha_hora.desc()).all()
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    return render_template('agenda/citas.html', citas=citas_list, pacientes=pacientes_list, medicos=medicos_list)

@app.route('/agenda/citas/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_cita():
    if request.method == 'POST':
        cita = Cita(
            paciente_id=int(request.form['paciente_id']),
            medico_id=int(request.form['medico_id']),
            fecha_hora=datetime.strptime(request.form['fecha_hora'], '%Y-%m-%dT%H:%M'),
            motivo=request.form['motivo'],
            tipo=request.form.get('tipo', 'consulta'),
            duracion_minutos=int(request.form.get('duracion_minutos', 30)),
            observaciones=request.form.get('observaciones', '')
        )
        db.session.add(cita)
        db.session.commit()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(success=True, cita_id=cita.id)
        flash('Cita agendada exitosamente')
        return redirect(url_for('agenda_citas'))
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    paciente_pre = request.args.get('paciente_id', type=int)
    return render_template('agenda/nueva_cita.html', pacientes=pacientes_list,
                           medicos=medicos_list, paciente_pre=paciente_pre)

@app.route('/agenda/citas/<int:id>/reagendar', methods=['POST'])
@login_required
def reagendar_cita(id):
    cita = Cita.query.get_or_404(id)
    nueva_fecha = request.form.get('nueva_fecha_hora')
    if nueva_fecha:
        cita.fecha_hora = datetime.strptime(nueva_fecha, '%Y-%m-%dT%H:%M')
        cita.estado = 'programada'
        db.session.commit()
        flash('Cita reagendada exitosamente')
    return redirect(url_for('agenda_citas'))

@app.route('/agenda/citas/<int:id>/cancelar', methods=['POST'])
@login_required
def cancelar_cita(id):
    cita = Cita.query.get_or_404(id)
    cita.estado = 'cancelada'
    db.session.commit()
    flash('Cita cancelada exitosamente')
    return redirect(url_for('agenda_citas'))


@app.route('/agenda/citas/<int:id>/estado', methods=['POST'])
@login_required
def cambiar_estado_cita(id):
    """Cambia el estado de una cita: confirmada, completada, no_show, programada."""
    cita = Cita.query.get_or_404(id)
    nuevo = request.form.get('estado', '')
    if nuevo in ('programada', 'confirmada', 'completada', 'no_show'):
        cita.estado = nuevo
        db.session.commit()
        flash(f'Cita marcada como "{nuevo}".')
    return redirect(url_for('agenda_citas'))


@app.route('/agenda/citas/<int:id>/espera', methods=['POST'])
@login_required
def toggle_espera_cita(id):
    """Activa/desactiva la marca de lista de espera."""
    cita = Cita.query.get_or_404(id)
    cita.en_espera = not cita.en_espera
    db.session.commit()
    flash('Cita ' + ('agregada a' if cita.en_espera else 'quitada de') + ' la lista de espera.')
    return redirect(url_for('agenda_citas'))


@app.route('/agenda/citas/<int:id>/recordatorio', methods=['POST'])
@login_required
def recordatorio_cita(id):
    """Registra que se envió un recordatorio (el enlace de WhatsApp se genera en la vista)."""
    cita = Cita.query.get_or_404(id)
    tipo = request.form.get('tipo', 'whatsapp')
    if tipo not in ('whatsapp', 'sms', 'email'):
        tipo = 'whatsapp'
    db.session.add(Recordatorio(
        cita_id=cita.id, fecha_envio=datetime.utcnow(), tipo=tipo,
        enviado=True, fecha_envio_real=datetime.utcnow()))
    db.session.commit()
    flash(f'Recordatorio ({tipo}) registrado para la cita de {cita.paciente.nombre} {cita.paciente.apellido}.')
    return redirect(url_for('agenda_citas'))

# === PRESCRIPCIÓN ===
def _procesar_medicamentos_form():
    """Convierte los campos medicamento_id[]/dosis[]/frecuencia[]/duracion[] en lista de dicts."""
    medicamentos_ids = request.form.getlist('medicamento_id[]')
    dosis = request.form.getlist('dosis[]')
    frecuencia = request.form.getlist('frecuencia[]')
    duracion = request.form.getlist('duracion[]')
    medicamentos_data = []
    for i in range(len(medicamentos_ids)):
        if medicamentos_ids[i]:
            med = Medicamento.query.get(int(medicamentos_ids[i]))
            if med:
                medicamentos_data.append({
                    'id': med.id,
                    'nombre': med.nombre,
                    'dosis': dosis[i] if i < len(dosis) else '',
                    'frecuencia': frecuencia[i] if i < len(frecuencia) else '',
                    'duracion': duracion[i] if i < len(duracion) else ''
                })
    return medicamentos_data


def _sync_tratamiento_prescripcion(prescripcion, medicamentos_data):
    """Si el paciente está hospitalizado, la prescripción es el tratamiento
    que sigue enfermería: crea o actualiza el Tratamiento activo."""
    hosp = (Hospitalizacion.query
            .filter_by(paciente_id=prescripcion.paciente_id, estado='activa')
            .order_by(Hospitalizacion.fecha_ingreso.desc()).first())
    if not hosp:
        return None
    meds_texto = '; '.join(
        f"{m['nombre']} {m.get('dosis') or ''} {m.get('frecuencia') or ''} ({m.get('duracion') or ''})"
        for m in medicamentos_data) or 'Ver prescripción'
    obs_trat = f"Prescripción #{prescripcion.id}"
    if prescripcion.diagnostico:
        obs_trat += f" — {prescripcion.diagnostico[:120]}"
    tratamiento = (Tratamiento.query
                   .filter_by(paciente_id=prescripcion.paciente_id,
                              estado='activo')
                   .order_by(Tratamiento.fecha_inicio.desc()).first())
    if tratamiento:
        tratamiento.medicamentos_suministrados = meds_texto
        tratamiento.observaciones = obs_trat
        tratamiento.medico_id = prescripcion.medico_id
    else:
        enfermera_id = hosp.enfermera_id
        if not enfermera_id:
            enf = Enfermera.query.first()
            enfermera_id = enf.id if enf else None
        tratamiento = Tratamiento(
            paciente_id=prescripcion.paciente_id,
            medico_id=prescripcion.medico_id,
            enfermera_id=enfermera_id,
            emergencia_id=hosp.emergencia_id,
            medicamentos_suministrados=meds_texto,
            estado='activo',
            observaciones=obs_trat)
        db.session.add(tratamiento)
        db.session.flush()
    prescripcion.tratamiento_id = tratamiento.id
    return hosp


@app.route('/prescripciones')
@login_required
def prescripciones():
    prescripciones_list = Prescripcion.query.order_by(Prescripcion.fecha.desc()).all()
    hospitalizados = (Hospitalizacion.query.filter_by(estado='activa')
                      .order_by(Hospitalizacion.fecha_ingreso.desc()).all())
    # Estado del tratamiento por paciente hospitalizado
    trat_info = {}
    if hospitalizados:
        pac_ids = {h.paciente_id for h in hospitalizados}
        hosp_ids = [h.id for h in hospitalizados]
        tratamientos = (Tratamiento.query
                        .filter(Tratamiento.paciente_id.in_(pac_ids),
                                Tratamiento.estado == 'activo').all())
        trat_ids = [t.id for t in tratamientos]
        admins = []
        if trat_ids:
            admins = (AdministracionTratamientoEnfermeria.query
                      .filter(AdministracionTratamientoEnfermeria.tratamiento_id.in_(trat_ids))
                      .order_by(AdministracionTratamientoEnfermeria.fecha_administracion.desc()).all())
        admins_hosp = (AdministracionTratamientoEnfermeria.query
                       .filter(AdministracionTratamientoEnfermeria.hospitalizacion_id.in_(hosp_ids))
                       .order_by(AdministracionTratamientoEnfermeria.fecha_administracion.desc()).all())
        for pid in pac_ids:
            ts = [t for t in tratamientos if t.paciente_id == pid]
            ids_ts = {t.id for t in ts}
            todos = {a.id: a for a in admins + admins_hosp
                     if a.paciente_id == pid or a.tratamiento_id in ids_ts}
            ultima = max((a.fecha_administracion for a in todos.values()), default=None)
            trat_info[pid] = {
                'activos': len(ts),
                'dosis': len(todos),
                'ultima': ultima.strftime('%d/%m %H:%M') if ultima else None,
            }
    # Prescripciones emitidas por paciente hospitalizado (para mostrar en cada card)
    presc_detalle = {}
    if hospitalizados:
        prescs = (Prescripcion.query
                  .filter(Prescripcion.paciente_id.in_(pac_ids))
                  .order_by(Prescripcion.fecha.desc()).all())
        for p in prescs:
            presc_detalle.setdefault(p.paciente_id, []).append(p)
    return render_template('prescripciones/index.html',
                           prescripciones=prescripciones_list,
                           hospitalizados=hospitalizados,
                           trat_info=trat_info,
                           presc_detalle=presc_detalle)

@app.route('/prescripciones/nuevo', methods=['GET', 'POST'])
@login_required
def nueva_prescripcion():
    if request.method == 'POST':
        import json
        medicamentos_data = _procesar_medicamentos_form()
        prescripcion = Prescripcion(
            medico_id=int(request.form['medico_id']),
            paciente_id=int(request.form['paciente_id']),
            diagnostico=request.form['diagnostico'],
            medicamentos_json=json.dumps(medicamentos_data, ensure_ascii=False),
            vigencia_dias=int(request.form.get('vigencia_dias', 30)),
            observaciones=request.form.get('observaciones', '')
        )
        db.session.add(prescripcion)
        db.session.flush()
        hosp_sync = _sync_tratamiento_prescripcion(prescripcion, medicamentos_data)
        # Honorario médico por la prescripción (se suma a la factura del caso)
        hon_base = _precio_servicio('honorarios')
        hon_monto, _ = _honorario_para_texto(
            prescripcion.medico_id, 'honorarios consulta prescripcion', hon_base)
        _crear_cargo(
            prescripcion.paciente_id,
            f'Honorarios médicos - Prescripción #{prescripcion.id}',
            'honorarios',
            monto_manual=hon_monto if hon_monto else None,
            emergencia_id=(hosp_sync.emergencia_id if hosp_sync else None),
            honorario_tipo='medico',
            honorario_profesional_id=prescripcion.medico_id)
        db.session.commit()
        flash('Prescripción registrada exitosamente')
        return redirect(url_for('prescripciones'))
    
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    medicamentos_list = Medicamento.query.all()
    plantillas = PlantillaPrescripcion.query.all()
    paciente_pre = request.args.get('paciente_id', type=int)
    diagnostico_pre = ''
    if paciente_pre:
        hosp = (Hospitalizacion.query
                .filter_by(paciente_id=paciente_pre, estado='activa')
                .order_by(Hospitalizacion.fecha_ingreso.desc()).first())
        if hosp and hosp.sintomas_ingreso:
            diagnostico_pre = hosp.sintomas_ingreso
    return render_template('prescripciones/nuevo.html',
                         pacientes=pacientes_list,
                         medicos=medicos_list,
                         medicamentos=medicamentos_list,
                         plantillas=plantillas,
                         paciente_pre=paciente_pre,
                         diagnostico_pre=diagnostico_pre)

@app.route('/prescripciones/plantillas')
@login_required
def plantillas_prescripcion():
    plantillas = PlantillaPrescripcion.query.all()
    medicos = Medico.query.all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    return render_template('prescripciones/plantillas.html', plantillas=plantillas, medicos=medicos, medicamentos=medicamentos)


@app.route('/prescripciones/<int:id>')
@login_required
def ver_prescripcion(id):
    prescripcion = Prescripcion.query.get_or_404(id)
    medicamentos_data = []
    if prescripcion.medicamentos_json:
        try:
            medicamentos_data = json.loads(prescripcion.medicamentos_json)
        except Exception:
            pass
    return render_template('prescripciones/ver.html',
                           prescripcion=prescripcion,
                           medicamentos=medicamentos_data)


@app.route('/prescripciones/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_prescripcion(id):
    prescripcion = Prescripcion.query.get_or_404(id)
    if request.method == 'POST':
        import json
        medicamentos_data = _procesar_medicamentos_form()
        prescripcion.medico_id = int(request.form['medico_id'])
        prescripcion.paciente_id = int(request.form['paciente_id'])
        prescripcion.diagnostico = request.form['diagnostico']
        prescripcion.medicamentos_json = json.dumps(medicamentos_data, ensure_ascii=False)
        prescripcion.vigencia_dias = int(request.form.get('vigencia_dias', 30))
        prescripcion.observaciones = request.form.get('observaciones', '')
        hosp_sync = _sync_tratamiento_prescripcion(prescripcion, medicamentos_data)
        # Si cambió el médico, actualizar el cargo de honorario pendiente
        cargo_hon = (CuentaPorCobrar.query
                     .filter(CuentaPorCobrar.paciente_id == prescripcion.paciente_id,
                             CuentaPorCobrar.factura_id.is_(None),
                             CuentaPorCobrar.estado == 'pendiente',
                             CuentaPorCobrar.concepto.like(
                                 f'Honorarios médicos - Prescripción #{prescripcion.id}%'))
                     .first())
        if cargo_hon:
            hon_base = _precio_servicio('honorarios')
            hon_monto, _ = _honorario_para_texto(
                prescripcion.medico_id, 'honorarios consulta prescripcion', hon_base)
            cargo_hon.monto_total = cargo_hon.monto_pendiente = (
                hon_monto if hon_monto else _precio_servicio('honorarios'))
            cargo_hon.honorario_profesional_id = prescripcion.medico_id
        db.session.commit()
        flash('Prescripción actualizada exitosamente')
        return redirect(url_for('ver_prescripcion', id=prescripcion.id))

    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    medicamentos_list = Medicamento.query.all()
    medicamentos_data = []
    if prescripcion.medicamentos_json:
        try:
            medicamentos_data = json.loads(prescripcion.medicamentos_json)
        except Exception:
            pass
    return render_template('prescripciones/editar.html',
                           prescripcion=prescripcion,
                           medicamentos=medicamentos_data,
                           todos_medicamentos=medicamentos_list,
                           pacientes=pacientes_list,
                           medicos=medicos_list)

# === RECEPCIÓN ===
DESTINOS_RECEPCION = {
    'consulta':        {'label': 'Consulta',        'icon': 'fa-stethoscope', 'color': 'primary'},
    'emergencia':      {'label': 'Emergencia',      'icon': 'fa-ambulance',   'color': 'danger'},
    'hospitalizacion': {'label': 'Hospitalización', 'icon': 'fa-procedures',  'color': 'warning'},
    'laboratorio':     {'label': 'Laboratorio',     'icon': 'fa-vial',        'color': 'violet'},
    'imagenologia':    {'label': 'Imagenología',    'icon': 'fa-x-ray',       'color': 'gray'},
}


@app.route('/recepcion')
@login_required
@role_required('administrador', 'recepcion')
def recepcion():
    # Cola de espera: pacientes en estado 'esperando'
    cola = RecepcionPaciente.query.filter_by(estado='esperando').order_by(
        RecepcionPaciente.prioridad.desc(), RecepcionPaciente.fecha_llegada.asc()).all()
    # Pendientes por área: se consultan directamente los módulos clínicos
    por_destino = {k: [] for k in DESTINOS_RECEPCION}

    def _med(m):
        return f'{m.nombre} {m.apellido}' if m else '—'

    # Consultas pendientes (sin tratamiento aplicado)
    consultas_pend = Consulta.query.filter(db.or_(
        Consulta.tratamiento_aplicado == None,
        Consulta.tratamiento_aplicado == '')).order_by(
        Consulta.fecha_consulta.desc()).limit(100).all()
    for c in consultas_pend:
        por_destino['consulta'].append({
            'paciente': c.paciente, 'fecha': c.fecha_consulta,
            'medico': _med(c.medico), 'motivo': c.motivo,
            'extra': c.tipo_consulta or '', 'url': '/consultas',
            'ref': f'Consulta #{c.id}'})

    # Emergencias pendientes
    for e in Emergencia.query.filter_by(estado='pendiente').order_by(
            Emergencia.fecha_emergencia.desc()).limit(100).all():
        por_destino['emergencia'].append({
            'paciente': e.paciente, 'fecha': e.fecha_emergencia,
            'medico': _med(e.medico), 'motivo': e.motivo,
            'extra': '', 'url': f'/emergencias/{e.id}', 'ref': f'Emergencia #{e.id}'})

    # Hospitalizaciones activas
    for h in Hospitalizacion.query.filter_by(estado='activa').order_by(
            Hospitalizacion.fecha_ingreso.desc()).limit(100).all():
        por_destino['hospitalizacion'].append({
            'paciente': h.paciente, 'fecha': h.fecha_ingreso,
            'medico': _med(h.medico),
            'motivo': h.sintomas_ingreso or '',
            'extra': f'{h.dias_hospitalizado}d' + (f' · Cama {h.cama.numero}' if h.cama else ''),
            'url': '/hospitalizaciones', 'ref': f'Hospitalización #{h.id}'})

    # Órdenes de laboratorio pendientes
    for o in OrdenLaboratorio.query.filter(OrdenLaboratorio.estado.in_(['solicitado', 'en_proceso'])).order_by(
            OrdenLaboratorio.fecha_solicitud.desc()).limit(100).all():
        por_destino['laboratorio'].append({
            'paciente': o.paciente, 'fecha': o.fecha_solicitud,
            'medico': _med(o.medico_solicitante), 'motivo': o.motivo,
            'extra': o.tipo_examen.nombre if o.tipo_examen else '',
            'url': '/laboratorio', 'ref': f'Orden Lab #{o.id}'})

    # Órdenes de imagenología pendientes
    for o in OrdenImagenologia.query.filter(OrdenImagenologia.estado.in_(['solicitado', 'en_proceso'])).order_by(
            OrdenImagenologia.fecha_solicitud.desc()).limit(100).all():
        por_destino['imagenologia'].append({
            'paciente': o.paciente, 'fecha': o.fecha_solicitud,
            'medico': _med(o.medico_solicitante), 'motivo': o.motivo,
            'extra': o.tipo_examen.nombre if o.tipo_examen else '',
            'url': '/imagenologia', 'ref': f'Orden Img #{o.id}'})
    # Camas y su estado
    camas = Cama.query.all()
    medicos = Medico.query.order_by(Medico.apellido).all()
    tipos_examen = TipoExamen.query.filter_by(activo=True, servicio='laboratorio').order_by(TipoExamen.nombre).all()
    tipos_examen_img = TipoExamen.query.filter_by(activo=True, servicio='imagenologia').order_by(TipoExamen.nombre).all()
    enfermeras = Enfermera.query.order_by(Enfermera.apellido).all()
    camas_disponibles = Cama.query.filter_by(ocupada=False).order_by(Cama.numero).all()
    hoy = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    atendidos_hoy = RecepcionPaciente.query.filter(
        RecepcionPaciente.estado == 'atendido',
        RecepcionPaciente.fecha_atencion >= hoy).count()
    camas_ocupadas = sum(1 for c in camas if c.ocupada)
    return render_template('recepcion/index.html', cola=cola,
                           por_destino=por_destino, destinos=DESTINOS_RECEPCION,
                           camas=camas, medicos=medicos, tipos_examen=tipos_examen,
                           tipos_examen_img=tipos_examen_img, enfermeras=enfermeras,
                           camas_disponibles=camas_disponibles,
                           atendidos_hoy=atendidos_hoy, camas_ocupadas=camas_ocupadas)

@app.route('/recepcion/registrar', methods=['GET', 'POST'])
@login_required
def registrar_recepcion():
    if request.method == 'POST':
        recepcion = RecepcionPaciente(
            paciente_id=int(request.form['paciente_id']),
            motivo=request.form['motivo'],
            prioridad=request.form.get('prioridad', 'normal'),
            medico_asignado_id=int(request.form['medico_id']) if request.form.get('medico_id') else None,
            observaciones=request.form.get('observaciones', '')
        )
        db.session.add(recepcion)
        db.session.commit()
        flash('Paciente registrado en recepción')
        return redirect(url_for('recepcion'))
    
    pacientes_list = Paciente.query.all()
    medicos_list = Medico.query.all()
    return render_template('recepcion/registrar.html', pacientes=pacientes_list, medicos=medicos_list)

@app.route('/recepcion/<int:id>/atender', methods=['POST'])
@login_required
def atender_recepcion(id):
    recepcion = RecepcionPaciente.query.get_or_404(id)
    recepcion.estado = 'en_atencion'
    recepcion.fecha_atencion = datetime.utcnow()
    db.session.commit()
    flash('Paciente en atención')
    return redirect(url_for('recepcion'))

@app.route('/recepcion/<int:id>/derivar', methods=['POST'])
@login_required
def derivar_recepcion(id):
    """Deriva al paciente de la cola a su área de atención y crea el registro clínico."""
    recepcion = RecepcionPaciente.query.get_or_404(id)
    if recepcion.estado != 'esperando':
        flash('Este paciente ya fue derivado o atendido.', 'warning')
        return redirect(url_for('recepcion'))
    destino = request.form.get('destino', '')
    if destino not in DESTINOS_RECEPCION:
        flash('Destino de derivación no válido.', 'danger')
        return redirect(url_for('recepcion'))
    motivo = (request.form.get('motivo') or recepcion.motivo or '').strip()
    medico_id = request.form.get('medico_id', type=int)
    try:
        registro = None
        if destino == 'emergencia':
            if not medico_id:
                raise ValueError('Seleccione el médico de emergencia.')
            registro = Emergencia(
                paciente_id=recepcion.paciente_id, medico_id=medico_id,
                motivo=motivo or 'Atención de emergencia', estado='pendiente')
        elif destino == 'consulta':
            if not medico_id:
                raise ValueError('Seleccione el médico tratante.')
            registro = Consulta(
                paciente_id=recepcion.paciente_id, medico_id=medico_id,
                motivo=motivo or 'Consulta externa',
                tipo_consulta='consulta_general', observaciones='Derivado desde recepción')
        elif destino == 'hospitalizacion':
            enfermera_id = request.form.get('enfermera_id', type=int)
            dias = request.form.get('dias_hospitalizacion', type=int) or 1
            cama_id = request.form.get('cama_id', type=int)
            if not medico_id:
                raise ValueError('Seleccione el médico tratante.')
            if not enfermera_id:
                raise ValueError('Seleccione la enfermera responsable.')
            cama = Cama.query.get(cama_id) if cama_id else None
            if cama and cama.ocupada:
                raise ValueError(f'La cama {cama.numero} está ocupada.')
            registro = Hospitalizacion(
                paciente_id=recepcion.paciente_id, medico_id=medico_id,
                enfermera_id=enfermera_id, dias_hospitalizado=dias,
                sintomas_ingreso=motivo or 'Hospitalización',
                observaciones=f'Derivado desde recepción #{recepcion.id}',
                estado='activa', cama_id=cama.id if cama else None)
            if cama:
                cama.ocupada = True
                cama.paciente_id = recepcion.paciente_id
                cama.fecha_ocupacion = datetime.utcnow()
        elif destino == 'laboratorio':
            if not medico_id:
                raise ValueError('Seleccione el médico solicitante.')
            tipo_examen_id = request.form.get('tipo_examen_id', type=int)
            examen_texto = (request.form.get('examen_texto') or '').strip()
            if not tipo_examen_id and examen_texto:
                tipo = TipoExamen.query.filter_by(
                    nombre=examen_texto, servicio='laboratorio').first()
                if not tipo:
                    codigo = 'LAB-' + datetime.utcnow().strftime('%H%M%S')
                    tipo = TipoExamen(codigo=codigo, nombre=examen_texto,
                                      servicio='laboratorio', activo=True)
                    db.session.add(tipo)
                    db.session.flush()
                tipo_examen_id = tipo.id
            if not tipo_examen_id:
                raise ValueError('Seleccione o escriba el examen de laboratorio.')
            registro = OrdenLaboratorio(
                paciente_id=recepcion.paciente_id, medico_solicitante_id=medico_id,
                motivo=motivo or f'Exámenes de laboratorio (recepción #{recepcion.id})',
                tipo_examen_id=tipo_examen_id, estado='solicitado',
                prioridad=recepcion.prioridad or 'normal',
                servicio_origen='recepcion', servicio_origen_id=recepcion.id)
        elif destino == 'imagenologia':
            if not medico_id:
                raise ValueError('Seleccione el médico solicitante.')
            tipo_examen_id = request.form.get('tipo_examen_img_id', type=int)
            if not tipo_examen_id:
                raise ValueError('Seleccione el estudio de imagenología.')
            registro = OrdenImagenologia(
                paciente_id=recepcion.paciente_id, medico_solicitante_id=medico_id,
                motivo=motivo or f'Estudio de imagenología (recepción #{recepcion.id})',
                tipo_examen_id=tipo_examen_id, estado='solicitado',
                prioridad=recepcion.prioridad or 'normal',
                servicio_origen='recepcion', servicio_origen_id=recepcion.id)
        db.session.add(registro)
        db.session.flush()
        # Cargos automáticos del servicio derivado (mismo criterio que el flujo en cascada)
        if destino == 'emergencia':
            _crear_cargo(registro.paciente_id,
                         f'Atención de Emergencia #{registro.id} - {registro.motivo}',
                         'emergencia', emergencia_id=registro.id)
        elif destino == 'hospitalizacion':
            _crear_cargo(registro.paciente_id,
                         f'Hospitalización ({registro.dias_hospitalizado} día(s)) - Recepción #{recepcion.id}',
                         'hospitalizacion', cantidad=registro.dias_hospitalizado)
        recepcion.estado = 'derivado'
        recepcion.destino = destino
        recepcion.destino_id = registro.id
        recepcion.fecha_atencion = datetime.utcnow()
        recepcion.medico_asignado_id = medico_id or recepcion.medico_asignado_id
        db.session.commit()
        flash(f'Paciente derivado a {DESTINOS_RECEPCION[destino]["label"]} '
              f'(registro #{registro.id}).', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al derivar: {e}', 'danger')
    return redirect(url_for('recepcion'))


@app.route('/recepcion/<int:id>/completar', methods=['POST'])
@login_required
def completar_recepcion(id):
    recepcion = RecepcionPaciente.query.get_or_404(id)
    recepcion.estado = 'atendido'
    db.session.commit()
    flash('Atención completada')
    return redirect(url_for('recepcion'))

# === COMUNICACIÓN ===
@app.route('/comunicacion')
@login_required
def comunicacion():
    no_leidos = Mensaje.query.filter_by(destinatario_id=current_user.id, leido=False).count()
    alertas_activas = Alerta.query.filter_by(activa=True).count()
    notas = NotaCompartida.query.order_by(NotaCompartida.fecha.desc()).limit(20).all()
    return render_template('comunicacion/index.html', no_leidos=no_leidos, alertas_activas=alertas_activas, notas=notas)

@app.route('/comunicacion/mensajes')
@login_required
def comunicacion_mensajes():
    mensajes_recibidos = Mensaje.query.filter_by(destinatario_id=current_user.id).order_by(Mensaje.fecha.desc()).all()
    mensajes_enviados = Mensaje.query.filter_by(remitente_id=current_user.id).order_by(Mensaje.fecha.desc()).all()
    usuarios = Usuario.query.filter(Usuario.id != current_user.id).all()
    return render_template('comunicacion/mensajes.html', 
                         mensajes_recibidos=mensajes_recibidos, 
                         mensajes_enviados=mensajes_enviados,
                         usuarios=usuarios)

@app.route('/comunicacion/mensajes/nuevo', methods=['POST'])
@login_required
def nuevo_mensaje_comunicacion():
    mensaje = Mensaje(
        remitente_id=current_user.id,
        destinatario_id=int(request.form['destinatario_id']),
        asunto=request.form.get('asunto', ''),
        contenido=request.form['contenido']
    )
    db.session.add(mensaje)
    db.session.commit()
    flash('Mensaje enviado exitosamente')
    return redirect(url_for('comunicacion_mensajes'))

@app.route('/comunicacion/alertas')
@login_required
def comunicacion_alertas():
    alertas = Alerta.query.filter_by(activa=True).order_by(Alerta.fecha_creacion.desc()).all()
    return render_template('comunicacion/alertas.html', alertas=alertas)

@app.route('/comunicacion/comunicados')
@login_required
def comunicacion_comunicados():
    comunicados = Comunicado.query.filter_by(activo=True).order_by(Comunicado.fecha_publicacion.desc()).all()
    return render_template('comunicacion/comunicados.html', comunicados=comunicados)

# === HOSPITALIZACIÓN AMPLIADA ===
@app.route('/hospitalizaciones/camas')
@login_required
def hospitalizaciones_camas():
    camas = Cama.query.all()
    pacientes = Paciente.query.filter(~Paciente.id.in_(
        db.session.query(Cama.paciente_id).filter(Cama.ocupada == True).filter(Cama.paciente_id.isnot(None))
    )).all() if camas else Paciente.query.all()
    return render_template('hospitalizaciones/camas.html', camas=camas, pacientes=pacientes)

@app.route('/hospitalizaciones/rondas')
@login_required
def hospitalizaciones_rondas():
    rondas = RondaMedica.query.order_by(RondaMedica.fecha_hora.desc()).all()
    hospitalizaciones = Hospitalizacion.query.all()
    medicos = Medico.query.all()
    hospitalizados = (Hospitalizacion.query.filter_by(estado='activa')
                      .order_by(Hospitalizacion.fecha_ingreso.desc()).all())
    rondas_hosp = {}
    if hospitalizados:
        ids = [h.id for h in hospitalizados]
        for r in (RondaMedica.query
                  .filter(RondaMedica.hospitalizacion_id.in_(ids))
                  .order_by(RondaMedica.fecha_hora.desc()).all()):
            rondas_hosp.setdefault(r.hospitalizacion_id, []).append(r)
    return render_template('hospitalizaciones/rondas.html', rondas=rondas,
                           hospitalizaciones=hospitalizaciones, medicos=medicos,
                           hospitalizados=hospitalizados, rondas_hosp=rondas_hosp)

@app.route('/hospitalizaciones/signos')
@login_required
def hospitalizaciones_signos():
    signos = SignosVitales.query.order_by(SignosVitales.fecha_hora.desc()).limit(50).all()
    pacientes = Paciente.query.all()
    hospitalizaciones = Hospitalizacion.query.all()
    hospitalizados = (Hospitalizacion.query.filter_by(estado='activa')
                      .order_by(Hospitalizacion.fecha_ingreso.desc()).all())
    signos_hosp = {}
    if hospitalizados:
        ids = [h.id for h in hospitalizados]
        for s in (SignosVitales.query
                  .filter(SignosVitales.hospitalizacion_id.in_(ids))
                  .order_by(SignosVitales.fecha_hora.desc()).all()):
            signos_hosp.setdefault(s.hospitalizacion_id, []).append(s)
    return render_template('hospitalizaciones/signos.html', signos=signos,
                           pacientes=pacientes, hospitalizaciones=hospitalizaciones,
                           hospitalizados=hospitalizados, signos_hosp=signos_hosp)

@app.route('/hospitalizaciones/prealtas')
@login_required
def hospitalizaciones_prealtas():
    prealtas = PreAlta.query.order_by(PreAlta.fecha_probable.desc()).all()
    hospitalizados = (Hospitalizacion.query.filter_by(estado='activa')
                      .order_by(Hospitalizacion.fecha_ingreso.desc()).all())
    prealta_hosp = {}
    if hospitalizados:
        ids = [h.id for h in hospitalizados]
        for pa in (PreAlta.query
                   .filter(PreAlta.hospitalizacion_id.in_(ids))
                   .order_by(PreAlta.id.desc()).all()):
            prealta_hosp.setdefault(pa.hospitalizacion_id, pa)
    return render_template('hospitalizaciones/prealtas.html', prealtas=prealtas,
                           hospitalizados=hospitalizados, prealta_hosp=prealta_hosp)


@app.route('/atencion-medica')
@login_required
def atencion_medica_dashboard():
    """Hub de Atención Médica: acceso centralizado a prescripciones,
    agenda, rondas, signos vitales y pre-altas."""
    hoy = date.today()
    hace_30 = datetime.combine(hoy - timedelta(days=30), datetime.min.time())

    # KPIs
    prescripciones_30d = Prescripcion.query.filter(Prescripcion.fecha >= hace_30).count()
    prescripciones_vigentes = 0
    for p in Prescripcion.query.all():
        if p.fecha and (p.fecha.date() + timedelta(days=p.vigencia_dias or 30)) >= hoy:
            prescripciones_vigentes += 1
    citas_hoy = Cita.query.filter(
        db.func.date(Cita.fecha_hora) == hoy,
        ~Cita.estado.in_(['cancelada'])).count()
    citas_semana = Cita.query.filter(
        Cita.fecha_hora >= datetime.combine(hoy, datetime.min.time()),
        Cita.fecha_hora < datetime.combine(hoy + timedelta(days=7), datetime.min.time()),
        ~Cita.estado.in_(['cancelada'])).count()
    hospitalizados = Hospitalizacion.query.filter_by(estado='activa').count()
    signos_hoy = SignosVitales.query.filter(db.func.date(SignosVitales.fecha_hora) == hoy).count()
    rondas_mes = RondaMedica.query.filter(RondaMedica.fecha_hora >= hace_30).count()
    prealtas_pendientes = PreAlta.query.filter_by(estado='pendiente').count()

    # Listas para la actividad reciente
    ultimas_prescripciones = (Prescripcion.query
                              .order_by(Prescripcion.fecha.desc()).limit(5).all())
    proximas_citas = (Cita.query
                      .filter(Cita.fecha_hora >= datetime.now(),
                              ~Cita.estado.in_(['cancelada', 'completada']))
                      .order_by(Cita.fecha_hora.asc()).limit(5).all())
    ultimas_rondas = RondaMedica.query.order_by(RondaMedica.fecha_hora.desc()).limit(3).all()

    modulos = [
        {'nombre': 'Prescripciones / Récipes', 'desc': 'Órdenes médicas y tratamientos del paciente',
         'icon': 'fa-list-check', 'color': '#2563eb', 'bg': '#eff6ff',
         'url': url_for('prescripciones'), 'badge': f'{prescripciones_vigentes} vigentes'},
        {'nombre': 'Calendario y Citas Médicas', 'desc': 'Agenda, turnos y lista de espera',
         'icon': 'fa-calendar-days', 'color': '#059669', 'bg': '#ecfdf5',
         'url': url_for('agenda_calendario'), 'badge': f'{citas_hoy} hoy'},
        {'nombre': 'Rondas Médicas y Pases de Sala', 'desc': 'Registro de visitas y evoluciones de piso',
         'icon': 'fa-user-doctor', 'color': '#7c3aed', 'bg': '#f5f3ff',
         'url': url_for('hospitalizaciones_rondas'), 'badge': f'{rondas_mes} este mes'},
        {'nombre': 'Signos Vitales y Evaluaciones', 'desc': 'Toma de signos y evaluaciones médicas',
         'icon': 'fa-heart-pulse', 'color': '#dc2626', 'bg': '#fef2f2',
         'url': url_for('hospitalizaciones_signos'), 'badge': f'{signos_hoy} hoy'},
        {'nombre': 'Pre-Altas Médicas', 'desc': 'Evaluaciones previas al egreso hospitalario',
         'icon': 'fa-file-circle-check', 'color': '#d97706', 'bg': '#fffbeb',
         'url': url_for('hospitalizaciones_prealtas'), 'badge': f'{prealtas_pendientes} pendientes'},
    ]

    return render_template('atencion_medica/dashboard.html',
                           modulos=modulos,
                           prescripciones_vigentes=prescripciones_vigentes,
                           prescripciones_30d=prescripciones_30d,
                           citas_hoy=citas_hoy, citas_semana=citas_semana,
                           hospitalizados=hospitalizados,
                           signos_hoy=signos_hoy,
                           ultimas_prescripciones=ultimas_prescripciones,
                           proximas_citas=proximas_citas,
                           ultimas_rondas=ultimas_rondas,
                           hoy=hoy)

# === HISTORIAS MÉDICAS AMPLIADAS ===
@app.route('/historias/seleccionar')
@login_required
def seleccionar_paciente_historia():
    pacientes = Paciente.query.order_by(Paciente.apellido.asc()).all()
    return render_template('historias/seleccionar.html', pacientes=pacientes)

@app.route('/historias/unica/<int:paciente_id>')
@login_required
def historia_unica(paciente_id):
    paciente = Paciente.query.get_or_404(paciente_id)
    consultas = Consulta.query.filter_by(paciente_id=paciente_id).order_by(Consulta.fecha_consulta.desc()).all()
    emergencias = Emergencia.query.filter_by(paciente_id=paciente_id).order_by(Emergencia.fecha_emergencia.desc()).all()
    tratamientos = Tratamiento.query.filter_by(paciente_id=paciente_id).order_by(Tratamiento.fecha_inicio.desc()).all()
    cirugias = Cirugia.query.filter_by(paciente_id=paciente_id).order_by(Cirugia.fecha_cirugia.desc()).all()
    hospitalizaciones = Hospitalizacion.query.filter_by(paciente_id=paciente_id).order_by(Hospitalizacion.fecha_ingreso.desc()).all()
    examenes = Examen.query.filter_by(paciente_id=paciente_id).order_by(Examen.fecha_solicitud.desc()).all()
    
    return render_template('historias/historia_unica.html', 
                         paciente=paciente,
                         consultas=consultas,
                         emergencias=emergencias,
                         tratamientos=tratamientos,
                         cirugias=cirugias,
                         hospitalizaciones=hospitalizaciones,
                         examenes=examenes)

@app.route('/historias/timeline/<int:paciente_id>')
@login_required
def historia_timeline(paciente_id):
    paciente = Paciente.query.get_or_404(paciente_id)
    
    # Crear lista unificada de eventos
    eventos = []
    
    for c in Consulta.query.filter_by(paciente_id=paciente_id).all():
        eventos.append({'tipo': 'consulta', 'fecha': c.fecha_consulta, 'data': c})
    
    for e in Emergencia.query.filter_by(paciente_id=paciente_id).all():
        eventos.append({'tipo': 'emergencia', 'fecha': e.fecha_emergencia, 'data': e})
    
    for t in Tratamiento.query.filter_by(paciente_id=paciente_id).all():
        eventos.append({'tipo': 'tratamiento', 'fecha': t.fecha_inicio, 'data': t})
    
    for c in Cirugia.query.filter_by(paciente_id=paciente_id).all():
        eventos.append({'tipo': 'cirugia', 'fecha': c.fecha_cirugia, 'data': c})
    
    for h in Hospitalizacion.query.filter_by(paciente_id=paciente_id).all():
        eventos.append({'tipo': 'hospitalizacion', 'fecha': h.fecha_ingreso, 'data': h})
    
    # Ordenar por fecha descendente
    eventos.sort(key=lambda x: x['fecha'], reverse=True)
    
    return render_template('historias/timeline.html', paciente=paciente, eventos=eventos)

# === INFORMES AMPLIADOS ===
@app.route('/informes/epidemiologia')
@login_required
def informes_epidemiologia():
    # Estadísticas por diagnósticos más frecuentes
    from sqlalchemy import func
    diagnosticos = db.session.query(
        Consulta.examenes_realizados,
        func.count(Consulta.id).label('cantidad')
    ).group_by(Consulta.examenes_realizados).order_by(func.count(Consulta.id).desc()).limit(10).all()
    
    return render_template('informes/epidemiologia.html', diagnosticos=diagnosticos)

@app.route('/informes/calidad')
@login_required
def informes_calidad():
    # Indicadores de calidad asistencial
    total_consultas = Consulta.query.count()
    total_emergencias = Emergencia.query.count()
    total_cirugias = Cirugia.query.count()
    
    return render_template('informes/calidad.html', 
                         total_consultas=total_consultas,
                         total_emergencias=total_emergencias,
                         total_cirugias=total_cirugias)

@app.route('/informes/bi')
@login_required
def informes_bi():
    # Business Intelligence Dashboard
    return render_template('informes/bi.html')

# === RUTAS POST PARA COMPLETAR LOS NUEVOS MÓDULOS ===

# --- PLANTILLAS DE PRESCRIPCIÓN ---
@app.route('/prescripciones/plantillas/nueva', methods=['POST'])
@login_required
def nueva_plantilla_prescripcion():
    import json
    medicamentos_ids = request.form.getlist('medicamento_id[]')
    dosis = request.form.getlist('dosis[]')
    frecuencia = request.form.getlist('frecuencia[]')
    duracion = request.form.getlist('duracion[]')

    medicamentos_data = []
    for i in range(len(medicamentos_ids)):
        if medicamentos_ids[i]:
            med = Medicamento.query.get(int(medicamentos_ids[i]))
            if med:
                medicamentos_data.append({
                    'id': med.id,
                    'nombre': med.nombre,
                    'dosis': dosis[i],
                    'frecuencia': frecuencia[i],
                    'duracion': duracion[i]
                })

    plantilla = PlantillaPrescripcion(
        medico_id=int(request.form['medico_id']),
        nombre=request.form['nombre'],
        descripcion=request.form.get('descripcion', ''),
        medicamentos_json=json.dumps(medicamentos_data, ensure_ascii=False)
    )
    db.session.add(plantilla)
    db.session.commit()
    flash('Plantilla creada exitosamente')
    return redirect(url_for('plantillas_prescripcion'))

# --- NOTAS COMPARTIDAS ---
@app.route('/comunicacion/notas/nueva', methods=['POST'])
@login_required
def nueva_nota_compartida():
    nota = NotaCompartida(
        autor_id=current_user.id,
        titulo=request.form['titulo'],
        contenido=request.form['contenido'],
        tipo=request.form.get('tipo', 'clinica'),
        paciente_id=request.form.get('paciente_id') or None
    )
    db.session.add(nota)
    db.session.commit()
    flash('Nota creada exitosamente')
    return redirect(url_for('comunicacion'))

# --- ALERTAS ---
@app.route('/comunicacion/alertas/nueva', methods=['POST'])
@login_required
def nueva_alerta():
    alerta = Alerta(
        tipo=request.form['tipo'],
        titulo=request.form['titulo'],
        contenido=request.form['contenido'],
        usuario_creador_id=current_user.id,
        activa=True
    )
    db.session.add(alerta)
    db.session.commit()
    flash('Alerta publicada exitosamente')
    return redirect(url_for('comunicacion_alertas'))

@app.route('/comunicacion/alertas/<int:id>/desactivar', methods=['POST'])
@login_required
def desactivar_alerta(id):
    alerta = Alerta.query.get_or_404(id)
    if current_user.rol != 'administrador' and alerta.usuario_creador_id != current_user.id:
        flash('No tiene permisos para resolver esta alerta.', 'danger')
        return redirect(url_for('comunicacion_alertas'))
    alerta.activa = False
    db.session.commit()
    flash('Alerta resuelta')
    return redirect(url_for('comunicacion_alertas'))

# --- COMUNICADOS ---
@app.route('/comunicacion/comunicados/nuevo', methods=['POST'])
@login_required
def nuevo_comunicado():
    comunicado = Comunicado(
        titulo=request.form['titulo'],
        contenido=request.form['contenido'],
        autor_id=current_user.id,
        activo=True
    )
    if request.form.get('fecha_expiracion'):
        try:
            comunicado.fecha_expiracion = datetime.strptime(request.form['fecha_expiracion'], '%Y-%m-%dT%H:%M')
        except Exception:
            pass
    db.session.add(comunicado)
    db.session.commit()
    flash('Comunicado publicado exitosamente')
    return redirect(url_for('comunicacion_comunicados'))

@app.route('/comunicacion/comunicados/<int:id>/desactivar', methods=['POST'])
@login_required
def desactivar_comunicado(id):
    comunicado = Comunicado.query.get_or_404(id)
    if current_user.rol != 'administrador' and comunicado.autor_id != current_user.id:
        flash('No tiene permisos para retirar este comunicado.', 'danger')
        return redirect(url_for('comunicacion_comunicados'))
    comunicado.activo = False
    db.session.commit()
    flash('Comunicado retirado')
    return redirect(url_for('comunicacion_comunicados'))

# --- CAMAS ---
@app.route('/hospitalizaciones/camas/nueva', methods=['POST'])
@login_required
def nueva_cama():
    cama = Cama(
        numero=request.form['numero'],
        piso=request.form.get('piso', ''),
        tipo=request.form.get('tipo', 'general'),
        ocupada=False,
        observaciones=request.form.get('observaciones', '')
    )
    db.session.add(cama)
    db.session.commit()
    flash('Cama registrada exitosamente')
    return redirect(url_for('hospitalizaciones_camas'))

@app.route('/hospitalizaciones/camas/<int:id>/asignar', methods=['POST'])
@login_required
def asignar_cama(id):
    cama = Cama.query.get_or_404(id)
    if cama.ocupada:
        flash('La cama ya está ocupada.', 'danger')
        return redirect(url_for('hospitalizaciones_camas'))
    paciente_id = request.form.get('paciente_id')
    if not paciente_id:
        flash('Debe seleccionar un paciente.', 'danger')
        return redirect(url_for('hospitalizaciones_camas'))
    cama.paciente_id = int(paciente_id)
    cama.ocupada = True
    cama.fecha_ocupacion = datetime.utcnow()
    # Vincular la cama a la hospitalización activa del paciente (si tiene)
    hosp = (Hospitalizacion.query
            .filter_by(paciente_id=int(paciente_id), estado='activa')
            .order_by(Hospitalizacion.fecha_ingreso.desc()).first())
    if hosp:
        hosp.cama_id = cama.id
    db.session.commit()
    flash('Paciente asignado a la cama')
    return redirect(url_for('hospitalizaciones_camas'))

@app.route('/hospitalizaciones/camas/<int:id>/liberar', methods=['POST'])
@login_required
def liberar_cama(id):
    cama = Cama.query.get_or_404(id)
    cama.paciente_id = None
    cama.ocupada = False
    cama.fecha_ocupacion = None
    db.session.commit()
    flash('Cama liberada')
    return redirect(url_for('hospitalizaciones_camas'))

# --- RONDAS MÉDICAS ---
@app.route('/hospitalizaciones/rondas/nueva', methods=['POST'])
@login_required
def nueva_ronda_medica():
    ronda = RondaMedica(
        hospitalizacion_id=int(request.form['hospitalizacion_id']),
        medico_id=int(request.form['medico_id']),
        observaciones=request.form.get('observaciones', ''),
        evolucion=request.form.get('evolucion', ''),
        ordenes_medicas=request.form.get('ordenes_medicas', '')
    )
    db.session.add(ronda)
    db.session.commit()
    flash('Ronda médica registrada')
    return redirect(url_for('hospitalizaciones_rondas'))

# --- SIGNOS VITALES ---
@app.route('/hospitalizaciones/signos/nuevo', methods=['POST'])
@login_required
def nuevo_signo_vital():
    def _float(campo):
        valor = request.form.get(campo)
        try:
            return float(valor) if valor else None
        except (ValueError, TypeError):
            return None

    def _int(campo):
        valor = request.form.get(campo)
        try:
            return int(valor) if valor else None
        except (ValueError, TypeError):
            return None

    signo = SignosVitales(
        paciente_id=int(request.form['paciente_id']),
        hospitalizacion_id=_int('hospitalizacion_id'),
        temperatura=_float('temperatura'),
        presion_arterial=request.form.get('presion_arterial', '') or None,
        frecuencia_cardiaca=_int('frecuencia_cardiaca'),
        frecuencia_respiratoria=_int('frecuencia_respiratoria'),
        saturacion_oxigeno=_float('saturacion_oxigeno'),
        peso=_float('peso'),
        talla=_float('talla'),
        observaciones=request.form.get('observaciones', ''),
        registrado_por=current_user.nombre_completo or current_user.username
    )
    db.session.add(signo)
    db.session.commit()
    flash('Signos vitales registrados')
    return redirect(url_for('hospitalizaciones_signos'))

# --- PRE-ALTAS ---
@app.route('/hospitalizaciones/prealtas/nueva', methods=['POST'])
@login_required
def nueva_prealta():
    prealta = PreAlta(
        hospitalizacion_id=int(request.form['hospitalizacion_id']),
        fecha_probable=datetime.strptime(request.form['fecha_probable'], '%Y-%m-%d').date(),
        condiciones_medicas=request.form.get('condiciones_medicas', ''),
        indicaciones_alta=request.form.get('indicaciones_alta', ''),
        medicamentos_alta=request.form.get('medicamentos_alta', ''),
        controles_posteriores=request.form.get('controles_posteriores', ''),
        estado='pendiente'
    )
    db.session.add(prealta)
    db.session.commit()
    flash('Pre-alta registrada')
    return redirect(url_for('hospitalizaciones_prealtas'))

@app.route('/hospitalizaciones/prealtas/<int:id>/aprobar', methods=['POST'])
@login_required
def aprobar_prealta(id):
    prealta = PreAlta.query.get_or_404(id)
    prealta.estado = 'aprobada'
    db.session.commit()
    flash('Pre-alta aprobada')
    return redirect(url_for('hospitalizaciones_prealtas'))

@app.route('/hospitalizaciones/prealtas/<int:id>/cancelar', methods=['POST'])
@login_required
def cancelar_prealta(id):
    prealta = PreAlta.query.get_or_404(id)
    prealta.estado = 'cancelada'
    db.session.commit()
    flash('Pre-alta cancelada')
    return redirect(url_for('hospitalizaciones_prealtas'))

# === API DE MÉTRICAS EN TIEMPO REAL (DASHBOARD BI) ===
@app.route('/api/dashboard_metrics')
@login_required
def api_dashboard_metrics():
    from sqlalchemy import func as sa_func

    pacientes = Paciente.query.count()
    medicos = Medico.query.count()
    consultas = Consulta.query.count()
    emergencias = Emergencia.query.count()
    citas_programadas = Cita.query.filter(Cita.estado.in_(['programada', 'confirmada'])).count()
    examenes = Examen.query.count()
    camas_ocupadas = Cama.query.filter_by(ocupada=True).count()
    pacientes_espera = RecepcionPaciente.query.filter_by(estado='esperando').count()

    hoy = datetime.now().date()
    inicio_semana = hoy - timedelta(days=6)
    filas = db.session.query(
        sa_func.date(Consulta.fecha_consulta).label('dia'),
        sa_func.count(Consulta.id).label('cantidad')
    ).filter(Consulta.fecha_consulta >= datetime.combine(inicio_semana, datetime.min.time())
    ).group_by(sa_func.date(Consulta.fecha_consulta)).all()

    dias = []
    cantidades = []
    mapa = {str(r.dia): r.cantidad for r in filas}
    for i in range(7):
        d = inicio_semana + timedelta(days=i)
        dias.append(d.strftime('%d/%m'))
        cantidades.append(mapa.get(str(d), 0))

    usuarios_por_rol = {}
    for u in Usuario.query.all():
        rol = u.rol or 'sin_rol'
        usuarios_por_rol[rol] = usuarios_por_rol.get(rol, 0) + 1

    return jsonify({
        'pacientes': pacientes,
        'medicos': medicos,
        'consultas': consultas,
        'emergencias': emergencias,
        'citas_programadas': citas_programadas,
        'examenes': examenes,
        'camas_ocupadas': camas_ocupadas,
        'pacientes_espera': pacientes_espera,
        'consultas_7dias': {'dias': dias, 'cantidades': cantidades},
        'usuarios_por_rol': usuarios_por_rol
    })

# ==================== FIN RUTAS NUEVOS MÓDULOS ====================

# ==================== MÓDULO DE FACTURACIÓN ====================
import json as json_module
from datetime import date as date_type

def _generar_numero_factura():
    """Devuelve (numero_factura, numero_control) usando la serie asignada
    al usuario actual; sin serie activa usa el correlativo legacy FAC-00001."""
    try:
        from routes.fiscal import siguiente_numeracion
        numero, control = siguiente_numeracion()
        return numero, control
    except Exception as exc:
        try:
            app.logger.error(f'Numeración por serie falló: {exc}')
        except Exception:
            pass
        ultima = Factura.query.order_by(Factura.id.desc()).first()
        if ultima:
            try:
                num = int(ultima.numero_factura.split('-')[1]) + 1
            except Exception:
                num = ultima.id + 1
        else:
            num = 1
        return f'FAC-{num:05d}', ''


def generar_pdf_factura(factura_id):
    """Genera el PDF de una factura usando xhtml2pdf."""
    factura = Factura.query.get_or_404(factura_id)
    empresa = Empresa.query.first()
    empresa_html = ''
    if empresa:
        empresa_html = f"""
        <div style='text-align:center;'>
            <strong style='font-size:18px'>{empresa.razon_social}</strong><br>
            RIF: {empresa.rif}<br>
            {empresa.direccion}
        </div>"""
    else:
        empresa_html = "<div style='text-align:center;font-size:18px;'><strong>CLÍNICA</strong></div>"

    items_html = ''
    for item in factura.items:
        items_html += f"""
        <tr>
            <td style='padding:6px;border:1px solid #ddd'>{item.descripcion}</td>
            <td style='padding:6px;border:1px solid #ddd;text-align:center'>{item.cantidad:.2f}</td>
            <td style='padding:6px;border:1px solid #ddd;text-align:right'>{item.precio_unitario:,.2f}</td>
            <td style='padding:6px;border:1px solid #ddd;text-align:right'>{item.subtotal:,.2f}</td>
        </tr>"""

    iva_monto = factura.subtotal * (factura.impuesto / 100)
    badge_color = {'pagada': '#28a745', 'emitida': '#007bff', 'parcial': '#ffc107',
                   'anulada': '#dc3545', 'borrador': '#6c757d'}.get(factura.estado, '#6c757d')

    notas_rows = ''
    if factura.total_creditos:
        notas_rows += f"""
            <tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd;color:#28a745'><strong>Notas de Crédito:</strong></td>
                <td style='text-align:right;padding:6px;border:1px solid #ddd;color:#28a745'>- {factura.total_creditos:,.2f}</td></tr>"""
    if factura.total_debitos:
        notas_rows += f"""
            <tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd;color:#dc3545'><strong>Notas de Débito:</strong></td>
                <td style='text-align:right;padding:6px;border:1px solid #ddd;color:#dc3545'>+ {factura.total_debitos:,.2f}</td></tr>"""

    # Sección de detalles de procedimientos (si hay información en observaciones)
    detalles_procedimientos = ''
    if factura.observaciones and ('Hospitalización' in factura.observaciones or 'Cirugía' in factura.observaciones or 'Tratamiento' in factura.observaciones):
        detalles_procedimientos = f"""
        <div style='background:#f8f9fa;padding:10px;border:1px solid #ddd;margin-bottom:20px;border-radius:4px'>
            <strong style='color:#667eea'>Detalles de Procedimientos:</strong><br>
            <span style='font-size:11px'>{factura.observaciones}</span>
        </div>
        """

    html = f"""
    <html><head><meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; font-size: 12px; margin: 30px; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th {{ background: #667eea; color: white; padding: 8px; border: 1px solid #ddd; }}
        .total-row {{ font-weight: bold; background: #f8f9fa; }}
        .badge {{ padding: 3px 10px; border-radius: 4px; color: white; background: {badge_color}; font-weight:bold; }}
        .header-box {{ border: 2px solid #667eea; padding: 16px; border-radius: 8px; margin-bottom: 20px; }}
        .info-grid {{ display: table; width: 100%; }}
        .info-cell {{ display: table-cell; width: 50%; vertical-align: top; }}
    </style>
    </head><body>
    <div class="header-box">
        {empresa_html}
        <hr style='border-color:#667eea;margin:12px 0'>
        <div class="info-grid">
            <div class="info-cell">
                <strong>FACTURA N°:</strong> {factura.numero_factura}<br>
                <strong>Estado:</strong> <span class="badge">{factura.estado.upper()}</span><br>
                <strong>Fecha Emisión:</strong> {factura.fecha_emision.strftime('%d/%m/%Y')}<br>
                {f"<strong>Vence:</strong> {factura.fecha_vencimiento.strftime('%d/%m/%Y')}<br>" if factura.fecha_vencimiento else ''}
            </div>
            <div class="info-cell">
                <strong>Paciente:</strong> {factura.paciente.nombre} {factura.paciente.apellido}<br>
                <strong>Cédula/RIF:</strong> {factura.paciente.dni}<br>
                {f"<strong>Médico:</strong> {factura.medico.nombre} {factura.medico.apellido}<br>" if factura.medico else ''}
            </div>
        </div>
    </div>
    {detalles_procedimientos}
    <table>
        <thead><tr>
            <th>Descripción</th>
            <th style='width:80px;text-align:center'>Cant.</th>
            <th style='width:100px;text-align:right'>Precio Unit.</th>
            <th style='width:100px;text-align:right'>Subtotal</th>
        </tr></thead>
        <tbody>{items_html}</tbody>
        <tfoot>
            <tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd'><strong>Subtotal:</strong></td>
                <td style='text-align:right;padding:6px;border:1px solid #ddd'>{factura.subtotal:,.2f}</td></tr>
            {f"<tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd'><strong>Descuento:</strong></td><td style='text-align:right;padding:6px;border:1px solid #ddd'>- {factura.descuento:,.2f}</td></tr>" if factura.descuento else ''}
            <tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd'><strong>IVA ({factura.impuesto:.0f}%):</strong></td>
                <td style='text-align:right;padding:6px;border:1px solid #ddd'>{iva_monto:,.2f}</td></tr>{notas_rows}
            <tr class="total-row"><td colspan='3' style='text-align:right;padding:8px;border:1px solid #ddd;font-size:14px'><strong>TOTAL:</strong></td>
                <td style='text-align:right;padding:8px;border:1px solid #ddd;font-size:14px'><strong>{factura.total_ajustado:,.2f}</strong></td></tr>
            <tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd'><strong>Monto Pagado:</strong></td>
                <td style='text-align:right;padding:6px;border:1px solid #ddd;color:#28a745'>{factura.monto_pagado:,.2f}</td></tr>
            <tr><td colspan='3' style='text-align:right;padding:6px;border:1px solid #ddd'><strong>Saldo Pendiente:</strong></td>
                <td style='text-align:right;padding:6px;border:1px solid #ddd;color:#dc3545'><strong>{factura.saldo_pendiente:,.2f}</strong></td></tr>
        </tfoot>
    </table>
    {f"<p><strong>Observaciones:</strong> {factura.observaciones}</p>" if factura.observaciones and 'Hospitalización' not in factura.observaciones and 'Cirugía' not in factura.observaciones and 'Tratamiento' not in factura.observaciones else ''}
    <p style='margin-top:40px;text-align:center;color:#888;font-size:10px'>Documento generado el {datetime.now().strftime('%d/%m/%Y %H:%M')} — {empresa.razon_social if empresa else 'Sistema Médico'}</p>
    </body></html>
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp:
        pisa.CreatePDF(html, dest=tmp)
        return tmp.name


ORIGENES_CARGO = {
    'consulta':      {'label': 'Consulta / Emergencia', 'icon': 'fa-stethoscope', 'color': 'primary'},
    'laboratorio':   {'label': 'Laboratorio',          'icon': 'fa-vial',         'color': 'info'},
    'imagenologia':  {'label': 'Imagenología',         'icon': 'fa-x-ray',       'color': 'secondary'},
    'cirugia':       {'label': 'Cirugía',              'icon': 'fa-procedures',  'color': 'danger'},
    'hospitalizacion': {'label': 'Hospitalización',    'icon': 'fa-procedures',  'color': 'warning'},
    'farmacia':      {'label': 'Farmacia / Insumos',   'icon': 'fa-pills',       'color': 'success'},
    'otro':          {'label': 'Otros',                'icon': 'fa-file',        'color': 'secondary'},
}


def _clasificar_origen_cargo(concepto):
    """Clasifica un cargo por cobrar según su concepto en un origen funcional."""
    c = (concepto or '').lower()
    if any(k in c for k in ('laboratorio', 'lab ', 'examen', 'perfil', 'biopsia',
                            'hemograma', 'quimica', 'cultivo', 'analisis')):
        return 'laboratorio'
    if any(k in c for k in ('imagen', 'radiograf', 'rayos', 'ecograf', 'eco ',
                            'tomograf', 'resonancia', 'mamograf', 'densitometr')):
        return 'imagenologia'
    if any(k in c for k in ('cirugia', 'quirurg', 'procedimiento', 'quirófano', 'quirofano')):
        return 'cirugia'
    if any(k in c for k in ('hospitaliza', 'cuarto', 'recuperacion', 'habitacion', 'cama')):
        return 'hospitalizacion'
    if any(k in c for k in ('medicamento', 'farmacia', 'insumo', 'material')):
        return 'farmacia'
    if any(k in c for k in ('consulta', 'atencion', 'emergencia', 'consulta externa')):
        return 'consulta'
    return 'otro'


@app.route('/facturacion')
@login_required
def facturacion():
    """Pantalla principal: muestra pacientes dados de alta con cargos pendientes para facturar."""
    origen_filtro = request.args.get('origen', '')
    # Obtener emergencias en estado 'dado_de_alta' con cargos pendientes
    emergencias_alta = Emergencia.query.filter_by(estado='dado_de_alta').all()

    pacientes_pendientes = []
    for emg in emergencias_alta:
        # Verificar si tiene cargos pendientes (sin factura)
        cargos_pendientes = CuentaPorCobrar.query.filter(
            CuentaPorCobrar.paciente_id == emg.paciente_id,
            CuentaPorCobrar.factura_id.is_(None),
            CuentaPorCobrar.estado == 'pendiente'
        ).all()

        if cargos_pendientes:
            # Clasificar origen de cada cargo y filtrar si aplica
            for cargo in cargos_pendientes:
                cargo.origen_clasificado = _clasificar_origen_cargo(cargo.concepto)
            if origen_filtro and origen_filtro != 'todos':
                cargos_filtrados = [c for c in cargos_pendientes
                                    if c.origen_clasificado == origen_filtro]
                if not cargos_filtrados:
                    continue
                cargos_pendientes = cargos_filtrados
            paciente = Paciente.query.get(emg.paciente_id)
            total_pendiente = sum(c.monto_pendiente for c in cargos_pendientes)
            origenes = sorted({c.origen_clasificado for c in cargos_pendientes})
            paciente_info = {
                'emergencia_id': emg.id,
                'paciente': paciente,
                'fecha_alta': emg.fecha_alta,
                'cargos_pendientes': cargos_pendientes,
                'total_pendiente': total_pendiente,
                'cargos_count': len(cargos_pendientes),
                'origenes': origenes,
            }
            pacientes_pendientes.append(paciente_info)

    # Ordenar por fecha de alta (más recientes primero)
    pacientes_pendientes.sort(key=lambda x: x['fecha_alta'], reverse=True)

    return render_template('facturacion/index.html',
                           pacientes_pendientes=pacientes_pendientes,
                           origenes=ORIGENES_CARGO,
                           origen_filtro=origen_filtro or 'todos')

@app.route('/facturacion/master')
@login_required
def master_facturacion():
    """Master de facturación: muestra todas las facturas con opción de imprimir listado."""
    from sqlalchemy import func
    estado_filtro = request.args.get('estado', '')
    busqueda = request.args.get('q', '')
    query = Factura.query
    if estado_filtro:
        query = query.filter(Factura.estado == estado_filtro)
    if busqueda:
        query = query.join(Paciente).filter(
            db.or_(
                Paciente.nombre.ilike(f'%{busqueda}%'),
                Paciente.apellido.ilike(f'%{busqueda}%'),
                Factura.numero_factura.ilike(f'%{busqueda}%')
            )
        )
    facturas = query.order_by(Factura.fecha_emision.desc()).all()
    # KPIs del mes actual
    from datetime import date
    hoy = date.today()
    mes_inicio = date(hoy.year, hoy.month, 1)
    total_mes = db.session.query(func.sum(Factura.total)).filter(
        db.func.date(Factura.fecha_emision) >= mes_inicio).scalar() or 0
    cobrado_mes = db.session.query(func.sum(Factura.monto_pagado)).filter(
        db.func.date(Factura.fecha_emision) >= mes_inicio).scalar() or 0
    pendiente_mes = total_mes - cobrado_mes
    total_facturas = Factura.query.count()
    return render_template('facturacion/master.html',
                           facturas=facturas,
                           estado_filtro=estado_filtro,
                           busqueda=busqueda,
                           total_mes=total_mes,
                           cobrado_mes=cobrado_mes,
                           pendiente_mes=pendiente_mes,
                           total_facturas=total_facturas)


@app.route('/facturacion/nueva', methods=['GET', 'POST'])
@login_required
def nueva_factura():
    if request.method == 'POST':
        try:
            paciente_id = int(request.form['paciente_id'])
            medico_id = request.form.get('medico_id') or None
            if medico_id:
                medico_id = int(medico_id)
            fecha_vencimiento = None
            if request.form.get('fecha_vencimiento'):
                from datetime import date
                fecha_vencimiento = date.fromisoformat(request.form['fecha_vencimiento'])
            descuento = float(request.form.get('descuento', 0) or 0)
            impuesto = float(request.form.get('impuesto', 16) or 16)
            metodo_pago = request.form.get('metodo_pago', 'efectivo')
            observaciones = request.form.get('observaciones', '')
            estado = request.form.get('estado', 'emitida')
            # Ítems
            descripciones = request.form.getlist('descripcion[]')
            cantidades = request.form.getlist('cantidad[]')
            precios = request.form.getlist('precio_unitario[]')
            servicios_ids = request.form.getlist('servicio_id[]')
            # Filas con honorario: 'idx|tipo|profesional_id' enviado por JS
            honorario_prof = {}
            for raw in request.form.getlist('honorario_prof[]'):
                partes = str(raw).split('|')
                if len(partes) != 3 or not partes[0].isdigit():
                    continue
                prof = _parsear_profesional_honorario(f'{partes[1]}:{partes[2]}')
                if prof:
                    honorario_prof[int(partes[0])] = prof
            # Compatibilidad: honorario_idx[] => honorario al médico de la factura
            honorario_idx = {int(x) for x in request.form.getlist('honorario_idx[]') if str(x).isdigit()}
            for i in honorario_idx:
                if medico_id:
                    honorario_prof.setdefault(i, ('medico', medico_id))
            if not descripciones or not any(d.strip() for d in descripciones):
                flash('Debe agregar al menos un ítem a la factura.', 'danger')
                return redirect(url_for('nueva_factura'))
            if honorario_prof:
                invalidos = [f'{t}#{pid}' for t, pid in honorario_prof.values()
                             if not (Medico.query.get(pid) if t == 'medico' else Enfermera.query.get(pid))]
                if invalidos:
                    flash(f'Profesional de honorario no válido: {", ".join(invalidos)}', 'danger')
                    return redirect(url_for('nueva_factura'))
            # Calcular totales
            subtotal = 0.0
            items_data = []
            for i, desc in enumerate(descripciones):
                if not desc.strip():
                    continue
                cant = float(cantidades[i] or 1)
                precio = float(precios[i] or 0)
                sub = round(cant * precio, 2)
                subtotal += sub
                sid = int(servicios_ids[i]) if i < len(servicios_ids) and servicios_ids[i] else None
                items_data.append({'desc': desc, 'cant': cant, 'precio': precio,
                                   'sub': sub, 'sid': sid,
                                   'hon': i in honorario_prof,
                                   'htipo': honorario_prof.get(i, (None, None))[0],
                                   'hpid': honorario_prof.get(i, (None, None))[1]})
            iva_monto = round(subtotal * (impuesto / 100), 2)
            total = round(subtotal - descuento + iva_monto, 2)
            # Crear factura
            _num_nueva, _ctl_nueva = _generar_numero_factura()
            _tasa_bsc_apl = None
            try:
                from routes.fiscal import tasa_vigente
                _tv = tasa_vigente()
                _tasa_bsc_apl = float(_tv.tasa) if _tv else None
            except Exception as _te:
                app.logger.error(f'Tasa BCV para factura: {_te}')
            factura = Factura(
                numero_factura=_num_nueva,
                numero_control=_ctl_nueva,
                moneda='USD',
                tasa_cambio_aplicada=_tasa_bsc_apl,
                paciente_id=paciente_id,
                medico_id=medico_id,
                fecha_vencimiento=fecha_vencimiento,
                subtotal=subtotal,
                descuento=descuento,
                impuesto=impuesto,
                total=total,
                monto_pagado=0.0,
                metodo_pago=metodo_pago,
                estado=estado,
                observaciones=observaciones,
                creado_por_id=current_user.id
            )
            db.session.add(factura)
            db.session.flush()  # obtener id
            for it in items_data:
                item = FacturaItem(
                    factura_id=factura.id,
                    servicio_id=it['sid'],
                    descripcion=it['desc'],
                    cantidad=it['cant'],
                    precio_unitario=it['precio'],
                    subtotal=it['sub'],
                    es_honorario=it['hon'],
                    honorario_tipo=it['htipo'],
                    honorario_profesional_id=it['hpid']
                )
                db.session.add(item)
            db.session.commit()
            _sincronizar_honorarios_factura(factura)
            db.session.commit()
            # ---- Motor contable automático (módulo financiero) ----
            try:
                from routes.financiero import financiar_factura_emitida
                financiar_factura_emitida(
                    factura,
                    cuenta_bancaria_id=request.form.get('cuenta_bancaria_id') or None,
                    caja_id=request.form.get('caja_id') or None)
            except Exception as _fe:
                app.logger.error(f"Asiento automático de factura {factura.numero_factura}: {_fe}")
            # ---- Facturación electrónica (solo si está habilitada) ----
            try:
                from routes.fiscal import ConfiguracionFiscal
                _cfgfe = ConfiguracionFiscal.unica()
                if _cfgfe.habilitar_facturacion_electronica and _cfgfe.url_endpoint_facturacion:
                    from facturacion_electronica_service import emitir_factura
                    emitir_factura(factura)
            except Exception as _fee:
                app.logger.error(f"FE factura {factura.numero_factura}: {_fee}")
            flash(f'Factura {factura.numero_factura} creada exitosamente. Registre el pago a continuación.', 'success')
            return redirect(url_for('detalle_factura', id=factura.id, pago=1))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear la factura: {e}', 'danger')
    pacientes = Paciente.query.order_by(Paciente.apellido).all()
    medicos = Medico.query.order_by(Medico.apellido).all()
    enfermeras = Enfermera.query.order_by(Enfermera.apellido).all()
    servicios = ServicioClinico.query.order_by(ServicioClinico.nombre).all()
    tasa_bcv = None
    serie_info = None
    try:
        from routes.fiscal import tasa_vigente, _ctx_serie
        tasa_bcv = tasa_vigente()
        _s = _ctx_serie()
        if _s:
            serie_info = _s
    except Exception as _tf:
        app.logger.error(f'Contexto fiscal para nueva_factura: {_tf}')
    # Preselección al facturar desde otra pantalla (p.ej. /consultas, /paquetes)
    prefill = {}
    prefill_items = []
    paciente_pre = None
    medico_pre = None
    try:
        pid = request.args.get('paciente_id', type=int)
        mid = request.args.get('medico_id', type=int)
        cid = request.args.get('consulta_id', type=int)
        pack_id = request.args.get('paquete_id', type=int)
        if pid and Paciente.query.get(pid):
            paciente_pre = pid
        if mid and Medico.query.get(mid):
            medico_pre = mid
        if pack_id:
            paquete = PaqueteServicio.query.get(pack_id)
            if paquete and paquete.items:
                for it in paquete.items:
                    prefill_items.append({
                        'descripcion': it.descripcion,
                        'cantidad': it.cantidad or 1,
                        'precio': it.precio_unitario or 0,
                    })
                prefill['observaciones'] = (f'Factura generada desde paquete: {paquete.nombre}'
                                            + (f' — {paquete.descripcion}' if paquete.descripcion else ''))
        if cid:
            consulta = Consulta.query.get(cid)
            if consulta:
                motivo_c = (consulta.motivo or '').strip()
                tipo_c = {'consulta_general': 'general',
                          'consulta_especializada': 'especializada'}.get(
                              consulta.tipo_consulta, '')
                prefill['descripcion'] = (f'Consulta médica #{consulta.id}'
                                          + (f' ({tipo_c})' if tipo_c else '')
                                          + (f' - {motivo_c[:80]}' if motivo_c else ''))
                prefill['precio'] = consulta.precio_consulta or 0
                prefill['observaciones'] = f'Factura generada desde consulta #{consulta.id}'
                if not paciente_pre:
                    paciente_pre = consulta.paciente_id
                if not medico_pre:
                    medico_pre = consulta.medico_id
                # Honorario médico automático según tarifario del médico
                texto_serv = f"consulta {consulta.tipo_consulta or ''} {motivo_c}".lower()
                hon_monto, hon_esq = _honorario_para_texto(
                    consulta.medico_id, texto_serv, consulta.precio_consulta or 0)
                if hon_monto:
                    prefill['honorario'] = {
                        'descripcion': f'Honorarios médicos - Consulta #{consulta.id}',
                        'precio': hon_monto,
                    }
        # Ítems de consulta (solo si no vino un paquete)
        if cid and not prefill_items and prefill.get('descripcion'):
            prefill_items.append({'descripcion': prefill['descripcion'],
                                  'precio': prefill.get('precio') or 0})
            if prefill.get('honorario'):
                prefill_items.append({
                    'descripcion': prefill['honorario']['descripcion'],
                    'precio': prefill['honorario']['precio'],
                    'honorario': f'M:{medico_pre}' if medico_pre else '',
                })
    except Exception as _pe:
        app.logger.error(f'Prefill nueva_factura: {_pe}')
    return render_template('facturacion/nueva.html',
                           pacientes=pacientes, medicos=medicos, enfermeras=enfermeras,
                           servicios=servicios,
                           tasa_bcv=tasa_bcv, serie_info=serie_info,
                           paciente_pre=paciente_pre, medico_pre=medico_pre,
                           prefill=prefill, prefill_items=prefill_items)


@app.route('/facturacion/<int:id>')
@login_required
def detalle_factura(id):
    factura = Factura.query.get_or_404(id)
    from routes.financiero import Caja, CuentaBancaria, Banco
    cajas = Caja.query.filter_by(activo=True).all()
    cuentas_bancarias = (CuentaBancaria.query.filter_by(activo=True)
                         .join(Banco).order_by(Banco.nombre).all())
    bancos = Banco.query.filter_by(activo=True).order_by(Banco.nombre).all()
    tasa_bcv = None
    metodos_pago = {}
    cfg_fiscal = None
    try:
        from routes.fiscal import tasa_vigente, METODOS_PAGO, ConfiguracionFiscal
        tasa_bcv = tasa_vigente()
        metodos_pago = METODOS_PAGO
        cfg_fiscal = ConfiguracionFiscal.unica()
    except Exception as _tf:
        app.logger.error(f'Contexto fiscal para detalle_factura: {_tf}')
    # Tasa a sugerir en el formulario de pago: BCV vigente o la de la factura
    tasa_sugerida = None
    if tasa_bcv:
        tasa_sugerida = float(tasa_bcv.tasa)
    elif factura.tasa_cambio_aplicada:
        tasa_sugerida = float(factura.tasa_cambio_aplicada)
    anticipos_disponibles = []
    if factura.estado not in ('pagada', 'anulada') and factura.saldo_pendiente > 0:
        anticipos_disponibles = [a for a in factura.paciente.anticipos
                                 if a.estado == 'disponible' and a.saldo > 0]
    # Pantalla a la que volver tras pagar/dejar a crédito: la del referrer
    # (ej. /emergencias/buscar) o /facturacion como fallback.
    volver = request.args.get('volver', '')
    if not volver:
        from urllib.parse import urlparse
        ref = request.referrer or ''
        if ref.startswith(request.host_url):
            rp = urlparse(ref)
            if '/facturacion/' not in rp.path:
                volver = rp.path + (('?' + rp.query) if rp.query else '')
    if not volver:
        volver = url_for('facturacion')
    return render_template('facturacion/detalle.html', factura=factura,
                           volver=volver,
                           anticipos=anticipos_disponibles,
                           cajas=cajas, cuentas_bancarias=cuentas_bancarias,
                           bancos=[b.nombre for b in bancos],
                           tasa_bcv=tasa_bcv, metodos_pago=metodos_pago,
                           tasa_sugerida=tasa_sugerida,
                           cfg_fiscal=cfg_fiscal)


@app.route('/facturacion/<int:id>/fe-archivo/<tipo>')
@login_required
def fe_archivo(id, tipo):
    """Descarga el documento electrónico (xml/json/pdf) desde TFHKA."""
    factura = Factura.query.get_or_404(id)
    if factura.fe_estado != 'enviada':
        flash('La factura no tiene un documento electrónico enviado.', 'warning')
        return redirect(url_for('detalle_factura', id=id))
    try:
        from facturacion_electronica_service import descargar_archivo_tfhka
        contenido, error = descargar_archivo_tfhka(factura, tipo)
    except Exception as exc:
        app.logger.error(f'Descarga FE factura {id}: {exc}')
        contenido, error = None, str(exc)
    if error or contenido is None:
        flash(f'No se pudo descargar el archivo FE: {error}', 'danger')
        return redirect(url_for('detalle_factura', id=id))
    import io
    mimetypes = {'pdf': 'application/pdf', 'xml': 'application/xml',
                 'json': 'application/json'}
    ext = tipo if tipo in mimetypes else 'pdf'
    return send_file(io.BytesIO(contenido), mimetype=mimetypes[ext],
                     as_attachment=True,
                     download_name=f'{factura.numero_factura}_FE.{ext}')


@app.route('/facturacion/<int:id>/fe-estado')
@login_required
def fe_estado(id):
    """Consulta el estado del documento en TFHKA y refresca fe_referencia."""
    factura = Factura.query.get_or_404(id)
    try:
        from facturacion_electronica_service import consultar_estado_tfhka
        data, error = consultar_estado_tfhka(factura)
    except Exception as exc:
        app.logger.error(f'Estado FE factura {id}: {exc}')
        data, error = None, str(exc)
    if error:
        flash(f'No se pudo consultar el estado FE: {error}', 'danger')
    else:
        est = (data or {}).get('estado') or {}
        if est.get('numeroControl'):
            factura.fe_referencia = est['numeroControl']
        if est.get('urlConsulta'):
            factura.observaciones = ((factura.observaciones or '') +
                                     f" | FE urlConsulta: {est['urlConsulta']}").strip(' |')
        db.session.commit()
        flash(f"Estado FE: {est.get('estadoDocumento', 'consultado')} "
              f"(Control: {est.get('numeroControl', '—')}).", 'success')
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_factura(id):
    factura = Factura.query.get_or_404(id)
    if factura.estado not in ('borrador', 'emitida'):
        flash('Solo se pueden editar facturas en estado borrador o emitida.', 'warning')
        return redirect(url_for('detalle_factura', id=id))
    if request.method == 'POST':
        try:
            factura.paciente_id = int(request.form['paciente_id'])
            mid = request.form.get('medico_id')
            factura.medico_id = int(mid) if mid else None
            if request.form.get('fecha_vencimiento'):
                from datetime import date
                factura.fecha_vencimiento = date.fromisoformat(request.form['fecha_vencimiento'])
            factura.descuento = float(request.form.get('descuento', 0) or 0)
            factura.impuesto = float(request.form.get('impuesto', 16) or 16)
            factura.observaciones = request.form.get('observaciones', '')
            factura.estado = request.form.get('estado', factura.estado)
            # Anular honorarios pendientes y desligar ítems antes de borrar el detalle
            HonorarioAsignado.query.filter(
                HonorarioAsignado.factura_id == factura.id,
                HonorarioAsignado.estado == 'pendiente'
            ).update({'estado': 'anulado'}, synchronize_session=False)
            HonorarioAsignado.query.filter(
                HonorarioAsignado.factura_id == factura.id
            ).update({'factura_item_id': None}, synchronize_session=False)
            # Eliminar ítems anteriores
            FacturaItem.query.filter_by(factura_id=factura.id).delete()
            descripciones = request.form.getlist('descripcion[]')
            cantidades = request.form.getlist('cantidad[]')
            precios = request.form.getlist('precio_unitario[]')
            servicios_ids = request.form.getlist('servicio_id[]')
            # Filas con honorario: 'idx|tipo|profesional_id' enviado por JS
            honorario_prof = {}
            for raw in request.form.getlist('honorario_prof[]'):
                partes = str(raw).split('|')
                if len(partes) != 3 or not partes[0].isdigit():
                    continue
                prof = _parsear_profesional_honorario(f'{partes[1]}:{partes[2]}')
                if prof:
                    honorario_prof[int(partes[0])] = prof
            # Compatibilidad: honorario_idx[] => honorario al médico de la factura
            honorario_idx = {int(x) for x in request.form.getlist('honorario_idx[]') if str(x).isdigit()}
            for i in honorario_idx:
                if factura.medico_id:
                    honorario_prof.setdefault(i, ('medico', factura.medico_id))
            if honorario_prof:
                invalidos = [f'{t}#{pid}' for t, pid in honorario_prof.values()
                             if not (Medico.query.get(pid) if t == 'medico' else Enfermera.query.get(pid))]
                if invalidos:
                    flash(f'Profesional de honorario no válido: {", ".join(invalidos)}', 'danger')
                    return redirect(url_for('editar_factura', id=factura.id))
            subtotal = 0.0
            for i, desc in enumerate(descripciones):
                if not desc.strip():
                    continue
                cant = float(cantidades[i] or 1)
                precio = float(precios[i] or 0)
                sub = round(cant * precio, 2)
                subtotal += sub
                sid = int(servicios_ids[i]) if i < len(servicios_ids) and servicios_ids[i] else None
                _ht, _hp = honorario_prof.get(i, (None, None))
                item = FacturaItem(
                    factura_id=factura.id, servicio_id=sid,
                    descripcion=desc, cantidad=cant,
                    precio_unitario=precio, subtotal=sub,
                    es_honorario=(i in honorario_prof),
                    honorario_tipo=_ht,
                    honorario_profesional_id=_hp
                )
                db.session.add(item)
            iva_monto = round(subtotal * (factura.impuesto / 100), 2)
            factura.subtotal = subtotal
            factura.total = round(subtotal - factura.descuento + iva_monto, 2)
            db.session.commit()
            _sincronizar_honorarios_factura(factura)
            db.session.commit()
            flash('Factura actualizada correctamente.', 'success')
            return redirect(url_for('detalle_factura', id=factura.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar: {e}', 'danger')
    pacientes = Paciente.query.order_by(Paciente.apellido).all()
    medicos = Medico.query.order_by(Medico.apellido).all()
    enfermeras = Enfermera.query.order_by(Enfermera.apellido).all()
    servicios = ServicioClinico.query.order_by(ServicioClinico.nombre).all()
    return render_template('facturacion/editar.html',
                           factura=factura, pacientes=pacientes,
                           medicos=medicos, enfermeras=enfermeras, servicios=servicios)


@app.route('/facturacion/<int:id>/anular', methods=['POST'])
@login_required
def anular_factura(id):
    factura = Factura.query.get_or_404(id)
    motivo = (request.form.get('motivo') or '').strip()
    if factura.estado == 'anulada':
        flash('La factura ya está anulada.', 'warning')
    else:
        factura.estado = 'anulada'
        db.session.commit()
        _sincronizar_honorarios_factura(factura)
        db.session.commit()
        _log_auditoria('Anulación de factura', 'facturacion',
                       f'Factura {factura.numero_factura} anulada. Motivo: {motivo or "no indicado"}')
        flash(f'Factura {factura.numero_factura} anulada.', 'info')
    if request.form.get('origen') == 'anulacion':
        return redirect(url_for('anulacion_facturas'))
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/<int:id>/pdf')
@login_required
def descargar_pdf_factura(id):
    pdf_path = generar_pdf_factura(id)
    factura = Factura.query.get_or_404(id)
    return send_file(pdf_path, as_attachment=True,
                     download_name=f'{factura.numero_factura}.pdf',
                     mimetype='application/pdf')


@app.route('/facturacion/<int:id>/pago', methods=['POST'])
@login_required
def registrar_pago(id):
    factura = Factura.query.get_or_404(id)
    # 'origen' = 'nueva' cuando venimos del flujo de creación: al terminar se
    # imprime la factura y se regresa a la pantalla de facturación.
    origen = request.form.get('origen', '')

    def _destino(exito):
        if origen == 'nueva':
            if exito:
                return url_for('imprimir_factura', id=id)
            return url_for('detalle_factura', id=id, pago=1)
        return url_for('detalle_factura', id=id)

    if factura.estado == 'anulada':
        flash('No se puede registrar pago en factura anulada.', 'danger')
        return redirect(_destino(False))
    try:
        monto = float(request.form['monto'])
        if monto <= 0:
            flash('El monto debe ser mayor a cero.', 'danger')
            return redirect(_destino(False))
        # Validar sobrepago: no permitir cobrar más que el saldo neto pendiente
        saldo_actual = factura.saldo_pendiente
        if monto > saldo_actual + 0.011:
            flash(f'El monto ({monto:,.2f}) excede el saldo pendiente '
                  f'({saldo_actual:,.2f}). Ajuste el monto.', 'danger')
            return redirect(_destino(False))
        metodo = request.form.get('metodo_pago', 'efectivo')
        referencia = request.form.get('referencia', '')
        observaciones = request.form.get('observaciones', '')
        pago = Pago(
            factura_id=factura.id,
            monto=monto,
            metodo_pago=metodo,
            referencia=referencia,
            observaciones=observaciones,
            registrado_por_id=current_user.id
        )
        db.session.add(pago)
        factura.monto_pagado = round(factura.monto_pagado + monto, 2)
        neto = factura.total_ajustado - factura.total_retenciones
        if factura.monto_pagado >= neto - 0.004:
            factura.estado = 'pagada'
        elif factura.monto_pagado > 0:
            factura.estado = 'parcial'
        db.session.commit()
        # ---- Motor contable automático (enrutamiento del cobro a caja/banco) ----
        _asiento_ok = False
        try:
            from routes.financiero import financiar_pago_cobro
            _a, _m = financiar_pago_cobro(
                pago, factura,
                cuenta_bancaria_id=request.form.get('cuenta_bancaria_id') or None,
                caja_id=request.form.get('caja_id') or None)
            _asiento_ok = bool(_a or _m)
        except Exception as _fe:
            app.logger.error(f"Asiento automático de cobro {factura.numero_factura}: {_fe}")
        _m_norm = (metodo or '').lower()
        if not _asiento_ok and 'seguro' not in _m_norm and 'credito' not in _m_norm:
            flash(f'Pago registrado, pero NO se generó asiento contable ni movimiento '
                  f'de caja/banco para "{metodo}". Verifique que exista una caja abierta '
                  f'o cuenta bancaria activa.', 'warning')
        else:
            flash(f'Pago de {monto:,.2f} registrado exitosamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al registrar pago: {e}', 'danger')
        return redirect(_destino(False))
    return redirect(_destino(True))


@app.route('/facturacion/<int:id>/credito', methods=['POST'])
@login_required
def dejar_factura_credito(id):
    """Deja la factura a crédito: emitida, sin pago y con el saldo total pendiente."""
    factura = Factura.query.get_or_404(id)
    if factura.estado == 'borrador':
        factura.estado = 'emitida'
        db.session.commit()
    flash(f'Factura {factura.numero_factura} dejada a crédito.', 'info')
    if request.form.get('origen', '') == 'nueva':
        return redirect(url_for('imprimir_factura', id=id))
    volver = request.form.get('volver', '')
    if volver and volver.startswith('/'):
        return redirect(volver)
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/<int:id>/imprimir')
@login_required
def imprimir_factura(id):
    """Vista de impresión de la factura. Se abre automáticamente el diálogo de impresión."""
    factura = Factura.query.get_or_404(id)
    empresa = Empresa.query.first()
    return render_template('facturacion/imprimir.html', factura=factura, empresa=empresa)


# ==================== NOTAS DE AJUSTE (CRÉDITO / DÉBITO) ====================

NOTA_TIPOS = {
    'credito': {
        'nombre': 'Nota de Crédito',
        'plural': 'Notas de Crédito',
        'prefix': 'NC',
        'color': 'success',
        'icono': 'fa-file-invoice',
        'efecto': 'reducen el monto de la factura',
    },
    'debito': {
        'nombre': 'Nota de Débito',
        'plural': 'Notas de Débito',
        'prefix': 'ND',
        'color': 'danger',
        'icono': 'fa-file-invoice-dollar',
        'efecto': 'incrementan el monto de la factura',
    },
}


def _log_auditoria(accion, modulo, descripcion):
    """Registra una acción en el log de auditoría (no interrumpe el flujo si falla)."""
    try:
        db.session.add(LogAuditoria(
            usuario_id=current_user.id if current_user.is_authenticated else None,
            accion=accion,
            modulo=modulo,
            descripcion=descripcion,
            ip_address=request.remote_addr,
            user_agent=(request.user_agent.string or '')[:255]
        ))
    except Exception:
        pass


def _generar_numero_nota(tipo):
    """Genera el siguiente número correlativo de nota: NC-00001 / ND-00001."""
    meta = NOTA_TIPOS.get(tipo, NOTA_TIPOS['credito'])
    ultima = NotaAjuste.query.filter_by(tipo=tipo).order_by(NotaAjuste.id.desc()).first()
    if ultima:
        try:
            num = int(ultima.numero.split('-')[1]) + 1
        except Exception:
            num = ultima.id + 1
    else:
        num = 1
    return f"{meta['prefix']}-{num:05d}"


@app.route('/facturacion/notas/<tipo>')
@login_required
def notas_ajuste(tipo):
    if tipo not in NOTA_TIPOS:
        abort(404)
    notas = (NotaAjuste.query.filter_by(tipo=tipo)
             .order_by(NotaAjuste.fecha.desc()).all())
    return render_template('facturacion/notas_lista.html',
                           tipo=tipo, meta=NOTA_TIPOS[tipo], notas=notas)


@app.route('/facturacion/notas/<tipo>/nueva', methods=['GET', 'POST'])
@login_required
def nueva_nota(tipo):
    if tipo not in NOTA_TIPOS:
        abort(404)
    meta = NOTA_TIPOS[tipo]
    if request.method == 'POST':
        try:
            factura = Factura.query.get_or_404(int(request.form['factura_id']))
            motivo = (request.form.get('motivo') or '').strip()
            monto = float(request.form.get('monto') or 0)
            impuesto = float(request.form.get('impuesto') or 0)
            if monto <= 0:
                flash('El monto debe ser mayor a cero.', 'danger')
                return redirect(url_for('nueva_nota', tipo=tipo))
            if not motivo:
                flash('Debe indicar el motivo de la nota.', 'danger')
                return redirect(url_for('nueva_nota', tipo=tipo))
            iva_monto = round(monto * (impuesto / 100), 2)
            total = round(monto + iva_monto, 2)
            nota = NotaAjuste(
                numero=_generar_numero_nota(tipo),
                tipo=tipo,
                factura_id=factura.id,
                motivo=motivo,
                monto=monto,
                impuesto=impuesto,
                total=total,
                observaciones=request.form.get('observaciones', ''),
                creado_por_id=current_user.id
            )
            db.session.add(nota)
            db.session.commit()
            _log_auditoria('Creación de nota', 'facturacion',
                           f"{meta['nombre']} {nota.numero} sobre factura "
                           f"{factura.numero_factura} por {total:,.2f}")
            flash(f"{meta['nombre']} {nota.numero} creada exitosamente.", 'success')
            return redirect(url_for('notas_ajuste', tipo=tipo))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear la nota: {e}', 'danger')
    facturas = (Factura.query.filter(Factura.estado != 'anulada')
                .order_by(Factura.fecha_emision.desc()).all())
    return render_template('facturacion/nota_form.html',
                           tipo=tipo, meta=meta, facturas=facturas)


@app.route('/facturacion/notas/<int:id>/anular', methods=['POST'])
@login_required
def anular_nota(id):
    nota = NotaAjuste.query.get_or_404(id)
    meta = NOTA_TIPOS.get(nota.tipo, {'nombre': 'Nota'})
    if nota.estado == 'anulada':
        flash('La nota ya está anulada.', 'warning')
    else:
        nota.estado = 'anulada'
        db.session.commit()
        _log_auditoria('Anulación de nota', 'facturacion',
                       f"{meta['nombre']} {nota.numero} anulada")
        flash(f'Nota {nota.numero} anulada.', 'info')
    return redirect(url_for('notas_ajuste', tipo=nota.tipo))


@app.route('/facturacion/anulacion')
@login_required
def anulacion_facturas():
    q = (request.args.get('q') or '').strip()
    estado_filtro = request.args.get('estado', '')
    query = Factura.query
    if estado_filtro:
        query = query.filter(Factura.estado == estado_filtro)
    if q:
        query = query.filter(db.or_(
            Factura.numero_factura.ilike(f'%{q}%'),
            Factura.paciente.has(Paciente.apellido.ilike(f'%{q}%')),
            Factura.paciente.has(Paciente.nombre.ilike(f'%{q}%'))
        ))
    facturas = query.order_by(Factura.fecha_emision.desc()).all()
    return render_template('facturacion/anulacion.html',
                           facturas=facturas, q=q, estado_filtro=estado_filtro)

# ==================== FIN NOTAS DE AJUSTE ====================


@app.route('/cuentas_por_cobrar')
@login_required
def cuentas_por_cobrar():
    from datetime import date
    hoy = date.today()
    # Facturas con saldo pendiente
    facturas_pendientes = Factura.query.filter(
        Factura.estado.in_(['emitida', 'parcial'])
    ).order_by(Factura.fecha_emision.desc()).all()
    total_pendiente = sum(f.saldo_pendiente for f in facturas_pendientes)
    total_vencido = sum(
        f.saldo_pendiente for f in facturas_pendientes
        if f.fecha_vencimiento and f.fecha_vencimiento < hoy
    )
    return render_template('facturacion/cuentas_por_cobrar.html',
                           facturas=facturas_pendientes,
                           total_pendiente=total_pendiente,
                           total_vencido=total_vencido,
                           hoy=hoy)


@app.route('/facturacion/anticipos', methods=['GET', 'POST'])
@login_required
def anticipos():
    """Lista y registro de anticipos/abonos de pacientes."""
    if request.method == 'POST':
        accion = request.form.get('accion', 'crear')
        if accion == 'anular':
            anticipo = Anticipo.query.get_or_404(request.form.get('anticipo_id', type=int))
            if anticipo.monto_aplicado > 0:
                flash('No se puede anular un anticipo con saldo ya aplicado.', 'danger')
            else:
                anticipo.estado = 'anulado'
                db.session.commit()
                flash(f'Anticipo #{anticipo.id} anulado.', 'info')
            return redirect(url_for('anticipos'))
        try:
            paciente = Paciente.query.get_or_404(request.form.get('paciente_id', type=int))
            monto = float(request.form['monto'])
            if monto <= 0:
                flash('El monto debe ser mayor a cero.', 'danger')
                return redirect(url_for('anticipos'))
            anticipo = Anticipo(
                paciente_id=paciente.id, monto=round(monto, 2),
                metodo_pago=request.form.get('metodo_pago', 'efectivo'),
                referencia=request.form.get('referencia', ''),
                observaciones=request.form.get('observaciones', ''),
                creado_por_id=current_user.id)
            db.session.add(anticipo)
            db.session.flush()
            # Ingreso a tesorería (caja/banco) según método de pago
            try:
                from routes.financiero import (_resolver_destino, _origen_de,
                                               registrar_movimiento_caja,
                                               registrar_movimiento_banco)
                destino, instancia = _resolver_destino(anticipo.metodo_pago,
                                                       request.form.get('cuenta_bancaria_id') or None,
                                                       request.form.get('caja_id') or None)
                concepto = f'Anticipo paciente {paciente.apellido}, {paciente.nombre}'
                if destino == 'caja' and instancia:
                    registrar_movimiento_caja(instancia, 'Ingreso', _origen_de(anticipo.metodo_pago),
                                              anticipo.monto, referencia=anticipo.referencia,
                                              concepto=concepto)
                elif destino == 'banco' and instancia:
                    registrar_movimiento_banco(instancia, 'Ingreso', _origen_de(anticipo.metodo_pago),
                                               anticipo.monto, referencia=anticipo.referencia,
                                               concepto=concepto)
            except Exception as _fe:
                app.logger.error(f"Movimiento tesorería anticipo: {_fe}")
            db.session.commit()
            flash(f'Anticipo de {monto:,.2f} registrado para {paciente.nombre} {paciente.apellido}.', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar anticipo: {e}', 'danger')
        return redirect(url_for('anticipos'))

    paciente_id = request.args.get('paciente_id', type=int)
    q = request.args.get('q', '').strip()
    query = Anticipo.query
    if paciente_id:
        query = query.filter_by(paciente_id=paciente_id)
    if q:
        query = query.join(Paciente).filter(
            db.or_(Paciente.nombre.ilike(f'%{q}%'),
                   Paciente.apellido.ilike(f'%{q}%'),
                   Paciente.dni.ilike(f'%{q}%')))
    anticipos_lista = query.order_by(Anticipo.fecha.desc()).limit(300).all()
    pacientes = Paciente.query.order_by(Paciente.apellido, Paciente.nombre).all()
    from routes.financiero import Caja, CuentaBancaria, Banco
    cajas = Caja.query.filter_by(activo=True).all()
    cuentas_bancarias = (CuentaBancaria.query.filter_by(activo=True)
                         .join(Banco).order_by(Banco.nombre).all())
    return render_template('facturacion/anticipos.html',
                           anticipos=anticipos_lista, pacientes=pacientes,
                           cajas=cajas, cuentas_bancarias=cuentas_bancarias,
                           filtro_paciente=paciente_id, q=q)


@app.route('/facturacion/<int:id>/aplicar_anticipo', methods=['POST'])
@login_required
def aplicar_anticipo(id):
    """Aplica el saldo de un anticipo del paciente contra el saldo de la factura."""
    factura = Factura.query.get_or_404(id)
    anticipo = Anticipo.query.get_or_404(request.form.get('anticipo_id', type=int))
    if factura.estado in ('pagada', 'anulada'):
        flash('La factura no admite más pagos.', 'warning')
        return redirect(url_for('detalle_factura', id=id))
    if anticipo.paciente_id != factura.paciente_id:
        flash('El anticipo no pertenece al paciente de la factura.', 'danger')
        return redirect(url_for('detalle_factura', id=id))
    if anticipo.estado != 'disponible' or anticipo.saldo <= 0:
        flash('El anticipo no tiene saldo disponible.', 'warning')
        return redirect(url_for('detalle_factura', id=id))
    monto = round(min(anticipo.saldo, factura.saldo_pendiente), 2)
    pago = Pago(
        factura_id=factura.id, monto=monto, metodo_pago='anticipo',
        referencia=f'ANT-{anticipo.id}',
        observaciones=f'Aplicación de anticipo #{anticipo.id}',
        registrado_por_id=current_user.id)
    db.session.add(pago)
    db.session.flush()
    db.session.add(AnticipoAplicacion(
        anticipo_id=anticipo.id, factura_id=factura.id, pago_id=pago.id,
        monto=monto, usuario_id=current_user.id))
    anticipo.monto_aplicado = round((anticipo.monto_aplicado or 0) + monto, 2)
    if anticipo.saldo <= 0.004:
        anticipo.estado = 'agotado'
    factura.monto_pagado = round(factura.monto_pagado + monto, 2)
    if factura.monto_pagado >= factura.total_ajustado - factura.total_retenciones - 0.004:
        factura.estado = 'pagada'
    elif factura.monto_pagado > 0:
        factura.estado = 'parcial'
    db.session.commit()
    flash(f'Anticipo aplicado: {monto:,.2f}. Saldo del anticipo: {anticipo.saldo:,.2f}.', 'success')
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/<int:id>/retencion', methods=['POST'])
@login_required
def registrar_retencion(id):
    """Registra una retención de IVA o ISLR sobre una factura (típico de empresas)."""
    factura = Factura.query.get_or_404(id)
    tipo = request.form.get('tipo', 'iva')
    if tipo not in ('islr', 'iva'):
        tipo = 'iva'
    try:
        porcentaje = float(request.form.get('porcentaje') or 0)
        base = float(request.form.get('base') or factura.subtotal or 0)
    except Exception:
        flash('Datos de retención inválidos.', 'danger')
        return redirect(url_for('detalle_factura', id=id))
    if porcentaje <= 0 or base <= 0:
        flash('Porcentaje y base deben ser mayores a cero.', 'danger')
        return redirect(url_for('detalle_factura', id=id))
    monto = round(base * porcentaje / 100.0, 2)
    ret = RetencionFactura(
        factura_id=factura.id, tipo=tipo, porcentaje=porcentaje, base=base,
        monto=monto,
        numero_comprobante=request.form.get('numero_comprobante', '').strip(),
        observaciones=request.form.get('observaciones', '').strip(),
        registrado_por_id=current_user.id)
    db.session.add(ret)
    db.session.commit()
    flash(f'Retención {tipo.upper()} de {monto:,.2f} registrada. Saldo neto: {factura.saldo_pendiente:,.2f}.', 'success')
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/<int:id>/retenciones-estandar', methods=['POST'])
@login_required
def aplicar_retenciones_estandar(id):
    """Aplica de una vez las retenciones estándar venezolanas:
    IVA 75% sobre el IVA facturado + ISLR 3% sobre el total.
    No duplica si ya existe una retención del mismo tipo."""
    factura = Factura.query.get_or_404(id)
    if factura.estado == 'anulada':
        flash('No se pueden agregar retenciones a una factura anulada.', 'danger')
        return redirect(url_for('detalle_factura', id=id))
    existentes = {r.tipo for r in factura.retenciones}
    creadas = []
    # IVA real = total - subtotal (la columna 'impuesto' guarda la tasa, no el monto)
    iva_real = round(float(factura.total or 0) - float(factura.subtotal or 0), 2)
    if iva_real > 0 and 'iva' not in existentes:
        db.session.add(RetencionFactura(
            factura_id=factura.id, tipo='iva', porcentaje=75.0, base=iva_real,
            monto=round(iva_real * 0.75, 2), numero_comprobante='',
            observaciones='Retención IVA 75% SENIAT (estándar)',
            registrado_por_id=current_user.id))
        creadas.append('IVA 75%')
    if 'islr' not in existentes:
        base_islr = float(factura.total_ajustado or 0)
        db.session.add(RetencionFactura(
            factura_id=factura.id, tipo='islr', porcentaje=3.0, base=base_islr,
            monto=round(base_islr * 0.03, 2), numero_comprobante='',
            observaciones='Retención ISLR 3% SENIAT (estándar)',
            registrado_por_id=current_user.id))
        creadas.append('ISLR 3%')
    db.session.commit()
    if creadas:
        flash(f'Retenciones estándar aplicadas: {" + ".join(creadas)}. '
              f'Saldo neto: {factura.saldo_pendiente:,.2f}.', 'success')
    else:
        flash('La factura ya tiene retenciones de ambos tipos registradas.', 'info')
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/<int:id>/recibo')
@login_required
def recibo_pago(id):
    """Recibo de pago imprimible: pagos, retenciones y saldo de la factura."""
    factura = Factura.query.get_or_404(id)
    empresa = Empresa.query.first()
    # Si hay detalle multipago usarlo; si no, los pagos legados
    detalles = list(factura.pagos_detalle or [])
    pagos = factura.pagos
    return render_template('facturacion/recibo.html', factura=factura,
                           empresa=empresa, pagos=pagos, detalles=detalles)


@app.route('/facturacion/<int:id>/retencion/<int:rid>/eliminar', methods=['POST'])
@login_required
def eliminar_retencion(id, rid):
    ret = RetencionFactura.query.get_or_404(rid)
    if ret.factura_id != id:
        abort(404)
    db.session.delete(ret)
    db.session.commit()
    flash('Retención eliminada.', 'info')
    return redirect(url_for('detalle_factura', id=id))


@app.route('/facturacion/retenciones')
@login_required
def listado_retenciones():
    """Reporte consolidado de retenciones practicadas."""
    tipo = request.args.get('tipo', '')
    q = RetencionFactura.query.join(Factura)
    if tipo in ('islr', 'iva'):
        q = q.filter(RetencionFactura.tipo == tipo)
    rets = q.order_by(RetencionFactura.fecha.desc()).limit(500).all()
    total_islr = round(sum(r.monto for r in rets if r.tipo == 'islr'), 2)
    total_iva = round(sum(r.monto for r in rets if r.tipo == 'iva'), 2)
    return render_template('facturacion/retenciones.html',
                           retenciones=rets, tipo=tipo,
                           total_islr=total_islr, total_iva=total_iva)


@app.route('/estado_cuenta')
@login_required
def estado_cuenta():
    """Estado de cuenta imprimible por paciente o por empresa afiliadora."""
    paciente_id = request.args.get('paciente_id', type=int)
    empresa_id = request.args.get('empresa_afiliadora_id', type=int)
    paciente = None
    empresa = None
    facturas = []
    pacientes = []
    empresas = []
    if paciente_id:
        paciente = Paciente.query.get_or_404(paciente_id)
        facturas = (Factura.query.filter_by(paciente_id=paciente.id)
                    .filter(Factura.estado != 'anulada')
                    .order_by(Factura.fecha_emision).all())
    elif empresa_id:
        empresa = EmpresaAfiliadora.query.get_or_404(empresa_id)
        pids = [p.id for p in Paciente.query.filter_by(empresa_afiliadora_id=empresa.id).all()]
        if pids:
            facturas = (Factura.query.filter(Factura.paciente_id.in_(pids))
                        .filter(Factura.estado != 'anulada')
                        .order_by(Factura.fecha_emision).all())
    else:
        pacientes = Paciente.query.order_by(Paciente.apellido, Paciente.nombre).limit(500).all()
        empresas = EmpresaAfiliadora.query.order_by(EmpresaAfiliadora.nombre).all()
    from datetime import date
    return render_template('facturacion/estado_cuenta.html',
                           paciente=paciente, empresa=empresa, facturas=facturas,
                           pacientes=pacientes, empresas=empresas,
                           fecha_hoy=date.today())


@app.route('/facturacion/api/servicios')
@login_required
def api_servicios_factura():
    """Endpoint JSON para cargar servicios clínicos en el formulario de factura."""
    servicios = ServicioClinico.query.filter_by().order_by(ServicioClinico.nombre).all()
    return jsonify([{
        'id': s.id, 'nombre': s.nombre,
        'precio': s.precio, 'categoria': s.categoria
    } for s in servicios])

def _convenio_activo_paciente(paciente):
    """Devuelve el convenio vigente del paciente (vía su empresa afiliadora), si existe."""
    if not paciente or not paciente.empresa_afiliadora_id:
        return None
    convenios = (ConvenioEmpresa.query
                 .filter_by(empresa_afiliadora_id=paciente.empresa_afiliadora_id, activo=True)
                 .all())
    for c in convenios:
        if c.vigente_hoy():
            return c
    return None


def _precio_tarifa_para_paciente(tarifa, paciente):
    """Resuelve el precio USD de una tarifa según el financiamiento del paciente.
    Prioridad: seguro > convenio empresa (tarifa especial o % descuento) > empresa > base."""
    if paciente and paciente.seguro_id and tarifa.precio_seguro:
        return tarifa.precio_seguro
    precio = tarifa.precio_base
    if paciente and paciente.empresa_afiliadora_id:
        if tarifa.precio_empresa:
            precio = tarifa.precio_empresa
        convenio = _convenio_activo_paciente(paciente)
        if convenio:
            ct = ConvenioTarifa.query.filter_by(convenio_id=convenio.id,
                                                tarifa_id=tarifa.id).first()
            if ct:
                return ct.precio_convenio
            if convenio.descuento_porcentaje:
                precio = round(precio * (1 - convenio.descuento_porcentaje / 100.0), 2)
    return precio


# ==================== MÓDULO SUSCRIPCIONES / MEMBRESÍAS ====================

@app.route('/suscripciones')
@login_required
def suscripciones():
    planes = PlanSuscripcion.query.order_by(PlanSuscripcion.nombre).all()
    subs = (SuscripcionPaciente.query
            .order_by(SuscripcionPaciente.estado, SuscripcionPaciente.proximo_cobro)
            .all())
    pacientes = Paciente.query.order_by(Paciente.apellido, Paciente.nombre).all()
    hoy = date.today()
    for s in subs:
        if s.estado == 'activa' and s.proximo_cobro and s.proximo_cobro < hoy:
            s.estado = 'vencida'
    db.session.commit()
    return render_template('suscripciones/index.html',
                           planes=planes, suscripciones=subs, pacientes=pacientes, hoy=hoy)


@app.route('/suscripciones/plan/guardar', methods=['POST'])
@login_required
def guardar_plan_suscripcion():
    plan_id = request.form.get('plan_id', type=int)
    plan = PlanSuscripcion.query.get(plan_id) if plan_id else PlanSuscripcion()
    plan.nombre = request.form['nombre'].strip()
    plan.descripcion = request.form.get('descripcion', '').strip()
    plan.precio_mensual = float(request.form.get('precio_mensual') or 0)
    plan.beneficios = request.form.get('beneficios', '').strip()
    plan.activo = 'activo' in request.form
    db.session.add(plan)
    db.session.commit()
    flash(f'Plan "{plan.nombre}" guardado.', 'success')
    return redirect(url_for('suscripciones'))


@app.route('/suscripciones/asignar', methods=['POST'])
@login_required
def asignar_suscripcion():
    paciente = Paciente.query.get_or_404(request.form.get('paciente_id', type=int))
    plan = PlanSuscripcion.query.get_or_404(request.form.get('plan_id', type=int))
    try:
        f_inicio = datetime.strptime(request.form['fecha_inicio'], '%Y-%m-%d').date()
    except Exception:
        f_inicio = date.today()
    # Evitar duplicar suscripción activa al mismo plan
    existe = SuscripcionPaciente.query.filter_by(
        paciente_id=paciente.id, plan_id=plan.id, estado='activa').first()
    if existe:
        flash('El paciente ya tiene una suscripción activa a este plan.', 'warning')
        return redirect(url_for('suscripciones'))
    sub = SuscripcionPaciente(
        paciente_id=paciente.id, plan_id=plan.id,
        fecha_inicio=f_inicio, proximo_cobro=f_inicio,
        observaciones=request.form.get('observaciones', '').strip())
    db.session.add(sub)
    db.session.commit()
    flash(f'Suscripción de {plan.nombre} asignada a {paciente.nombre} {paciente.apellido}.', 'success')
    return redirect(url_for('suscripciones'))


@app.route('/suscripciones/<int:id>/cancelar', methods=['POST'])
@login_required
def cancelar_suscripcion(id):
    sub = SuscripcionPaciente.query.get_or_404(id)
    sub.estado = 'cancelada'
    db.session.commit()
    flash('Suscripción cancelada.', 'info')
    return redirect(url_for('suscripciones'))


@app.route('/suscripciones/<int:id>/cobrar', methods=['POST'])
@login_required
def cobrar_suscripcion(id):
    """Genera la factura de la cuota mensual y avanza el próximo cobro un mes."""
    sub = SuscripcionPaciente.query.get_or_404(id)
    if sub.estado != 'activa':
        flash('La suscripción no está activa.', 'warning')
        return redirect(url_for('suscripciones'))
    plan = sub.plan
    paciente = sub.paciente
    numero, control = _generar_numero_factura()
    subtotal = round(plan.precio_mensual or 0, 2)
    factura = Factura(
        numero_factura=numero, numero_control=control, moneda='USD',
        paciente_id=paciente.id, medico_id=None,
        fecha_vencimiento=sub.proximo_cobro,
        subtotal=subtotal, descuento=0.0, impuesto=0.0, total=subtotal,
        monto_pagado=0.0, metodo_pago='credito', estado='emitida',
        observaciones=f'Cuota mensual — Plan {plan.nombre} (suscripción #{sub.id})',
        creado_por_id=current_user.id)
    db.session.add(factura)
    db.session.flush()
    db.session.add(FacturaItem(
        factura_id=factura.id,
        descripcion=f'Cuota mensual — Plan {plan.nombre}',
        cantidad=1, precio_unitario=subtotal, subtotal=subtotal))
    # Avanzar próximo cobro un mes
    mes = sub.proximo_cobro.month % 12 + 1
    anio = sub.proximo_cobro.year + (1 if sub.proximo_cobro.month == 12 else 0)
    dia = min(sub.proximo_cobro.day, [31, 29 if anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0) else 28,
                                      31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mes - 1])
    sub.proximo_cobro = date(anio, mes, dia)
    db.session.commit()
    try:
        from routes.financiero import financiar_factura_emitida
        financiar_factura_emitida(factura)
    except Exception as _fe:
        app.logger.error(f"Asiento factura suscripción {numero}: {_fe}")
    flash(f'Factura {numero} generada por cuota de {plan.nombre} ({subtotal:,.2f}).', 'success')
    return redirect(url_for('detalle_factura', id=factura.id))


# ==================== RECORDATORIOS PREVENTIVOS ====================

@app.route('/recordatorios/preventivos')
@login_required
def recordatorios_preventivos():
    """Pacientes inactivos: sin consulta/control en los últimos N meses."""
    meses = request.args.get('meses', 6, type=int) or 6
    if meses not in (3, 6, 12, 18):
        meses = 6
    limite = datetime.utcnow() - timedelta(days=meses * 30)

    ultimas = {}
    for c in db.session.query(Consulta.paciente_id, db.func.max(Consulta.fecha_consulta)) \
             .group_by(Consulta.paciente_id).all():
        ultimas[c[0]] = c[1]

    inactivos = []
    nunca = []
    for p in Paciente.query.order_by(Paciente.apellido, Paciente.nombre).all():
        ultima = ultimas.get(p.id)
        item = {'paciente': p, 'ultima': ultima,
                'alertas': bool(p.alertas_medicas or (p.alergias and not p.alergias_ninguna))}
        if ultima is None:
            nunca.append(item)
        elif ultima < limite:
            item['dias'] = (datetime.utcnow() - ultima).days
            inactivos.append(item)
    inactivos.sort(key=lambda x: -x['dias'])
    return render_template('pacientes/inactivos.html',
                           inactivos=inactivos, nunca=nunca,
                           meses=meses, total=len(inactivos) + len(nunca))


# ==================== CONVENIOS EMPRESARIALES ====================

@app.route('/convenios')
@login_required
def convenios():
    convs = (ConvenioEmpresa.query
             .order_by(ConvenioEmpresa.activo.desc(), ConvenioEmpresa.nombre)
             .all())
    empresas = EmpresaAfiliadora.query.order_by(EmpresaAfiliadora.nombre).all()
    tarifas = TarifaServicio.query.filter_by(activo=True).order_by(TarifaServicio.nombre).all()
    return render_template('convenios/index.html',
                           convenios=convs, empresas=empresas, tarifas=tarifas, hoy=date.today())


@app.route('/convenios/guardar', methods=['POST'])
@login_required
def guardar_convenio():
    conv_id = request.form.get('convenio_id', type=int)
    conv = ConvenioEmpresa.query.get(conv_id) if conv_id else ConvenioEmpresa()
    conv.empresa_afiliadora_id = int(request.form['empresa_afiliadora_id'])
    conv.nombre = request.form['nombre'].strip()
    conv.descuento_porcentaje = float(request.form.get('descuento_porcentaje') or 0)
    try:
        conv.fecha_inicio = datetime.strptime(request.form['fecha_inicio'], '%Y-%m-%d').date()
    except Exception:
        conv.fecha_inicio = date.today()
    ff = request.form.get('fecha_fin', '').strip()
    conv.fecha_fin = datetime.strptime(ff, '%Y-%m-%d').date() if ff else None
    conv.activo = 'activo' in request.form
    conv.observaciones = request.form.get('observaciones', '').strip()
    db.session.add(conv)
    db.session.commit()
    flash(f'Convenio "{conv.nombre}" guardado.', 'success')
    return redirect(url_for('convenios'))


@app.route('/convenios/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_convenio(id):
    conv = ConvenioEmpresa.query.get_or_404(id)
    db.session.delete(conv)
    db.session.commit()
    flash('Convenio eliminado.', 'info')
    return redirect(url_for('convenios'))


@app.route('/convenios/<int:id>/tarifa/agregar', methods=['POST'])
@login_required
def agregar_tarifa_convenio(id):
    conv = ConvenioEmpresa.query.get_or_404(id)
    tarifa = TarifaServicio.query.get_or_404(request.form.get('tarifa_id', type=int))
    precio = float(request.form.get('precio_convenio') or 0)
    ct = ConvenioTarifa.query.filter_by(convenio_id=conv.id, tarifa_id=tarifa.id).first()
    if ct:
        ct.precio_convenio = precio
    else:
        db.session.add(ConvenioTarifa(convenio_id=conv.id, tarifa_id=tarifa.id,
                                      precio_convenio=precio))
    db.session.commit()
    flash(f'Tarifa especial de "{tarifa.nombre}" agregada al convenio.', 'success')
    return redirect(url_for('convenios'))


@app.route('/convenios/tarifa/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_tarifa_convenio(id):
    ct = ConvenioTarifa.query.get_or_404(id)
    db.session.delete(ct)
    db.session.commit()
    flash('Tarifa especial eliminada.', 'info')
    return redirect(url_for('convenios'))


@app.route('/convenios/reporte')
@login_required
def reporte_convenio():
    """Consumo consolidado de una empresa: facturas de todos sus pacientes afiliados."""
    empresa_id = request.args.get('empresa_id', type=int)
    desde = request.args.get('desde', '').strip()
    hasta = request.args.get('hasta', '').strip()
    empresas = EmpresaAfiliadora.query.order_by(EmpresaAfiliadora.nombre).all()
    empresa = EmpresaAfiliadora.query.get(empresa_id) if empresa_id else None
    facturas = []
    total = 0.0
    if empresa:
        pids = [p.id for p in Paciente.query.filter_by(empresa_afiliadora_id=empresa.id).all()]
        q = Factura.query.filter(Factura.paciente_id.in_(pids or [0])).filter(
            Factura.estado != 'anulada')
        if desde:
            try:
                q = q.filter(Factura.fecha_emision >= datetime.strptime(desde, '%Y-%m-%d'))
            except Exception:
                pass
        if hasta:
            try:
                q = q.filter(Factura.fecha_emision <= datetime.strptime(hasta, '%Y-%m-%d') + timedelta(days=1))
            except Exception:
                pass
        facturas = q.order_by(Factura.fecha_emision).all()
        total = round(sum(f.total_ajustado for f in facturas), 2)
    return render_template('convenios/reporte.html',
                           empresas=empresas, empresa=empresa, facturas=facturas,
                           total=total, desde=desde, hasta=hasta)


# ==================== FIN MÓDULO DE FACTURACIÓN ====================

# ==================== MÓDULO DE FARMACIA ====================

def _generar_numero_despacho():
    ultimo = DespachoMedicamento.query.order_by(DespachoMedicamento.id.desc()).first()
    num = (ultimo.id + 1) if ultimo else 1
    return f'DSP-{num:05d}'


def _registrar_movimiento(medicamento, tipo, cantidad, motivo, referencia='', usuario_id=None):
    """Registra un movimiento de inventario y actualiza el stock."""
    stock_ant = medicamento.stock
    medicamento.stock = max(0, medicamento.stock + cantidad)
    mov = MovimientoInventario(
        medicamento_id=medicamento.id,
        tipo=tipo,
        cantidad=cantidad,
        stock_anterior=stock_ant,
        stock_nuevo=medicamento.stock,
        motivo=motivo,
        referencia=referencia,
        usuario_id=usuario_id
    )
    db.session.add(mov)
    return mov


# --- Dashboard Farmacia ---
@app.route('/farmacia')
@login_required
def farmacia():
    from datetime import date
    from sqlalchemy import func
    hoy = date.today()
    # KPIs
    total_meds = Medicamento.query.filter_by(activo=True).count()
    sin_stock = Medicamento.query.filter(Medicamento.activo == True,
                                         Medicamento.stock <= 0).count()
    bajo_stock = Medicamento.query.filter(Medicamento.activo == True,
                                          Medicamento.stock > 0,
                                          Medicamento.stock <= Medicamento.stock_minimo).count()
    por_vencer = Medicamento.query.filter(Medicamento.activo == True,
                                          Medicamento.fecha_vencimiento != None,
                                          Medicamento.fecha_vencimiento <= date(hoy.year, hoy.month + 1 if hoy.month < 12 else 1, hoy.day)).count()
    vencidos = Medicamento.query.filter(Medicamento.activo == True,
                                         Medicamento.fecha_vencimiento != None,
                                         Medicamento.fecha_vencimiento < hoy).count()
    # Alertas: medicamentos críticos
    alertas = Medicamento.query.filter(
        Medicamento.activo == True,
        db.or_(
            Medicamento.stock <= Medicamento.stock_minimo,
            db.and_(Medicamento.fecha_vencimiento != None,
                    Medicamento.fecha_vencimiento < hoy)
        )
    ).order_by(Medicamento.stock.asc()).limit(10).all()
    # Últimos movimientos
    ultimos_movs = MovimientoInventario.query.order_by(
        MovimientoInventario.fecha.desc()).limit(8).all()
    # Últimos despachos
    ultimos_despachos = DespachoMedicamento.query.order_by(
        DespachoMedicamento.fecha.desc()).limit(5).all()
    # Inventario completo para la pestaña del hub
    inventario_meds = (Medicamento.query.filter_by(activo=True)
                       .order_by(Medicamento.nombre).all())
    # Módulos del hub (accesos rápidos hacia las rutas reales)
    modulos = [
        # Inventario
        {'grupo': 'inventario', 'nombre': 'Inventario de Medicamentos', 'desc': 'Control de existencias y lotes',
         'icon': 'fa-pills', 'color': '#2563eb', 'bg': '#eff6ff', 'url': url_for('farmacia_inventario')},
        {'grupo': 'inventario', 'nombre': 'Insumos y Material Médico', 'desc': 'Jeringas, gasas y descartables',
         'icon': 'fa-syringe', 'color': '#0284c7', 'bg': '#f0f9ff', 'url': url_for('insumos')},
        {'grupo': 'inventario', 'nombre': 'Ajustes / Kárdex', 'desc': 'Entradas, salidas y auditoría',
         'icon': 'fa-sliders', 'color': '#4f46e5', 'bg': '#eef2ff', 'url': url_for('ajustes_inventario')},
        {'grupo': 'inventario', 'nombre': 'Almacenes Múltiples', 'desc': 'Farmacia central y depósitos',
         'icon': 'fa-warehouse', 'color': '#7c3aed', 'bg': '#f5f3ff', 'url': url_for('almacenes')},
        {'grupo': 'inventario', 'nombre': 'Traslados', 'desc': 'Movimientos entre almacenes',
         'icon': 'fa-arrow-right-arrow-left', 'color': '#9333ea', 'bg': '#faf5ff', 'url': url_for('traslados_almacen')},
        # Despachos
        {'grupo': 'despachos', 'nombre': 'Despachos a Pacientes y Piso', 'desc': 'Entrega a consultas y pisos',
         'icon': 'fa-box-open', 'color': '#059669', 'bg': '#ecfdf5', 'url': url_for('farmacia_despachos')},
        {'grupo': 'despachos', 'nombre': 'Notas de Despacho', 'desc': 'Comprobantes de salida',
         'icon': 'fa-file-lines', 'color': '#0d9488', 'bg': '#f0fdfa', 'url': url_for('notas_despacho')},
        {'grupo': 'despachos', 'nombre': 'Servicios Farmacéuticos', 'desc': 'Atención y seguimiento',
         'icon': 'fa-hand-holding-heart', 'color': '#0891b2', 'bg': '#ecfeff', 'url': url_for('servicios')},
        # Compras
        {'grupo': 'compras', 'nombre': 'Dashboard de Compras', 'desc': 'Indicadores de abastecimiento',
         'icon': 'fa-chart-pie', 'color': '#d97706', 'bg': '#fffbeb', 'url': url_for('compras_dashboard')},
        {'grupo': 'compras', 'nombre': 'Solicitudes / Requisiciones', 'desc': 'Pedidos internos de reposición',
         'icon': 'fa-clipboard-list', 'color': '#ea580c', 'bg': '#fff7ed', 'url': url_for('solicitudes_internas')},
        {'grupo': 'compras', 'nombre': 'Licitaciones y Proveedores', 'desc': 'Cotizaciones y catálogo',
         'icon': 'fa-handshake', 'color': '#e11d48', 'bg': '#fff1f2', 'url': url_for('proveedores')},
        {'grupo': 'compras', 'nombre': 'Órdenes de Compra', 'desc': 'Emisión y seguimiento',
         'icon': 'fa-file-signature', 'color': '#2563eb', 'bg': '#eff6ff', 'url': url_for('ordenes_compra')},
        {'grupo': 'compras', 'nombre': 'Registro de Compras / Gastos', 'desc': 'Facturas de proveedores',
         'icon': 'fa-receipt', 'color': '#475569', 'bg': '#f1f5f9', 'url': url_for('registros_compra')},
        {'grupo': 'compras', 'nombre': 'Cuentas por Pagar', 'desc': 'Vencimientos y pagos',
         'icon': 'fa-wallet', 'color': '#dc2626', 'bg': '#fef2f2', 'url': url_for('financiero.cuentas_pagar')},
    ]
    grupos_modulos = ['inventario', 'despachos', 'compras']
    return render_template('farmacia/dashboard.html',
                           total_meds=total_meds, sin_stock=sin_stock,
                           bajo_stock=bajo_stock, por_vencer=por_vencer,
                           vencidos=vencidos, alertas=alertas,
                           ultimos_movs=ultimos_movs,
                           ultimos_despachos=ultimos_despachos, hoy=hoy,
                           inventario_meds=inventario_meds,
                           modulos=modulos, grupos_modulos=grupos_modulos)


# --- Inventario ---
@app.route('/farmacia/inventario')
@login_required
def farmacia_inventario():
    from datetime import date
    hoy = date.today()
    categoria = request.args.get('categoria', '')
    estado = request.args.get('estado', '')
    q = request.args.get('q', '')
    query = Medicamento.query.filter_by(activo=True)
    if categoria:
        query = query.filter(Medicamento.categoria.ilike(f'%{categoria}%'))
    if q:
        query = query.filter(db.or_(
            Medicamento.nombre.ilike(f'%{q}%'),
            Medicamento.codigo.ilike(f'%{q}%'),
            Medicamento.principio_activo.ilike(f'%{q}%')
        ))
    meds = query.order_by(Medicamento.nombre).all()
    if estado == 'sin_stock':
        meds = [m for m in meds if m.stock <= 0]
    elif estado == 'critico':
        meds = [m for m in meds if 0 < m.stock <= m.stock_minimo]
    elif estado == 'bajo':
        meds = [m for m in meds if m.stock_minimo < m.stock <= m.stock_minimo * 2]
    elif estado == 'vencido':
        meds = [m for m in meds if m.fecha_vencimiento and m.fecha_vencimiento < hoy]
    categorias = db.session.query(Medicamento.categoria).filter(
        Medicamento.categoria != None, Medicamento.activo == True).distinct().all()
    categorias = [c[0] for c in categorias if c[0]]
    proveedores = Proveedor.query.filter_by(activo=True).order_by(Proveedor.razon_social).all()
    return render_template('farmacia/inventario.html',
                           medicamentos=meds, hoy=hoy,
                           categorias=categorias, proveedores=proveedores,
                           categoria=categoria, estado=estado, q=q)


@app.route('/farmacia/inventario/nuevo', methods=['GET', 'POST'])
@login_required
def farmacia_nuevo_medicamento():
    if request.method == 'POST':
        try:
            med = Medicamento(
                codigo=request.form['codigo'],
                nombre=request.form['nombre'],
                descripcion=request.form.get('descripcion', ''),
                principio_activo=request.form.get('principio_activo', ''),
                presentacion=request.form.get('presentacion', ''),
                categoria=request.form.get('categoria', ''),
                ubicacion=request.form.get('ubicacion', ''),
                proveedor_id=int(request.form['proveedor_id']) if request.form.get('proveedor_id') else None,
                stock=int(request.form.get('stock', 0)),
                stock_minimo=int(request.form.get('stock_minimo', 0)),
                precio_unitario=float(request.form.get('precio_unitario', 0)),
                fecha_vencimiento=datetime.strptime(request.form['fecha_vencimiento'], '%Y-%m-%d').date()
                    if request.form.get('fecha_vencimiento') else None
            )
            db.session.add(med)
            db.session.flush()
            # Registrar movimiento inicial si hay stock
            if med.stock > 0:
                _registrar_movimiento(med, 'entrada', med.stock,
                                      'Stock inicial al registrar medicamento',
                                      usuario_id=current_user.id)
            db.session.commit()
            flash(f'Medicamento "{med.nombre}" registrado exitosamente.', 'success')
            return redirect(url_for('farmacia_inventario'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar: {e}', 'danger')
    proveedores = Proveedor.query.filter_by(activo=True).order_by(Proveedor.razon_social).all()
    return render_template('farmacia/nuevo_medicamento.html', proveedores=proveedores)


@app.route('/farmacia/inventario/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def farmacia_editar_medicamento(id):
    med = Medicamento.query.get_or_404(id)
    if request.method == 'POST':
        try:
            med.nombre = request.form['nombre']
            med.descripcion = request.form.get('descripcion', '')
            med.principio_activo = request.form.get('principio_activo', '')
            med.presentacion = request.form.get('presentacion', '')
            med.categoria = request.form.get('categoria', '')
            med.ubicacion = request.form.get('ubicacion', '')
            med.proveedor_id = int(request.form['proveedor_id']) if request.form.get('proveedor_id') else None
            med.stock_minimo = int(request.form.get('stock_minimo', 0))
            med.precio_unitario = float(request.form.get('precio_unitario', 0))
            med.fecha_vencimiento = datetime.strptime(request.form['fecha_vencimiento'], '%Y-%m-%d').date() \
                if request.form.get('fecha_vencimiento') else None
            db.session.commit()
            flash('Medicamento actualizado correctamente.', 'success')
            return redirect(url_for('farmacia_inventario'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar: {e}', 'danger')
    proveedores = Proveedor.query.filter_by(activo=True).order_by(Proveedor.razon_social).all()
    return render_template('farmacia/editar_medicamento.html', med=med, proveedores=proveedores)


@app.route('/farmacia/inventario/<int:id>/ajuste', methods=['POST'])
@login_required
def farmacia_ajuste_stock(id):
    med = Medicamento.query.get_or_404(id)
    try:
        tipo = request.form.get('tipo', 'ajuste')   # entrada, ajuste
        cantidad = int(request.form['cantidad'])
        if tipo == 'salida':
            cantidad = -abs(cantidad)
        elif tipo == 'entrada':
            cantidad = abs(cantidad)
        motivo = request.form.get('motivo', 'Ajuste manual')
        _registrar_movimiento(med, tipo, cantidad, motivo, usuario_id=current_user.id)
        db.session.commit()
        flash(f'Stock ajustado. Nuevo stock: {med.stock} unidades.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al ajustar stock: {e}', 'danger')
    return redirect(url_for('farmacia_inventario'))


@app.route('/farmacia/inventario/<int:id>/movimientos')
@login_required
def farmacia_movimientos(id):
    med = Medicamento.query.get_or_404(id)
    movimientos = MovimientoInventario.query.filter_by(
        medicamento_id=id).order_by(MovimientoInventario.fecha.desc()).all()
    return render_template('farmacia/movimientos.html', med=med, movimientos=movimientos)


# --- Despacho ---
@app.route('/farmacia/despacho')
@login_required
def farmacia_despachos():
    despachos = DespachoMedicamento.query.order_by(
        DespachoMedicamento.fecha.desc()).limit(100).all()
    return render_template('farmacia/despachos.html', despachos=despachos)


@app.route('/farmacia/despacho/nuevo', methods=['GET', 'POST'])
@login_required
def farmacia_nuevo_despacho():
    if request.method == 'POST':
        try:
            paciente_id = int(request.form['paciente_id'])
            medico_id = int(request.form['medico_id']) if request.form.get('medico_id') else None
            medicamento_id = int(request.form['medicamento_id'])
            cantidad = int(request.form['cantidad'])
            indicaciones = request.form.get('indicaciones', '')
            med = Medicamento.query.get_or_404(medicamento_id)
            if med.stock < cantidad:
                flash(f'Stock insuficiente. Disponible: {med.stock} unidades.', 'danger')
                raise ValueError('Stock insuficiente')
            total = round(cantidad * med.precio_unitario, 2)
            despacho = DespachoMedicamento(
                numero_despacho=_generar_numero_despacho(),
                paciente_id=paciente_id,
                medico_id=medico_id,
                medicamento_id=medicamento_id,
                cantidad=cantidad,
                precio_unitario=med.precio_unitario,
                total=total,
                indicaciones=indicaciones,
                estado='despachado',
                despachado_por_id=current_user.id
            )
            db.session.add(despacho)
            db.session.flush()
            _registrar_movimiento(med, 'salida', -cantidad,
                                  f'Despacho {despacho.numero_despacho}',
                                  referencia=despacho.numero_despacho,
                                  usuario_id=current_user.id)
            db.session.commit()
            flash(f'Despacho {despacho.numero_despacho} registrado exitosamente.', 'success')
            return redirect(url_for('farmacia_despachos'))
        except ValueError:
            db.session.rollback()
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar despacho: {e}', 'danger')
    pacientes = Paciente.query.order_by(Paciente.apellido).all()
    medicos = Medico.query.order_by(Medico.apellido).all()
    medicamentos = Medicamento.query.filter(Medicamento.activo == True,
                                             Medicamento.stock > 0).order_by(Medicamento.nombre).all()
    return render_template('farmacia/nuevo_despacho.html',
                           pacientes=pacientes, medicos=medicos, medicamentos=medicamentos)


@app.route('/farmacia/api/medicamento/<int:id>')
@login_required
def farmacia_api_medicamento(id):
    med = Medicamento.query.get_or_404(id)
    return jsonify({'stock': med.stock, 'precio': med.precio_unitario, 'nombre': med.nombre})


# ==================== FIN MÓDULO DE FARMACIA ====================

# Ruta para chat general
@app.route('/chat')
@login_required
def chat():
    mensajes = MensajeChat.query.order_by(MensajeChat.fecha.asc()).all()
    return render_template('chat.html', username=current_user.username, mensajes=mensajes)

# SocketIO: evento para recibir y emitir mensajes
@socketio.on('send_message')
def handle_send_message(data):
    # Guardar mensaje en la base de datos usando los campos correctos
    remitente = data.get('remitente') or data.get('username')
    destinatario = data.get('destinatario')
    if not destinatario:
        destinatario = 'general'
    mensaje = data.get('message')
    nuevo_mensaje = MensajeChat(remitente=remitente, destinatario=destinatario, mensaje=mensaje)
    db.session.add(nuevo_mensaje)
    db.session.commit()
    emit('receive_message', {
        'remitente': remitente,
        'destinatario': destinatario,
        'message': mensaje
    }, broadcast=True)

# ==================== MÓDULO DE ENFERMERÍA ====================

@app.route('/enfermeria/signos', methods=['GET', 'POST'])
@login_required
def enfermeria_signos():
    """Lista y crea registros de signos vitales"""
    if request.method == 'POST':
        try:
            enfermera = Enfermera.query.first()
            if not enfermera:
                flash('No hay enfermeras registradas', 'warning')
                return redirect(url_for('enfermeria_signos'))
            
            registro = RegistroSignosVitalesEnfermeria(
                paciente_id=int(request.form['paciente_id']),
                hospitalizacion_id=int(request.form['hospitalizacion_id']) if request.form.get('hospitalizacion_id') else None,
                enfermera_id=enfermera.id,
                presion_arterial_sistolica=float(request.form['presion_arterial_sistolica']) if request.form.get('presion_arterial_sistolica') else None,
                presion_arterial_diastolica=float(request.form['presion_arterial_diastolica']) if request.form.get('presion_arterial_diastolica') else None,
                frecuencia_cardiaca=int(request.form['frecuencia_cardiaca']) if request.form.get('frecuencia_cardiaca') else None,
                frecuencia_respiratoria=int(request.form['frecuencia_respiratoria']) if request.form.get('frecuencia_respiratoria') else None,
                temperatura=float(request.form['temperatura']) if request.form.get('temperatura') else None,
                saturacion_oxigeno=float(request.form['saturacion_oxigeno']) if request.form.get('saturacion_oxigeno') else None,
                peso=float(request.form['peso']) if request.form.get('peso') else None,
                altura=float(request.form['altura']) if request.form.get('altura') else None,
                glucosa=float(request.form['glucosa']) if request.form.get('glucosa') else None,
                observaciones=request.form.get('observaciones', '')
            )
            db.session.add(registro)
            db.session.commit()
            flash('Registro de signos vitales creado exitosamente', 'success')
            return redirect(url_for('enfermeria_signos'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear registro: {e}', 'danger')
    
    query = RegistroSignosVitalesEnfermeria.query
    paciente_id = request.args.get('paciente_id', type=int)
    fecha_desde = request.args.get('fecha_desde')
    fecha_hasta = request.args.get('fecha_hasta')
    
    if paciente_id:
        query = query.filter_by(paciente_id=paciente_id)
    if fecha_desde:
        query = query.filter(RegistroSignosVitalesEnfermeria.fecha_registro >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
    if fecha_hasta:
        query = query.filter(RegistroSignosVitalesEnfermeria.fecha_registro <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
    
    signos = query.order_by(RegistroSignosVitalesEnfermeria.fecha_registro.desc()).all()
    pacientes = Paciente.query.all()
    hospitalizaciones = Hospitalizacion.query.filter_by(estado='activa').all()
    
    return render_template('enfermeria/signos.html', signos=signos, pacientes=pacientes, hospitalizaciones=hospitalizaciones)

@app.route('/enfermeria/signos/<int:id>/detalle')
@login_required
def detalle_signo(id):
    """Detalle de un registro de signos vitales"""
    signo = RegistroSignosVitalesEnfermeria.query.get_or_404(id)
    return jsonify({
        'paciente': f"{signo.paciente.nombre} {signo.paciente.apellido}",
        'enfermera': f"{signo.enfermera.nombre} {signo.enfermera.apellido}",
        'fecha': signo.fecha_registro.strftime('%d/%m/%Y %H:%M'),
        'presion': f"{signo.presion_arterial_sistolica|int}/{signo.presion_arterial_diastolica|int} mmHg" if signo.presion_arterial_sistolica else None,
        'fc': signo.frecuencia_cardiaca,
        'fr': signo.frecuencia_respiratoria,
        'temp': signo.temperatura,
        'spo2': signo.saturacion_oxigeno,
        'peso': signo.peso,
        'altura': signo.altura,
        'glucosa': signo.glucosa,
        'observaciones': signo.observaciones
    })

@app.route('/enfermeria/evaluaciones', methods=['GET', 'POST'])
@login_required
def enfermeria_evaluaciones():
    """Lista y crea evaluaciones de enfermería"""
    if request.method == 'POST':
        try:
            enfermera = Enfermera.query.first()
            if not enfermera:
                flash('No hay enfermeras registradas', 'warning')
                return redirect(url_for('enfermeria_evaluaciones'))
            
            evaluacion = EvaluacionEnfermeria(
                paciente_id=int(request.form['paciente_id']),
                hospitalizacion_id=int(request.form['hospitalizacion_id']) if request.form.get('hospitalizacion_id') else None,
                enfermera_id=enfermera.id,
                nivel_conciencia=request.form.get('nivel_conciencia'),
                nivel_dolor=int(request.form['nivel_dolor']) if request.form.get('nivel_dolor') else None,
                estado_piel=request.form.get('estado_piel'),
                estado_mucosas=request.form.get('estado_mucosas'),
                estado_respiratorio=request.form.get('estado_respiratorio'),
                estado_cardiovascular=request.form.get('estado_cardiovascular'),
                estado_gastrointestinal=request.form.get('estado_gastrointestinal'),
                estado_genitourinario=request.form.get('estado_genitourinario'),
                estado_musculoesqueletico=request.form.get('estado_musculoesqueletico'),
                observaciones=request.form.get('observaciones', '')
            )
            db.session.add(evaluacion)
            db.session.commit()
            flash('Evaluación creada exitosamente', 'success')
            return redirect(url_for('enfermeria_evaluaciones'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al crear evaluación: {e}', 'danger')
    
    query = EvaluacionEnfermeria.query
    paciente_id = request.args.get('paciente_id', type=int)
    fecha_desde = request.args.get('fecha_desde')
    fecha_hasta = request.args.get('fecha_hasta')
    
    if paciente_id:
        query = query.filter_by(paciente_id=paciente_id)
    if fecha_desde:
        query = query.filter(EvaluacionEnfermeria.fecha_evaluacion >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
    if fecha_hasta:
        query = query.filter(EvaluacionEnfermeria.fecha_evaluacion <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
    
    evaluaciones = query.order_by(EvaluacionEnfermeria.fecha_evaluacion.desc()).all()
    pacientes = Paciente.query.all()
    hospitalizaciones = Hospitalizacion.query.filter_by(estado='activa').all()
    
    return render_template('enfermeria/evaluaciones.html', evaluaciones=evaluaciones, pacientes=pacientes, hospitalizaciones=hospitalizaciones)

@app.route('/enfermeria/evaluaciones/<int:id>/detalle')
@login_required
def detalle_evaluacion(id):
    """Detalle de una evaluación"""
    evaluacion = EvaluacionEnfermeria.query.get_or_404(id)
    return jsonify({
        'paciente': f"{evaluacion.paciente.nombre} {evaluacion.paciente.apellido}",
        'enfermera': f"{evaluacion.enfermera.nombre} {evaluacion.enfermera.apellido}",
        'fecha': evaluacion.fecha_evaluacion.strftime('%d/%m/%Y %H:%M'),
        'conciencia': evaluacion.nivel_conciencia,
        'dolor': evaluacion.nivel_dolor,
        'piel': evaluacion.estado_piel,
        'mucosas': evaluacion.estado_mucosas,
        'respiratorio': evaluacion.estado_respiratorio,
        'cardiovascular': evaluacion.estado_cardiovascular,
        'gastrointestinal': evaluacion.estado_gastrointestinal,
        'genitourinario': evaluacion.estado_genitourinario,
        'musculoesqueletico': evaluacion.estado_musculoesqueletico,
        'observaciones': evaluacion.observaciones
    })

@app.route('/enfermeria/curaciones', methods=['GET', 'POST'])
@login_required
def enfermeria_curaciones():
    """Lista y crea registros de curaciones"""
    if request.method == 'POST':
        try:
            enfermera = Enfermera.query.first()
            if not enfermera:
                flash('No hay enfermeras registradas', 'warning')
                return redirect(url_for('enfermeria_curaciones'))
            
            curacion = RegistroCuracionEnfermeria(
                paciente_id=int(request.form['paciente_id']),
                hospitalizacion_id=int(request.form['hospitalizacion_id']) if request.form.get('hospitalizacion_id') else None,
                enfermera_id=enfermera.id,
                localizacion_herida=request.form.get('localizacion_herida'),
                tipo_herida=request.form.get('tipo_herida'),
                estado_herida=request.form.get('estado_herida'),
                tamano_herida=request.form.get('tamano_herida'),
                tipo_curacion=request.form.get('tipo_curacion'),
                materiales_usados=request.form.get('materiales_usados'),
                dolor_procedimiento=int(request.form['dolor_procedimiento']) if request.form.get('dolor_procedimiento') else None,
                observaciones=request.form.get('observaciones', '')
            )
            db.session.add(curacion)
            db.session.commit()
            flash('Curación registrada exitosamente', 'success')
            return redirect(url_for('enfermeria_curaciones'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar curación: {e}', 'danger')
    
    query = RegistroCuracionEnfermeria.query
    paciente_id = request.args.get('paciente_id', type=int)
    fecha_desde = request.args.get('fecha_desde')
    fecha_hasta = request.args.get('fecha_hasta')
    
    if paciente_id:
        query = query.filter_by(paciente_id=paciente_id)
    if fecha_desde:
        query = query.filter(RegistroCuracionEnfermeria.fecha_curacion >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
    if fecha_hasta:
        query = query.filter(RegistroCuracionEnfermeria.fecha_curacion <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
    
    curaciones = query.order_by(RegistroCuracionEnfermeria.fecha_curacion.desc()).all()
    pacientes = Paciente.query.all()
    hospitalizaciones = Hospitalizacion.query.filter_by(estado='activa').all()
    
    return render_template('enfermeria/curaciones.html', curaciones=curaciones, pacientes=pacientes, hospitalizaciones=hospitalizaciones)

@app.route('/enfermeria/curaciones/<int:id>/detalle')
@login_required
def detalle_curacion(id):
    """Detalle de una curación"""
    curacion = RegistroCuracionEnfermeria.query.get_or_404(id)
    return jsonify({
        'paciente': f"{curacion.paciente.nombre} {curacion.paciente.apellido}",
        'enfermera': f"{curacion.enfermera.nombre} {curacion.enfermera.apellido}",
        'fecha': curacion.fecha_curacion.strftime('%d/%m/%Y %H:%M'),
        'localizacion': curacion.localizacion_herida,
        'tipo_herida': curacion.tipo_herida,
        'estado_herida': curacion.estado_herida,
        'tamano': curacion.tamano_herida,
        'tipo_curacion': curacion.tipo_curacion,
        'materiales': curacion.materiales_usados,
        'dolor': curacion.dolor_procedimiento,
        'observaciones': curacion.observaciones
    })

@app.route('/enfermeria/tratamientos', methods=['GET', 'POST'])
@login_required
def enfermeria_tratamientos():
    """Lista y crea administraciones de tratamientos"""
    if request.method == 'POST':
        try:
            enfermera = _enfermera_fijada() or Enfermera.query.first()
            if not enfermera:
                flash('No hay enfermeras registradas', 'warning')
                return redirect(url_for('enfermeria_tratamientos'))
            
            admin = AdministracionTratamientoEnfermeria(
                paciente_id=int(request.form['paciente_id']),
                hospitalizacion_id=int(request.form['hospitalizacion_id']) if request.form.get('hospitalizacion_id') else None,
                tratamiento_id=int(request.form['tratamiento_id']) if request.form.get('tratamiento_id') else None,
                medicamento_id=int(request.form['medicamento_id']) if request.form.get('medicamento_id') else None,
                enfermera_id=enfermera.id,
                dosis=request.form.get('dosis'),
                via_administracion=request.form.get('via_administracion'),
                frecuencia=request.form.get('frecuencia'),
                observaciones=request.form.get('observaciones', ''),
                reacciones_adversas=request.form.get('reacciones_adversas', '')
            )
            db.session.add(admin)
            db.session.commit()
            flash('Administración registrada exitosamente', 'success')
            return redirect(url_for('enfermeria_tratamientos'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar administración: {e}', 'danger')
    
    query = AdministracionTratamientoEnfermeria.query
    paciente_id = request.args.get('paciente_id', type=int)
    fecha_desde = request.args.get('fecha_desde')
    fecha_hasta = request.args.get('fecha_hasta')
    
    if paciente_id:
        query = query.filter_by(paciente_id=paciente_id)
    if fecha_desde:
        query = query.filter(AdministracionTratamientoEnfermeria.fecha_administracion >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
    if fecha_hasta:
        query = query.filter(AdministracionTratamientoEnfermeria.fecha_administracion <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
    
    administraciones = query.order_by(AdministracionTratamientoEnfermeria.fecha_administracion.desc()).all()
    pacientes = Paciente.query.all()
    hospitalizaciones = Hospitalizacion.query.filter_by(estado='activa').all()
    tratamientos = Tratamiento.query.all()
    medicamentos = Medicamento.query.all()
    
    return render_template('enfermeria/tratamientos.html', administraciones=administraciones, pacientes=pacientes, hospitalizaciones=hospitalizaciones, tratamientos=tratamientos, medicamentos=medicamentos)

@app.route('/enfermeria/tratamientos/<int:id>/detalle')
@login_required
def detalle_administracion(id):
    """Detalle de una administración"""
    admin = AdministracionTratamientoEnfermeria.query.get_or_404(id)
    return jsonify({
        'paciente': f"{admin.paciente.nombre} {admin.paciente.apellido}",
        'enfermera': f"{admin.enfermera.nombre} {admin.enfermera.apellido}",
        'fecha': admin.fecha_administracion.strftime('%d/%m/%Y %H:%M'),
        'tratamiento': admin.tratamiento.nombre_tratamiento if admin.tratamiento else None,
        'medicamento': admin.medicamento.nombre if admin.medicamento else None,
        'dosis': admin.dosis,
        'via': admin.via_administracion,
        'frecuencia': admin.frecuencia,
        'observaciones': admin.observaciones,
        'reacciones': admin.reacciones_adversas
    })

# ==================== FIN MÓDULO DE ENFERMERÍA ====================

# ==================== MÓDULO COMPRAS E INVENTARIO AVANZADO ====================

@app.route('/compras')
@login_required
def compras_dashboard():
    total_ordenes = OrdenCompra.query.count()
    ordenes_pendientes = OrdenCompra.query.filter_by(estado='borrador').count()
    total_almacenes = Almacen.query.filter_by(activo=True).count()
    solicitudes_pendientes = SolicitudInterna.query.filter_by(estado='pendiente').count()
    from datetime import date
    inicio_mes = date.today().replace(day=1)
    compras_mes = RegistroCompra.query.filter(RegistroCompra.fecha_compra >= inicio_mes).count()
    ajustes_recientes = AjusteInventario.query.order_by(AjusteInventario.fecha_ajuste.desc()).limit(5).all()
    return render_template('compras/index.html',
        total_ordenes=total_ordenes, ordenes_pendientes=ordenes_pendientes,
        total_almacenes=total_almacenes, solicitudes_pendientes=solicitudes_pendientes,
        compras_mes=compras_mes, ajustes_recientes=ajustes_recientes)

@app.route('/compras/ordenes', methods=['GET', 'POST'])
@login_required
def ordenes_compra():
    if request.method == 'POST':
        from datetime import date as dt_date
        year = datetime.utcnow().year
        count = OrdenCompra.query.filter(OrdenCompra.numero.like(f'OC-{year}-%')).count() + 1
        numero = f'OC-{year}-{count:04d}'
        proveedor_id = request.form.get('proveedor_id')
        fecha_entrega = request.form.get('fecha_entrega_esperada')
        observaciones = request.form.get('observaciones', '')
        orden = OrdenCompra(
            numero=numero, proveedor_id=proveedor_id,
            fecha_entrega_esperada=datetime.strptime(fecha_entrega, '%Y-%m-%d').date() if fecha_entrega else None,
            observaciones=observaciones, creado_por_id=current_user.id
        )
        db.session.add(orden)
        db.session.flush()
        descripciones = request.form.getlist('descripcion[]')
        cantidades = request.form.getlist('cantidad[]')
        precios = request.form.getlist('precio_unitario[]')
        meds = request.form.getlist('medicamento_id[]')
        ins = request.form.getlist('insumo_id[]')
        subtotal = 0.0
        for i in range(len(descripciones)):
            if not descripciones[i]:
                continue
            cant = float(cantidades[i] or 0)
            precio = float(precios[i] or 0)
            sub = cant * precio
            subtotal += sub
            item = OrdenCompraItem(
                orden_id=orden.id, descripcion=descripciones[i],
                cantidad=cant, precio_unitario=precio, subtotal=sub,
                medicamento_id=int(meds[i]) if meds[i] else None,
                insumo_id=int(ins[i]) if ins[i] else None
            )
            db.session.add(item)
        iva = subtotal * 0.16
        orden.subtotal = subtotal
        orden.total = subtotal + iva
        db.session.commit()
        flash(f'Orden de compra {numero} creada exitosamente.', 'success')
        return redirect(url_for('ordenes_compra'))
    estado_filtro = request.args.get('estado', '')
    q = OrdenCompra.query
    if estado_filtro:
        q = q.filter_by(estado=estado_filtro)
    ordenes = q.order_by(OrdenCompra.fecha_emision.desc()).all()
    proveedores = Proveedor.query.filter_by(activo=True).all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    insumos = Insumo.query.all()
    return render_template('compras/ordenes.html', ordenes=ordenes, proveedores=proveedores,
        medicamentos=medicamentos, insumos=insumos, estado_filtro=estado_filtro)

@app.route('/compras/ordenes/<int:id>')
@login_required
def detalle_orden_compra(id):
    orden = OrdenCompra.query.get_or_404(id)
    return render_template('compras/detalle_orden.html', orden=orden)

@app.route('/compras/ordenes/<int:id>/aprobar', methods=['POST'])
@login_required
def aprobar_orden_compra(id):
    orden = OrdenCompra.query.get_or_404(id)
    orden.estado = 'aprobada'
    orden.aprobado_por_id = current_user.id
    orden.fecha_aprobacion = datetime.utcnow()
    db.session.commit()
    flash('Orden aprobada correctamente.', 'success')
    return redirect(url_for('detalle_orden_compra', id=id))

@app.route('/compras/ordenes/<int:id>/recibir', methods=['POST'])
@login_required
def recibir_orden_compra(id):
    orden = OrdenCompra.query.get_or_404(id)
    for item in orden.items:
        cant = float(request.form.get(f'recibido_{item.id}', item.cantidad))
        item.cantidad_recibida = cant
        if item.medicamento_id:
            med = Medicamento.query.get(item.medicamento_id)
            if med:
                old_stock = med.stock
                med.stock += int(cant)
                mov = MovimientoInventario(medicamento_id=med.id, tipo='entrada',
                    cantidad=int(cant), stock_anterior=old_stock, stock_nuevo=med.stock,
                    motivo=f'Recepción OC {orden.numero}', referencia=orden.numero,
                    usuario_id=current_user.id)
                db.session.add(mov)
        if item.insumo_id:
            ins = Insumo.query.get(item.insumo_id)
            if ins:
                ins.stock += int(cant)
    orden.estado = 'recibida'
    db.session.commit()
    flash('Orden marcada como recibida. Stock actualizado.', 'success')
    return redirect(url_for('detalle_orden_compra', id=id))

@app.route('/compras/ordenes/<int:id>/cancelar', methods=['POST'])
@login_required
def cancelar_orden_compra(id):
    orden = OrdenCompra.query.get_or_404(id)
    orden.estado = 'cancelada'
    db.session.commit()
    flash('Orden cancelada.', 'warning')
    return redirect(url_for('ordenes_compra'))

@app.route('/compras/registros', methods=['GET', 'POST'])
@login_required
def registros_compra():
    if request.method == 'POST':
        year = datetime.utcnow().year
        count = RegistroCompra.query.filter(RegistroCompra.numero.like(f'RC-{year}-%')).count() + 1
        numero = f'RC-{year}-{count:04d}'
        fecha_compra_str = request.form.get('fecha_compra')
        fecha_compra = datetime.strptime(fecha_compra_str, '%Y-%m-%d').date() if fecha_compra_str else datetime.utcnow().date()
        compra = RegistroCompra(
            numero=numero,
            tipo=request.form.get('tipo'),
            proveedor_id=request.form.get('proveedor_id') or None,
            concepto=request.form.get('concepto'),
            descripcion=request.form.get('descripcion', ''),
            metodo_pago=request.form.get('metodo_pago', 'efectivo'),
            referencia_pago=request.form.get('referencia_pago', ''),
            fecha_compra=fecha_compra,
            registrado_por_id=current_user.id,
            almacen_id=request.form.get('almacen_id') or None,
            estado=request.form.get('estado', 'pendiente')
        )
        db.session.add(compra)
        db.session.flush()
        descripciones = request.form.getlist('descripcion[]')
        cantidades = request.form.getlist('cantidad[]')
        precios = request.form.getlist('precio_unitario[]')
        meds = request.form.getlist('medicamento_id[]')
        ins = request.form.getlist('insumo_id[]')
        subtotal = 0.0
        for i in range(len(descripciones)):
            if not descripciones[i]:
                continue
            cant = float(cantidades[i] or 0)
            precio = float(precios[i] or 0)
            sub = cant * precio
            subtotal += sub
            item = RegistroCompraItem(
                compra_id=compra.id, descripcion=descripciones[i],
                cantidad=cant, precio_unitario=precio, subtotal=sub,
                medicamento_id=int(meds[i]) if meds[i] else None,
                insumo_id=int(ins[i]) if ins[i] else None
            )
            db.session.add(item)
        iva_pct = float(request.form.get('impuesto', 0))
        iva = subtotal * (iva_pct / 100)
        compra.monto_subtotal = subtotal
        compra.impuesto = iva_pct
        compra.monto_total = subtotal + iva
        db.session.commit()
        # ---- Motor contable automático (inventario/gastos + IVA crédito fiscal) ----
        try:
            from routes.financiero import financiar_compra_registrada
            financiar_compra_registrada(
                compra,
                cuenta_bancaria_id=request.form.get('cuenta_bancaria_id') or None,
                caja_id=request.form.get('caja_id') or None)
        except Exception as _fe:
            app.logger.error(f"Asiento automático de compra {compra.numero}: {_fe}")
        flash(f'Registro de compra {numero} guardado.', 'success')
        return redirect(url_for('registros_compra'))
    registros = RegistroCompra.query.order_by(RegistroCompra.fecha_compra.desc()).all()
    proveedores = Proveedor.query.filter_by(activo=True).all()
    almacenes = Almacen.query.filter_by(activo=True).all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    insumos = Insumo.query.all()
    return render_template('compras/registros.html', registros=registros, proveedores=proveedores,
        almacenes=almacenes, medicamentos=medicamentos, insumos=insumos)

@app.route('/compras/ajustes', methods=['GET', 'POST'])
@login_required
def ajustes_inventario():
    if request.method == 'POST':
        year = datetime.utcnow().year
        count = AjusteInventario.query.filter(AjusteInventario.numero.like(f'AJ-{year}-%')).count() + 1
        numero = f'AJ-{year}-{count:04d}'
        tipo = request.form.get('tipo')
        med_id = request.form.get('medicamento_id') or None
        ins_id = request.form.get('insumo_id') or None
        cantidad = float(request.form.get('cantidad', 0))
        costo = float(request.form.get('costo_unitario', 0))
        cantidad_anterior = 0
        if med_id:
            med = Medicamento.query.get(int(med_id))
            if med:
                cantidad_anterior = med.stock
                if tipo in ('entrada', 'ajuste_positivo', 'devolucion'):
                    med.stock += int(cantidad)
                else:
                    med.stock = max(0, med.stock - int(cantidad))
                mov = MovimientoInventario(medicamento_id=med.id, tipo=tipo,
                    cantidad=int(cantidad) if tipo in ('entrada',) else -int(cantidad),
                    stock_anterior=cantidad_anterior, stock_nuevo=med.stock,
                    motivo=request.form.get('motivo', ''), referencia=numero,
                    usuario_id=current_user.id)
                db.session.add(mov)
        if ins_id:
            ins = Insumo.query.get(int(ins_id))
            if ins:
                cantidad_anterior = ins.stock
                if tipo in ('entrada', 'ajuste_positivo', 'devolucion'):
                    ins.stock += int(cantidad)
                else:
                    ins.stock = max(0, ins.stock - int(cantidad))
        ajuste = AjusteInventario(
            numero=numero, tipo=tipo,
            medicamento_id=int(med_id) if med_id else None,
            insumo_id=int(ins_id) if ins_id else None,
            almacen_id=request.form.get('almacen_id') or None,
            cantidad=cantidad, cantidad_anterior=cantidad_anterior,
            cantidad_nueva=cantidad_anterior + cantidad if tipo in ('entrada','ajuste_positivo','devolucion') else max(0, cantidad_anterior - cantidad),
            costo_unitario=costo,
            motivo=request.form.get('motivo', ''),
            referencia=request.form.get('referencia', ''),
            observaciones=request.form.get('observaciones', ''),
            registrado_por_id=current_user.id
        )
        db.session.add(ajuste)
        db.session.commit()
        flash(f'Ajuste {numero} registrado. Stock actualizado.', 'success')
        return redirect(url_for('ajustes_inventario'))
    ajustes = AjusteInventario.query.order_by(AjusteInventario.fecha_ajuste.desc()).all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    insumos = Insumo.query.all()
    almacenes = Almacen.query.filter_by(activo=True).all()
    return render_template('compras/ajustes.html', ajustes=ajustes,
        medicamentos=medicamentos, insumos=insumos, almacenes=almacenes)

@app.route('/compras/kardex')
@login_required
def kardex_inventario():
    med_id = request.args.get('medicamento_id')
    ins_id = request.args.get('insumo_id')
    fecha_desde = request.args.get('fecha_desde')
    fecha_hasta = request.args.get('fecha_hasta')
    movimientos = []
    ajustes = []
    producto = None
    if med_id:
        producto = Medicamento.query.get(med_id)
        q_mov = MovimientoInventario.query.filter_by(medicamento_id=med_id)
        q_aj = AjusteInventario.query.filter_by(medicamento_id=med_id)
        if fecha_desde:
            q_mov = q_mov.filter(MovimientoInventario.fecha >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
            q_aj = q_aj.filter(AjusteInventario.fecha_ajuste >= datetime.strptime(fecha_desde, '%Y-%m-%d'))
        if fecha_hasta:
            q_mov = q_mov.filter(MovimientoInventario.fecha <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
            q_aj = q_aj.filter(AjusteInventario.fecha_ajuste <= datetime.strptime(fecha_hasta, '%Y-%m-%d'))
        movimientos = q_mov.order_by(MovimientoInventario.fecha.desc()).all()
        ajustes = q_aj.order_by(AjusteInventario.fecha_ajuste.desc()).all()
    elif ins_id:
        producto = Insumo.query.get(ins_id)
        ajustes = AjusteInventario.query.filter_by(insumo_id=ins_id).order_by(AjusteInventario.fecha_ajuste.desc()).all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    insumos = Insumo.query.all()
    return render_template('compras/kardex.html', movimientos=movimientos, ajustes=ajustes,
        producto=producto, medicamentos=medicamentos, insumos=insumos,
        med_id=med_id, ins_id=ins_id, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta)

@app.route('/compras/almacenes', methods=['GET', 'POST'])
@login_required
def almacenes():
    if request.method == 'POST':
        almacen = Almacen(
            nombre=request.form.get('nombre'),
            descripcion=request.form.get('descripcion', ''),
            ubicacion=request.form.get('ubicacion', ''),
            responsable=request.form.get('responsable', ''),
            activo=True
        )
        db.session.add(almacen)
        db.session.commit()
        flash('Almacén creado correctamente.', 'success')
        return redirect(url_for('almacenes'))
    lista = Almacen.query.order_by(Almacen.nombre).all()
    return render_template('compras/almacenes.html', almacenes=lista)

@app.route('/compras/almacenes/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_almacen(id):
    almacen = Almacen.query.get_or_404(id)
    if request.method == 'POST':
        almacen.nombre = request.form.get('nombre')
        almacen.descripcion = request.form.get('descripcion', '')
        almacen.ubicacion = request.form.get('ubicacion', '')
        almacen.responsable = request.form.get('responsable', '')
        almacen.activo = 'activo' in request.form
        db.session.commit()
        flash('Almacén actualizado.', 'success')
        return redirect(url_for('almacenes'))
    return render_template('compras/almacenes.html', almacen_editar=almacen, almacenes=Almacen.query.all())

@app.route('/compras/traslados', methods=['GET', 'POST'])
@login_required
def traslados_almacen():
    if request.method == 'POST':
        year = datetime.utcnow().year
        count = TrasladoAlmacen.query.filter(TrasladoAlmacen.numero.like(f'TR-{year}-%')).count() + 1
        numero = f'TR-{year}-{count:04d}'
        traslado = TrasladoAlmacen(
            numero=numero,
            almacen_origen_id=request.form.get('almacen_origen_id'),
            almacen_destino_id=request.form.get('almacen_destino_id'),
            observaciones=request.form.get('observaciones', ''),
            solicitado_por_id=current_user.id
        )
        db.session.add(traslado)
        db.session.flush()
        descripciones = request.form.getlist('descripcion[]')
        cantidades = request.form.getlist('cantidad[]')
        meds = request.form.getlist('medicamento_id[]')
        ins = request.form.getlist('insumo_id[]')
        for i in range(len(descripciones)):
            if not descripciones[i]:
                continue
            item = TrasladoAlmacenItem(
                traslado_id=traslado.id, descripcion=descripciones[i],
                cantidad=float(cantidades[i] or 1),
                medicamento_id=int(meds[i]) if meds[i] else None,
                insumo_id=int(ins[i]) if ins[i] else None
            )
            db.session.add(item)
        db.session.commit()
        flash(f'Traslado {numero} creado.', 'success')
        return redirect(url_for('traslados_almacen'))
    traslados = TrasladoAlmacen.query.order_by(TrasladoAlmacen.fecha_traslado.desc()).all()
    almacenes_lista = Almacen.query.filter_by(activo=True).all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    insumos = Insumo.query.all()
    return render_template('compras/traslados.html', traslados=traslados,
        almacenes=almacenes_lista, medicamentos=medicamentos, insumos=insumos)

@app.route('/compras/traslados/<int:id>')
@login_required
def detalle_traslado(id):
    traslado = TrasladoAlmacen.query.get_or_404(id)
    return render_template('compras/detalle_traslado.html', traslado=traslado)

@app.route('/compras/traslados/<int:id>/recibir', methods=['POST'])
@login_required
def recibir_traslado(id):
    traslado = TrasladoAlmacen.query.get_or_404(id)
    for item in traslado.items:
        cant = float(request.form.get(f'recibido_{item.id}', item.cantidad))
        item.cantidad_recibida = cant
    traslado.estado = 'recibido'
    traslado.fecha_recepcion = datetime.utcnow()
    traslado.recibido_por_id = current_user.id
    db.session.commit()
    flash('Traslado recibido correctamente.', 'success')
    return redirect(url_for('detalle_traslado', id=id))

@app.route('/compras/solicitudes', methods=['GET', 'POST'])
@login_required
def solicitudes_internas():
    if request.method == 'POST':
        year = datetime.utcnow().year
        count = SolicitudInterna.query.filter(SolicitudInterna.numero.like(f'SI-{year}-%')).count() + 1
        numero = f'SI-{year}-{count:04d}'
        fecha_req = request.form.get('fecha_requerida')
        solicitud = SolicitudInterna(
            numero=numero,
            tipo=request.form.get('tipo'),
            solicitante_id=current_user.id,
            departamento=request.form.get('departamento', ''),
            almacen_id=request.form.get('almacen_id') or None,
            fecha_requerida=datetime.strptime(fecha_req, '%Y-%m-%d').date() if fecha_req else None,
            observaciones=request.form.get('observaciones', ''),
            estado='pendiente'
        )
        db.session.add(solicitud)
        db.session.flush()
        descripciones = request.form.getlist('descripcion[]')
        cantidades = request.form.getlist('cantidad_solicitada[]')
        meds = request.form.getlist('medicamento_id[]')
        ins = request.form.getlist('insumo_id[]')
        for i in range(len(descripciones)):
            if not descripciones[i]:
                continue
            item = SolicitudInternaItem(
                solicitud_id=solicitud.id, descripcion=descripciones[i],
                cantidad_solicitada=float(cantidades[i] or 1),
                medicamento_id=int(meds[i]) if meds[i] else None,
                insumo_id=int(ins[i]) if ins[i] else None
            )
            db.session.add(item)
        db.session.commit()
        flash(f'Solicitud {numero} registrada.', 'success')
        return redirect(url_for('solicitudes_internas'))
    solicitudes = SolicitudInterna.query.order_by(SolicitudInterna.fecha_solicitud.desc()).all()
    almacenes_lista = Almacen.query.filter_by(activo=True).all()
    medicamentos = Medicamento.query.filter_by(activo=True).all()
    insumos = Insumo.query.all()
    return render_template('compras/solicitudes.html', solicitudes=solicitudes,
        almacenes=almacenes_lista, medicamentos=medicamentos, insumos=insumos)

@app.route('/compras/solicitudes/<int:id>')
@login_required
def detalle_solicitud(id):
    solicitud = SolicitudInterna.query.get_or_404(id)
    return render_template('compras/detalle_solicitud.html', solicitud=solicitud)

@app.route('/compras/solicitudes/<int:id>/aprobar', methods=['POST'])
@login_required
def aprobar_solicitud(id):
    solicitud = SolicitudInterna.query.get_or_404(id)
    accion = request.form.get('accion', 'aprobar')
    if accion == 'aprobar':
        solicitud.estado = 'aprobada'
        solicitud.aprobado_por_id = current_user.id
        for item in solicitud.items:
            cant_aprobada = float(request.form.get(f'aprobado_{item.id}', item.cantidad_solicitada))
            item.cantidad_aprobada = cant_aprobada
        flash('Solicitud aprobada.', 'success')
    else:
        solicitud.estado = 'rechazada'
        solicitud.aprobado_por_id = current_user.id
        flash('Solicitud rechazada.', 'warning')
    db.session.commit()
    return redirect(url_for('detalle_solicitud', id=id))

@app.route('/compras/solicitudes/<int:id>/despachar', methods=['POST'])
@login_required
def despachar_solicitud(id):
    solicitud = SolicitudInterna.query.get_or_404(id)
    for item in solicitud.items:
        cant = float(request.form.get(f'despachado_{item.id}', item.cantidad_aprobada))
        item.cantidad_despachada = cant
        if item.medicamento_id:
            med = Medicamento.query.get(item.medicamento_id)
            if med:
                old = med.stock
                med.stock = max(0, med.stock - int(cant))
                mov = MovimientoInventario(medicamento_id=med.id, tipo='salida',
                    cantidad=-int(cant), stock_anterior=old, stock_nuevo=med.stock,
                    motivo=f'Despacho SI {solicitud.numero}', referencia=solicitud.numero,
                    usuario_id=current_user.id)
                db.session.add(mov)
        if item.insumo_id:
            ins = Insumo.query.get(item.insumo_id)
            if ins:
                ins.stock = max(0, ins.stock - int(cant))
    solicitud.estado = 'despachada'
    db.session.commit()
    flash('Despacho realizado. Inventario actualizado.', 'success')
    return redirect(url_for('detalle_solicitud', id=id))

# ==================== MÓDULO CONTABILIDAD Y FINANZAS ====================

@app.route('/contabilidad')
@login_required
def contabilidad_dashboard():
    from datetime import date
    inicio_mes = date.today().replace(day=1)
    asientos_mes = AsientoContable.query.filter(AsientoContable.fecha >= inicio_mes).all()
    total_debe = sum(a.total_debe for a in asientos_mes if a.estado == 'registrado')
    total_haber = sum(a.total_haber for a in asientos_mes if a.estado == 'registrado')
    asientos_pendientes = AsientoContable.query.filter_by(estado='borrador').count()
    total_cuentas = CuentaContable.query.filter_by(activa=True).count()
    ultimos_asientos = AsientoContable.query.order_by(AsientoContable.fecha.desc()).limit(10).all()
    return render_template('contabilidad/index.html',
        total_debe=total_debe, total_haber=total_haber,
        asientos_pendientes=asientos_pendientes, total_cuentas=total_cuentas,
        ultimos_asientos=ultimos_asientos)

@app.route('/contabilidad/plan-cuentas', methods=['GET', 'POST'])
@login_required
def plan_cuentas():
    if request.method == 'POST':
        cuenta = CuentaContable(
            codigo=request.form.get('codigo'),
            nombre=request.form.get('nombre'),
            tipo=request.form.get('tipo'),
            categoria=request.form.get('categoria', ''),
            nivel=int(request.form.get('nivel', 1)),
            cuenta_padre_id=request.form.get('cuenta_padre_id') or None,
            descripcion=request.form.get('descripcion', '')
        )
        db.session.add(cuenta)
        db.session.commit()
        flash('Cuenta contable creada.', 'success')
        return redirect(url_for('plan_cuentas'))
    cuentas = CuentaContable.query.order_by(CuentaContable.codigo).all()
    return render_template('contabilidad/plan_cuentas.html', cuentas=cuentas)

@app.route('/contabilidad/plan-cuentas/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_cuenta_contable(id):
    cuenta = CuentaContable.query.get_or_404(id)
    if request.method == 'POST':
        cuenta.codigo = request.form.get('codigo')
        cuenta.nombre = request.form.get('nombre')
        cuenta.tipo = request.form.get('tipo')
        cuenta.categoria = request.form.get('categoria', '')
        cuenta.descripcion = request.form.get('descripcion', '')
        cuenta.activa = 'activa' in request.form
        db.session.commit()
        flash('Cuenta actualizada.', 'success')
        return redirect(url_for('plan_cuentas'))
    cuentas = CuentaContable.query.order_by(CuentaContable.codigo).all()
    return render_template('contabilidad/plan_cuentas.html', cuentas=cuentas, cuenta_editar=cuenta)

@app.route('/contabilidad/asientos', methods=['GET', 'POST'])
@login_required
def asientos_contables():
    if request.method == 'POST':
        year = datetime.utcnow().year
        count = AsientoContable.query.filter(AsientoContable.numero.like(f'AST-{year}-%')).count() + 1
        numero = f'AST-{year}-{count:04d}'
        fecha_str = request.form.get('fecha')
        asiento = AsientoContable(
            numero=numero,
            fecha=datetime.strptime(fecha_str, '%Y-%m-%d') if fecha_str else datetime.utcnow(),
            descripcion=request.form.get('descripcion'),
            tipo=request.form.get('tipo', 'ingreso'),
            referencia=request.form.get('referencia', ''),
            creado_por_id=current_user.id
        )
        db.session.add(asiento)
        db.session.flush()
        cuentas_codigo = request.form.getlist('cuenta_codigo[]')
        cuentas_nombre = request.form.getlist('cuenta_nombre[]')
        tipos_linea = request.form.getlist('tipo_linea[]')
        montos = request.form.getlist('monto[]')
        descs = request.form.getlist('desc_linea[]')
        total_debe = 0.0
        total_haber = 0.0
        for i in range(len(cuentas_codigo)):
            if not cuentas_codigo[i]:
                continue
            monto = float(montos[i] or 0)
            linea = LineaContable(
                asiento_id=asiento.id,
                cuenta_codigo=cuentas_codigo[i],
                cuenta_nombre=cuentas_nombre[i] if i < len(cuentas_nombre) else '',
                tipo=tipos_linea[i],
                monto=monto,
                descripcion=descs[i] if i < len(descs) else ''
            )
            db.session.add(linea)
            if tipos_linea[i] == 'debe':
                total_debe += monto
            else:
                total_haber += monto
        asiento.total_debe = total_debe
        asiento.total_haber = total_haber
        db.session.commit()
        flash(f'Asiento {numero} creado.', 'success')
        return redirect(url_for('asientos_contables'))
    tipo_f = request.args.get('tipo', '')
    estado_f = request.args.get('estado', '')
    q = AsientoContable.query
    if tipo_f:
        q = q.filter_by(tipo=tipo_f)
    if estado_f:
        q = q.filter_by(estado=estado_f)
    asientos = q.order_by(AsientoContable.fecha.desc()).all()
    cuentas = CuentaContable.query.filter_by(activa=True).order_by(CuentaContable.codigo).all()
    return render_template('contabilidad/asientos.html', asientos=asientos, cuentas=cuentas)

@app.route('/contabilidad/asientos/<int:id>')
@login_required
def detalle_asiento(id):
    asiento = AsientoContable.query.get_or_404(id)
    return render_template('contabilidad/detalle_asiento.html', asiento=asiento)

@app.route('/contabilidad/asientos/<int:id>/registrar', methods=['POST'])
@login_required
def registrar_asiento(id):
    asiento = AsientoContable.query.get_or_404(id)
    asiento.estado = 'registrado'
    db.session.commit()
    flash('Asiento registrado oficialmente.', 'success')
    return redirect(url_for('detalle_asiento', id=id))

@app.route('/contabilidad/asientos/<int:id>/anular', methods=['POST'])
@login_required
def anular_asiento(id):
    asiento = AsientoContable.query.get_or_404(id)
    asiento.estado = 'anulado'
    db.session.commit()
    flash('Asiento anulado.', 'warning')
    return redirect(url_for('asientos_contables'))

@app.route('/contabilidad/tarifas', methods=['GET', 'POST'])
@login_required
def tarifas_servicios():
    if request.method == 'POST':
        tarifa = TarifaServicio(
            categoria=request.form.get('categoria'),
            nombre=request.form.get('nombre'),
            descripcion=request.form.get('descripcion', ''),
            precio_base=float(request.form.get('precio_base', 0)),
            precio_seguro=float(request.form.get('precio_seguro')) if request.form.get('precio_seguro') else None,
            precio_empresa=float(request.form.get('precio_empresa')) if request.form.get('precio_empresa') else None,
            precio_base_bs=float(request.form.get('precio_base_bs')) if request.form.get('precio_base_bs') else None,
            precio_seguro_bs=float(request.form.get('precio_seguro_bs')) if request.form.get('precio_seguro_bs') else None,
            precio_empresa_bs=float(request.form.get('precio_empresa_bs')) if request.form.get('precio_empresa_bs') else None,
            unidad=request.form.get('unidad', 'procedimiento'),
            creado_por_id=current_user.id
        )
        db.session.add(tarifa)
        db.session.commit()
        flash('Tarifa creada.', 'success')
        return redirect(url_for('tarifas_servicios'))
    tarifas = TarifaServicio.query.filter_by(activo=True).order_by(TarifaServicio.categoria, TarifaServicio.nombre).all()
    categorias = ['hospitalizacion', 'cirugia', 'laboratorio', 'radiologia', 'emergencia', 'consulta_general', 'consulta_especializada']
    tarifas_por_cat = {cat: [t for t in tarifas if t.categoria == cat] for cat in categorias}
    return render_template('contabilidad/tarifas.html', tarifas_por_cat=tarifas_por_cat, categorias=categorias)

@app.route('/contabilidad/tarifas/<int:id>/editar', methods=['GET', 'POST'])
@login_required
def editar_tarifa(id):
    tarifa = TarifaServicio.query.get_or_404(id)
    if request.method == 'POST':
        tarifa.nombre = request.form.get('nombre')
        tarifa.descripcion = request.form.get('descripcion', '')
        tarifa.precio_base = float(request.form.get('precio_base', 0))
        tarifa.precio_seguro = float(request.form.get('precio_seguro')) if request.form.get('precio_seguro') else None
        tarifa.precio_empresa = float(request.form.get('precio_empresa')) if request.form.get('precio_empresa') else None
        tarifa.precio_base_bs = float(request.form.get('precio_base_bs')) if request.form.get('precio_base_bs') else None
        tarifa.precio_seguro_bs = float(request.form.get('precio_seguro_bs')) if request.form.get('precio_seguro_bs') else None
        tarifa.precio_empresa_bs = float(request.form.get('precio_empresa_bs')) if request.form.get('precio_empresa_bs') else None
        tarifa.unidad = request.form.get('unidad', 'procedimiento')
        db.session.commit()
        flash('Tarifa actualizada.', 'success')
        return redirect(url_for('tarifas_servicios'))
    return render_template('contabilidad/editar_tarifa.html', tarifa=tarifa)

@app.route('/contabilidad/tarifas/<int:id>/eliminar', methods=['POST'])
@login_required
def eliminar_tarifa(id):
    tarifa = TarifaServicio.query.get_or_404(id)
    tarifa.activo = False
    db.session.commit()
    flash('Tarifa desactivada.', 'warning')
    return redirect(url_for('tarifas_servicios'))

@app.route('/contabilidad/tarifas/api/lista')
@login_required
def api_tarifas():
    categoria = request.args.get('categoria', '')
    q = TarifaServicio.query.filter_by(activo=True)
    if categoria:
        q = q.filter_by(categoria=categoria)
    tarifas = q.order_by(TarifaServicio.nombre).all()
    return jsonify([{
        'id': t.id, 'nombre': t.nombre, 'unidad': t.unidad,
        'precio_base': t.precio_base, 'precio_seguro': t.precio_seguro,
        'precio_empresa': t.precio_empresa,
        'precio_base_bs': t.precio_base_bs,
        'precio_seguro_bs': t.precio_seguro_bs,
        'precio_empresa_bs': t.precio_empresa_bs,
    } for t in tarifas])

# ==================== MÓDULO PRESUPUESTOS ====================

@app.route('/presupuestos')
@login_required
def presupuestos():
    estado_f = request.args.get('estado', '')
    paciente_q = request.args.get('paciente', '')
    q = Presupuesto.query
    if estado_f:
        q = q.filter_by(estado=estado_f)
    if paciente_q:
        q = q.join(Paciente).filter(
            (Paciente.nombre.ilike(f'%{paciente_q}%')) |
            (Paciente.apellido.ilike(f'%{paciente_q}%')) |
            (Paciente.dni.ilike(f'%{paciente_q}%'))
        )
    lista = q.order_by(Presupuesto.fecha_emision.desc()).all()
    return render_template('presupuestos/index.html', presupuestos=lista, estado_f=estado_f)

@app.route('/presupuestos/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo_presupuesto():
    if request.method == 'POST':
        year = datetime.utcnow().year
        count = Presupuesto.query.filter(Presupuesto.numero.like(f'PRE-{year}-%')).count() + 1
        numero = f'PRE-{year}-{count:04d}'
        fecha_venc = request.form.get('fecha_vencimiento')
        presupuesto = Presupuesto(
            numero=numero,
            paciente_id=request.form.get('paciente_id'),
            medico_id=request.form.get('medico_id') or None,
            titulo=request.form.get('titulo'),
            descripcion=request.form.get('descripcion', ''),
            tipo_financiamiento=request.form.get('tipo_financiamiento', 'particular'),
            seguro_id=request.form.get('seguro_id') or None,
            empresa_afiliadora_id=request.form.get('empresa_afiliadora_id') or None,
            fecha_vencimiento=datetime.strptime(fecha_venc, '%Y-%m-%d').date() if fecha_venc else None,
            observaciones=request.form.get('observaciones', ''),
            condiciones=request.form.get('condiciones', ''),
            creado_por_id=current_user.id
        )
        db.session.add(presupuesto)
        db.session.flush()
        descripciones = request.form.getlist('descripcion[]')
        cantidades = request.form.getlist('cantidad[]')
        precios = request.form.getlist('precio_unitario[]')
        tarifas = request.form.getlist('tarifa_id[]')
        subtotal = 0.0
        for i in range(len(descripciones)):
            if not descripciones[i]:
                continue
            cant = float(cantidades[i] or 1)
            precio = float(precios[i] or 0)
            sub = cant * precio
            subtotal += sub
            item = PresupuestoItem(
                presupuesto_id=presupuesto.id,
                descripcion=descripciones[i],
                cantidad=cant, precio_unitario=precio, subtotal=sub,
                tarifa_id=int(tarifas[i]) if tarifas[i] else None
            )
            db.session.add(item)
        descuento = float(request.form.get('descuento', 0))
        iva_pct = float(request.form.get('impuesto', 16))
        base = subtotal - descuento
        iva = base * (iva_pct / 100)
        presupuesto.subtotal = subtotal
        presupuesto.descuento = descuento
        presupuesto.impuesto = iva_pct
        presupuesto.total = base + iva
        db.session.commit()
        flash(f'Presupuesto {numero} creado.', 'success')
        return redirect(url_for('detalle_presupuesto', id=presupuesto.id))
    pacientes = Paciente.query.order_by(Paciente.apellido).all()
    medicos = Medico.query.all()
    seguros = Seguro.query.all()
    empresas = EmpresaAfiliadora.query.all()
    tarifas_lista = TarifaServicio.query.filter_by(activo=True).order_by(TarifaServicio.nombre).all()
    return render_template('presupuestos/nuevo.html', pacientes=pacientes,
        medicos=medicos, seguros=seguros, empresas=empresas, tarifas=tarifas_lista)

@app.route('/presupuestos/<int:id>')
@login_required
def detalle_presupuesto(id):
    presupuesto = Presupuesto.query.get_or_404(id)
    return render_template('presupuestos/detalle.html', presupuesto=presupuesto)

@app.route('/presupuestos/<int:id>/cambiar-estado', methods=['POST'])
@login_required
def cambiar_estado_presupuesto(id):
    presupuesto = Presupuesto.query.get_or_404(id)
    nuevo_estado = request.form.get('estado')
    presupuesto.estado = nuevo_estado
    db.session.commit()
    flash(f'Estado del presupuesto cambiado a {nuevo_estado}.', 'success')
    return redirect(url_for('detalle_presupuesto', id=id))

@app.route('/presupuestos/<int:id>/imprimir')
@login_required
def imprimir_presupuesto(id):
    presupuesto = Presupuesto.query.get_or_404(id)
    empresa = Empresa.query.first()
    return render_template('presupuestos/imprimir.html', presupuesto=presupuesto, empresa=empresa)

@app.route('/presupuestos/<int:id>/convertir-factura', methods=['POST'])
@login_required
def convertir_presupuesto_factura(id):
    presupuesto = Presupuesto.query.get_or_404(id)
    year = datetime.utcnow().year
    count = Factura.query.filter(Factura.numero_factura.like(f'FAC-{year}-%')).count() + 1
    numero = f'FAC-{year}-{count:04d}'
    factura = Factura(
        numero_factura=numero,
        paciente_id=presupuesto.paciente_id,
        medico_id=presupuesto.medico_id,
        subtotal=presupuesto.subtotal,
        descuento=presupuesto.descuento,
        impuesto=presupuesto.impuesto,
        total=presupuesto.total,
        estado='emitida',
        observaciones=f'Generada desde presupuesto {presupuesto.numero}',
        creado_por_id=current_user.id
    )
    db.session.add(factura)
    db.session.flush()
    for item in presupuesto.items:
        fi = FacturaItem(
            factura_id=factura.id,
            descripcion=item.descripcion,
            cantidad=item.cantidad,
            precio_unitario=item.precio_unitario,
            subtotal=item.subtotal
        )
        db.session.add(fi)
    presupuesto.estado = 'aceptado'
    db.session.commit()
    # ---- Motor contable automático (factura emitida desde presupuesto) ----
    try:
        from routes.financiero import financiar_factura_emitida
        financiar_factura_emitida(factura)
    except Exception as _fe:
        app.logger.error(f"Asiento automático de factura {factura.numero_factura}: {_fe}")
    flash(f'Factura {numero} creada desde presupuesto.', 'success')
    return redirect(url_for('facturacion'))

# ==================== FIN MÓDULOS COMPRAS/CONTABILIDAD/PRESUPUESTOS ====================

# Crear/actualizar las tablas de la base de datos al iniciar (idempotente)
with app.app_context():
    try:
        db.create_all()
        # Columna nueva en tabla existente (create_all no altera tablas)
        from sqlalchemy import text as _sql_text
        _es_sqlite = db.engine.dialect.name == 'sqlite'

        def _columnas(tabla):
            with db.engine.connect() as c:
                if _es_sqlite:
                    return {r[1] for r in c.execute(
                        _sql_text(f'PRAGMA table_info({tabla})'))}
                return {r[0] for r in c.execute(_sql_text(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = :t"),
                    {'t': tabla})}

        _cols_cache = {}
        def _tiene_columna(tabla, columna):
            if tabla not in _cols_cache:
                try:
                    _cols_cache[tabla] = _columnas(tabla)
                except Exception:
                    _cols_cache[tabla] = set()
            return columna in _cols_cache[tabla]

        def _add_columna(tabla, columna, ddl):
            """Agrega columna si no existe. ddl = 'TYPE ...' (sin nombre)."""
            if _tiene_columna(tabla, columna):
                return
            if _es_sqlite:
                sql = f'ALTER TABLE {tabla} ADD COLUMN {columna} {ddl}'
            else:
                sql = f'ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS {columna} {ddl}'
            with db.engine.connect() as _c:
                _c.execute(_sql_text(sql))
                _c.commit()

        with db.engine.connect() as _conn:
            _add_columna('factura_item', 'es_honorario', 'BOOLEAN DEFAULT FALSE')
            # Tarifas: referencia en bolívares (los precios base ahora son USD)
            _add_columna('tarifa_servicio', 'precio_base_bs', 'DOUBLE PRECISION')
            _add_columna('tarifa_servicio', 'precio_seguro_bs', 'DOUBLE PRECISION')
            _add_columna('tarifa_servicio', 'precio_empresa_bs', 'DOUBLE PRECISION')
            # Consulta: tipo de consulta, tarifa aplicada y precio congelado (USD)
            _add_columna('consulta', 'tipo_consulta', 'VARCHAR(30)')
            _add_columna('consulta', 'tarifa_id', 'INTEGER')
            _add_columna('consulta', 'precio_consulta', 'DOUBLE PRECISION')
            _add_columna('consulta', 'evaluacion_medica', 'TEXT')
            # Médico: tarifa de consulta asignada por administración
            _add_columna('medico', 'tarifa_consulta_id', 'INTEGER')
            # Usuario: vínculo con ficha de médico (rol 'medico')
            _add_columna('usuario', 'medico_id', 'INTEGER')
            # Usuario: vínculo con ficha de enfermera (rol 'enfermera')
            _add_columna('usuario', 'enfermera_id', 'INTEGER')
            # Ítem de factura: profesional que recibe el honorario
            _add_columna('factura_item', 'honorario_tipo', 'VARCHAR(10)')
            _add_columna('factura_item', 'honorario_profesional_id', 'INTEGER')
            # Honorario asignado: soporta médico o enfermera
            _add_columna('honorario_asignado', 'profesional_tipo', "VARCHAR(10) DEFAULT 'medico'")
            _add_columna('honorario_asignado', 'enfermera_id', 'INTEGER')
            _add_columna('pago_honorario', 'enfermera_id', 'INTEGER')
            # Paciente: antecedentes médicos y alertas críticas (registro inicial)
            _add_columna('paciente', 'alergias_ninguna', 'BOOLEAN DEFAULT FALSE')
            _add_columna('paciente', 'antecedentes_medicos', 'TEXT')
            _add_columna('paciente', 'alertas_medicas', 'TEXT')
            # Paquetes de servicios
            _add_columna('paquete_servicio', 'precio', 'DOUBLE PRECISION DEFAULT 0')
            # Citas: lista de espera
            _add_columna('cita', 'en_espera', 'BOOLEAN DEFAULT FALSE')
            # Recepción: destino de derivación del paciente
            _add_columna('recepcion_paciente', 'destino', 'VARCHAR(30)')
            _add_columna('recepcion_paciente', 'destino_id', 'INTEGER')
            _add_columna('emergencia', 'datos_adicionales', 'TEXT')
            _add_columna('prescripcion', 'tratamiento_id', 'INTEGER')
            # Cirugía: bitácora del procedimiento y datos del cierre quirúrgico
            _add_columna('cirugia', 'bitacora', 'TEXT')
            _add_columna('cirugia', 'cierre_json', 'TEXT')
            _add_columna('cirugia', 'estado', 'VARCHAR(20)')
            _add_columna('cirugia', 'wizard_json', 'TEXT')
            _add_columna('cirugia', 'equipo_json', 'TEXT')
            _add_columna('cirugia', 'incidencias', 'TEXT')
            # CxC: el cargo puede ser honorario de un profesional (médico/enfermera)
            _add_columna('cuenta_por_cobrar', 'honorario_tipo', 'VARCHAR(10)')
            _add_columna('cuenta_por_cobrar', 'honorario_profesional_id', 'INTEGER')
            if not _es_sqlite:
                # SQLite no permite ALTER COLUMN; en bases nuevas la columna ya nace nullable
                _conn.execute(_sql_text(
                    "ALTER TABLE honorario_asignado ALTER COLUMN medico_id DROP NOT NULL"))
                _conn.execute(_sql_text(
                    "ALTER TABLE pago_honorario ALTER COLUMN medico_id DROP NOT NULL"))
            _conn.commit()
    except Exception as _e:
        print(f"Advertencia al crear/verificar tablas: {_e}")

# ==================== MÓDULOS CLÍNICOS (Blueprint routes/clinico.py) ====================
# Módulo 1: Triaje y Admisión | Módulo 2: Carnetización y QR | Módulo 3: Pizarra Digital
from routes.clinico import clinico_bp, asegurar_esquema_modulos
app.register_blueprint(clinico_bp)
with app.app_context():
    try:
        asegurar_esquema_modulos()
    except Exception as _e:
        print(f"Advertencia al preparar el esquema de módulos clínicos: {_e}")

# ==================== MÓDULO FINANCIERO (routes/financiero.py) ====================
# Motor de asientos automáticos + Bancos y Caja (Venezuela) + Cuentas por Pagar
from routes.financiero import (financiero_bp, asegurar_esquema_financiero,
                               Banco, CuentaBancaria, Caja as CajaFinanciera,
                               MovimientoBancario, MovimientoCaja, ArqueoCaja,
                               CuentaPorPagar)
app.register_blueprint(financiero_bp)
with app.app_context():
    try:
        asegurar_esquema_financiero()
    except Exception as _e:
        print(f"Advertencia al preparar el esquema financiero: {_e}")

# ==================== MÓDULO HABITACIONES Y CAMAS (routes/habitaciones.py) ====================
from routes.habitaciones import habitaciones_bp, asegurar_esquema_habitaciones
app.register_blueprint(habitaciones_bp)
with app.app_context():
    try:
        db.create_all()  # crea la tabla 'habitaciones' antes del backfill de camas
        asegurar_esquema_habitaciones()
    except Exception as _e:
        print(f"Advertencia al preparar el esquema de habitaciones: {_e}")

# ==================== MÓDULO FISCAL (routes/fiscal.py) ====================
# Tasa de cambio BCV · Multipago + IGTF · Series de facturación · Fiscal electrónica
from routes.fiscal import (fiscal_bp, asegurar_esquema_fiscal,
                           TasaCambio, FacturaPago, SerieFacturacion,
                           ConfiguracionFiscal, METODOS_PAGO, tasa_vigente,
                           convertir_a_usd, siguiente_numeracion)
app.register_blueprint(fiscal_bp)
with app.app_context():
    try:
        asegurar_esquema_fiscal()
    except Exception as _e:
        print(f"Advertencia al preparar el esquema fiscal: {_e}")

# ==================== LICENCIAMIENTO DEL SISTEMA ====================
#
# Licencias offline firmadas con HMAC (ver licencia_core.py y vendor_tool.py).
# El secreto de firma vive en la tabla `licencia_config` (fila id=1) y es
# gestionado por la herramienta del vendor al conectarse a esta BD.
# Prioridad del secreto: env LICENSE_SECRET > licencia_config.secret > SECRET_KEY.

import secrets as _secrets
from licencia_core import (generar_clave as _core_generar_clave,
                           parsear_clave as _core_parsear_clave,
                           machine_fingerprint as _core_machine_fingerprint)

_LICENSE_SECRET_CACHE = None


def _license_secret():
    global _LICENSE_SECRET_CACHE
    env_secret = os.environ.get('LICENSE_SECRET')
    if env_secret:
        return env_secret
    if _LICENSE_SECRET_CACHE is None:
        try:
            from sqlalchemy import text as _sql_text
            row = db.session.execute(
                _sql_text('SELECT secret FROM licencia_config WHERE id = 1')
            ).fetchone()
            _LICENSE_SECRET_CACHE = row[0] if row else None
        except Exception:
            _LICENSE_SECRET_CACHE = None
    return _LICENSE_SECRET_CACHE or app.config.get('SECRET_KEY') or 'dimaclinic'


def _machine_fingerprint():
    return _core_machine_fingerprint()


def generar_clave_licencia(cliente, plan='estandar', fecha_emision=None,
                           fecha_vencimiento=None, machine=None, notas=''):
    """Genera una clave de licencia firmada (uso del vendor / generar_licencia.py)."""
    return _core_generar_clave(
        cliente=cliente, plan=plan, fecha_emision=fecha_emision,
        fecha_vencimiento=fecha_vencimiento, machine=machine,
        secret=_license_secret())


def _parsear_clave(clave):
    return _core_parsear_clave(clave, _license_secret())


def _licencia_actual():
    return LicenciaSistema.query.order_by(LicenciaSistema.id.desc()).first()


def _asegurar_licencia_trial():
    """Si no hay ninguna licencia registrada, crea el período de prueba de 15 días.
    También garantiza el secreto de firma en licencia_config (fila id=1)."""
    global _LICENSE_SECRET_CACHE
    with app.app_context():
        # Secreto de firma: si no existe, se genera uno aleatorio único por instalación
        if LicenciaConfig.query.filter_by(id=1).first() is None:
            db.session.add(LicenciaConfig(id=1, secret=_secrets.token_hex(32)))
            db.session.commit()
            _LICENSE_SECRET_CACHE = None
        if LicenciaSistema.query.first() is None:
            hoy = date.today()
            db.session.add(LicenciaSistema(
                clave='TRIAL-AUTOGENERADA',
                cliente='PERIODO DE PRUEBA',
                plan='trial',
                fecha_emision=hoy,
                fecha_vencimiento=hoy + timedelta(days=15),
                machine_hash=_machine_fingerprint(),
                estado='trial',
                notas='Licencia de prueba automática (15 días)'))
            db.session.commit()


def _estado_licencia():
    """Devuelve dict con el estado efectivo de la licencia."""
    lic = _licencia_actual()
    hoy = date.today()
    if lic is None:
        return {'valida': False, 'estado': 'sin_licencia', 'licencia': None,
                'dias_restantes': 0, 'mensaje': 'No hay licencia registrada.'}
    # Verificar máquina vinculada
    if lic.machine_hash and lic.machine_hash != _machine_fingerprint():
        return {'valida': False, 'estado': 'otra_maquina', 'licencia': lic,
                'dias_restantes': 0,
                'mensaje': 'Esta licencia está vinculada a otro equipo.'}
    if lic.estado == 'suspendida':
        return {'valida': False, 'estado': 'suspendida', 'licencia': lic,
                'dias_restantes': 0, 'mensaje': 'La licencia fue suspendida.'}
    if lic.fecha_vencimiento and lic.fecha_vencimiento < hoy:
        if lic.estado != 'vencida':
            lic.estado = 'vencida'
            db.session.commit()
        return {'valida': False, 'estado': 'vencida', 'licencia': lic,
                'dias_restantes': 0,
                'mensaje': f'La licencia venció el {lic.fecha_vencimiento.strftime("%d/%m/%Y")}.'}
    dias = (lic.fecha_vencimiento - hoy).days if lic.fecha_vencimiento else 9999
    return {'valida': True, 'estado': lic.estado, 'licencia': lic,
            'dias_restantes': dias, 'mensaje': ''}


_LICENSE_EXENT_ENDPOINTS = {
    'login', 'logout', 'static', 'licencia', 'activar_licencia',
    'desactivar_licencia', 'health_check',
}


@app.before_request
def verificar_licencia_sistema():
    """Bloquea el uso del sistema si la licencia no es válida."""
    endpoint = request.endpoint or ''
    if endpoint in _LICENSE_EXENT_ENDPOINTS or endpoint.startswith('static') \
            or endpoint.startswith('socketio'):
        return
    est = _estado_licencia()
    if est['valida']:
        return
    if request.path.startswith('/api/') or 'application/json' in (request.headers.get('Accept') or ''):
        return jsonify({'error': 'licencia_invalida', 'mensaje': est['mensaje']}), 402
    flash(f'Sistema no disponible: {est["mensaje"]}', 'danger')
    return redirect(url_for('licencia'))


_asegurar_licencia_trial()


@app.route('/licencia')
@login_required
def licencia():
    est = _estado_licencia()
    lic = est['licencia']
    historial = LicenciaSistema.query.order_by(LicenciaSistema.id.desc()).limit(10).all()
    return render_template('licencia.html', estado=est, licencia_actual=lic,
                           historial=historial, machine_id=_machine_fingerprint())


@app.route('/licencia/activar', methods=['POST'])
def activar_licencia():
    clave = request.form.get('clave', '')
    payload, error = _parsear_clave(clave)
    if error:
        flash(error, 'danger')
        return redirect(url_for('licencia'))
    hoy = date.today()
    try:
        f_venc = datetime.strptime(payload.get('v', ''), '%Y-%m-%d').date()
    except Exception:
        flash('La fecha de vencimiento de la licencia es inválida.', 'danger')
        return redirect(url_for('licencia'))
    if f_venc < hoy:
        flash(f'La licencia ya está vencida (venció {f_venc.strftime("%d/%m/%Y")}).', 'danger')
        return redirect(url_for('licencia'))
    # Vinculación a máquina: si la clave trae 'm', debe coincidir con este equipo
    m_clave = (payload.get('m') or '').strip().upper()
    fingerprint = _machine_fingerprint()
    if m_clave and m_clave != fingerprint:
        flash('Esta licencia está destinada a otro equipo (ID de máquina distinto).', 'danger')
        return redirect(url_for('licencia'))
    # Registrar licencia
    lic = LicenciaSistema(
        clave=clave.strip(),
        cliente=payload.get('c', ''),
        plan=payload.get('p', 'estandar'),
        fecha_emision=datetime.strptime(payload.get('i', hoy.isoformat()), '%Y-%m-%d').date(),
        fecha_vencimiento=f_venc,
        machine_hash=m_clave or fingerprint,
        estado='activa',
        notas=payload.get('n', ''),
        activada_en=datetime.utcnow())
    db.session.add(lic)
    db.session.commit()
    flash(f'Licencia activada correctamente para "{lic.cliente}". Válida hasta {f_venc.strftime("%d/%m/%Y")}.', 'success')
    return redirect(url_for('index'))


@app.route('/licencia/desactivar', methods=['POST'])
@role_required('administrador')
def desactivar_licencia():
    lic = _licencia_actual()
    if lic:
        lic.estado = 'suspendida'
        db.session.commit()
        flash('Licencia suspendida. El sistema quedará bloqueado hasta activar otra clave.', 'warning')
    return redirect(url_for('licencia'))


# ==================== FIN LICENCIAMIENTO ====================

if __name__ == '__main__':
    import sys
    try:
        print(f"Iniciando servidor en {app.config.get('HOST', '0.0.0.0')}:{app.config.get('PORT', 5000)}")
        print("Presiona CTRL+C para detener el servidor")
        socketio.run(app, 
                    host=app.config.get('HOST', '0.0.0.0'), 
                    port=app.config.get('PORT', 5000), 
                    debug=app.config.get('DEBUG', False),
                    use_reloader=False,
                    allow_unsafe_werkzeug=True)
    except KeyboardInterrupt:
        print("\nServidor detenido por el usuario")
        sys.exit(0)
    except Exception as e:
        print(f"Error al iniciar el servidor: {e}")
        sys.exit(1)
