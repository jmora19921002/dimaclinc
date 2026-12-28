"""
routes/clinico.py
=================
Blueprint de Módulos Clínicos para Dima Clinic:

  1. TRIAJE Y ADMISIÓN  ->  /recepcion/triaje            (Cola de triaje)
                            /recepcion/triaje/admision   (Admisión rápida)
  2. CARNETIZACIÓN Y QR ->  /pacientes/carnetizacion     (Gestión de carnet)
                            /paciente/carnet/<id>        (Carnet imprimible)
                            /portal/verificar/<token>    (Portal público)
  3. PIZARRA DIGITAL DE PISO -> /enfermeria/pizarra      (Estación enfermería)

El módulo se registra al final de app.py:
    from routes.clinico import clinico_bp, asegurar_esquema_modulos
    app.register_blueprint(clinico_bp)
"""
import base64
import io
import json
import uuid as uuid_lib
from datetime import datetime, date

from flask import (Blueprint, render_template, request, jsonify, flash,
                   redirect, url_for, current_app, session)
from flask_login import login_required, current_user
from sqlalchemy import or_, text as sa_text
from sqlalchemy import inspect as sa_inspect

from app import (
    db, role_required,
    Paciente, Seguro, EmpresaAfiliadora, Medico, Enfermera,
    Hospitalizacion, Cama, SignosVitales, Tratamiento,
    AdministracionTratamientoEnfermeria,
    EvaluacionEnfermeria, RegistroCuracionEnfermeria, Medicamento,
    CuentaPorCobrar, _crear_cargo,
)

clinico_bp = Blueprint('clinico', __name__)

# ---------------------------------------------------------------------------
# Modelos SQLAlchemy (portables: se crean como ENUM en MySQL 8 y como
# VARCHAR con CHECK en SQLite)
# ---------------------------------------------------------------------------
TIPOS_ATENCION = ('Emergencia', 'Consulta', 'Ambulatorio')
REMITENTES = ('Particular', 'Seguro', 'Empresa')
ESTADOS_ADMISION = ('En Espera', 'En Triaje', 'Atendido', 'Hospitalizado')
NIVELES_URGENCIA = ('Rojo', 'Naranja', 'Amarillo', 'Verde', 'Azul')

NIVEL_ORDEN = {'Rojo': 0, 'Naranja': 1, 'Amarillo': 2, 'Verde': 3, 'Azul': 4}
NIVEL_TEXTO = {
    'Rojo': 'Atención inmediata',
    'Naranja': 'Muy urgente',
    'Amarillo': 'Urgente',
    'Verde': 'Estándar',
    'Azul': 'No urgente',
}
NIVEL_COLOR = {'Rojo': '#ef4444', 'Naranja': '#f97316', 'Amarillo': '#eab308', 'Verde': '#22c55e', 'Azul': '#3b82f6'}

ROLES_TRIAJE = ('administrador', 'enfermera', 'medico', 'admision', 'recepcion')
ROLES_CARNET = ('administrador', 'administracion', 'enfermera', 'medico', 'admision', 'recepcion')
ROLES_PIZARRA = ('administrador', 'enfermera', 'medico')


class Admision(db.Model):
    __tablename__ = 'admisiones'

    id = db.Column(db.Integer, primary_key=True)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    tipo_atencion = db.Column(db.Enum(*TIPOS_ATENCION, name='admision_tipo_atencion'),
                              nullable=False, default='Consulta')
    motivo_consulta = db.Column(db.Text)
    remitente = db.Column(db.Enum(*REMITENTES, name='admision_remitente'),
                          nullable=False, default='Particular')
    acompanante_nombre = db.Column(db.String(150))
    acompanante_telefono = db.Column(db.String(30))
    estado = db.Column(db.Enum(*ESTADOS_ADMISION, name='admision_estado'),
                       nullable=False, default='En Espera')
    fecha_ingreso = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    fecha_atencion = db.Column(db.DateTime)
    registrado_por = db.Column(db.String(100))

    paciente = db.relationship('Paciente', backref='admisiones', foreign_keys=[paciente_id])
    triajes = db.relationship('Triage', backref='admision',
                              order_by='Triage.fecha_registro.desc()', cascade='all, delete-orphan')

    @property
    def espera_minutos(self):
        ref = self.fecha_atencion or datetime.utcnow()
        base = self.fecha_ingreso or ref
        return max(0, int((ref - base).total_seconds() // 60))

    @property
    def ultimo_triaje(self):
        return self.triajes[0] if self.triajes else None

    def a_dict(self):
        p = self.paciente
        dx = self.ultimo_triaje
        return {
            'id': self.id,
            'estado': self.estado,
            'tipo_atencion': self.tipo_atencion,
            'remitente': self.remitente,
            'motivo_consulta': self.motivo_consulta,
            'fecha_ingreso': self.fecha_ingreso.strftime('%d/%m/%Y %H:%M'),
            'espera_minutos': self.espera_minutos,
            'paciente': _paciente_resumen(p),
            'acompanante': {'nombre': self.acompanante_nombre, 'telefono': self.acompanante_telefono},
            'triaje': dx.a_dict() if dx else None,
        }


class Triage(db.Model):
    __tablename__ = 'triaje'

    id = db.Column(db.Integer, primary_key=True)
    admision_id = db.Column(db.Integer, db.ForeignKey('admisiones.id'), nullable=False)
    enfermero_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'))
    presion_arterial = db.Column(db.String(20))
    frecuencia_cardiaca = db.Column(db.Integer)
    temperatura = db.Column(db.Float)
    saturacion_oxigeno = db.Column(db.Float)
    glucemia = db.Column(db.Float)
    escala_dolor = db.Column(db.Integer)
    puntaje = db.Column(db.Integer, nullable=False, default=0)
    nivel_urgencia = db.Column(db.Enum(*NIVELES_URGENCIA, name='triaje_nivel_urgencia'),
                               nullable=False, default='Verde')
    observaciones = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    enfermero = db.relationship('Enfermera', backref='triages_registrados')

    def a_dict(self):
        return {
            'id': self.id,
            'nivel': self.nivel_urgencia,
            'texto': NIVEL_TEXTO.get(self.nivel_urgencia, ''),
            'color': NIVEL_COLOR.get(self.nivel_urgencia, '#22c55e'),
            'puntaje': self.puntaje,
            'fecha': self.fecha_registro.strftime('%d/%m/%Y %H:%M'),
            'presion_arterial': self.presion_arterial,
            'frecuencia_cardiaca': self.frecuencia_cardiaca,
            'temperatura': self.temperatura,
            'saturacion_oxigeno': self.saturacion_oxigeno,
            'glucemia': self.glucemia,
            'escala_dolor': self.escala_dolor,
            'observaciones': self.observaciones or '',
        }


class BalanceHidrico(db.Model):
    __tablename__ = 'balance_hidrico'

    id = db.Column(db.Integer, primary_key=True)
    hospitalizacion_id = db.Column(db.Integer, db.ForeignKey('hospitalizacion.id'), nullable=False)
    enfermera_id = db.Column(db.Integer, db.ForeignKey('enfermera.id'))
    tipo = db.Column(db.Enum('Ingreso', 'Egreso', name='balance_tipo'), nullable=False)
    descripcion = db.Column(db.String(200))
    cantidad_ml = db.Column(db.Float, nullable=False)
    fecha_registro = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    hospitalizacion = db.relationship('Hospitalizacion', backref='registros_balance_hidrico')
    enfermera = db.relationship('Enfermera', backref='balances_hidricos')


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _items_medicamentos_tratamiento(tratamiento):
    """Devuelve una fila por medicamento del tratamiento.

    Soporta tres formatos en medicamentos_suministrados:
    - JSON: [{"medicamento_id": "1", "dosis": "...", ...}] (módulo hospitalización)
    - Texto plano separado por ';': "APIRET 500mg c/8h (5 dias); LAFARCAINA 1g ..."
    - Vacío -> una fila genérica del tratamiento.
    """
    texto = (tratamiento.medicamentos_suministrados or '').strip()
    items = []
    if texto.startswith('['):
        try:
            arr = json.loads(texto)
        except Exception:
            arr = None
        if isinstance(arr, list):
            cache_nombres = {}
            for m in arr:
                if not isinstance(m, dict):
                    continue
                mid = m.get('medicamento_id') or m.get('id')
                nombre = m.get('nombre') or m.get('medicamento') or ''
                if not nombre and mid:
                    try:
                        mid_int = int(str(mid).replace('med_', ''))
                    except (TypeError, ValueError):
                        mid_int = None
                    if mid_int is None and str(mid).isdigit():
                        mid_int = int(mid)
                    if mid_int not in cache_nombres:
                        med = Medicamento.query.get(mid_int) if mid_int else None
                        cache_nombres[mid_int] = med.nombre if med else ''
                    nombre = cache_nombres.get(mid_int, '')
                detalle = ' '.join(str(m.get(k) or '') for k in
                                   ('dosis', 'frecuencia', 'duracion', 'forma_administracion')
                                   if m.get(k)).strip()
                items.append({'key': len(items), 'nombre': nombre or 'Medicamento',
                              'detalle': detalle})
            if items:
                return items
    # Texto plano: cada segmento separado por ';' es un medicamento
    for i, parte in enumerate(p for p in texto.split(';') if p.strip()):
        items.append({'key': i, 'nombre': parte.strip(), 'detalle': ''})
    if not items:
        items.append({'key': 0, 'nombre': f'Tratamiento #{tratamiento.id}', 'detalle': ''})
    return items


def _paciente_resumen(p: Paciente):
    edad = _edad(p.fecha_nacimiento)
    return {
        'id': p.id,
        'nombre': p.nombre or '',
        'apellido': p.apellido or '',
        'dni': p.dni or '',
        'edad': edad,
        'genero': p.genero or '',
        'telefono': p.telefono or '',
        'grupo_sanguineo': getattr(p, 'grupo_sanguineo', None) or '',
        'alergias': getattr(p, 'alergias', None) or '',
        'tiene_token': bool(getattr(p, 'uuid_token', None)),
    }


def _edad(fecha_nac):
    if not fecha_nac:
        return None
    hoy = date.today()
    try:
        fn = fecha_nac.date() if isinstance(fecha_nac, datetime) else fecha_nac
    except Exception:
        return None
    return hoy.year - fn.year - ((hoy.month, hoy.day) < (fn.month, fn.day))


def _nombre_completo(paciente):
    return f"{paciente.nombre or ''} {paciente.apellido or ''}".strip()


def api_resp(ok=True, error=None, mensaje=None, **datos):
    """Respuesta JSON estandarizada para todos los endpoints AJAX del blueprint."""
    payload = {'ok': ok}
    if not ok and error is not None:
        payload['error'] = str(error)
    if mensaje is not None:
        payload['mensaje'] = mensaje
    payload.update(datos)
    status = 200 if ok else 400
    return jsonify(payload), status


def claves_numericas(fuente, claves, es_int=('frecuencia_cardiaca', 'frecuencia_respiratoria',
                                             'escala_dolor')):
    """Extrae campos numéricos tolerando cadenas vacías del formulario/JSON."""
    valores = {}
    for campo in claves:
        bruto = fuente.get(campo)
        if bruto in (None, ''):
            continue
        try:
            valores[campo] = int(str(bruto).strip()) if campo in es_int else float(str(bruto).strip())
        except (ValueError, TypeError):
            continue
    return valores


def calcular_urgencia(frecuencia_cardiaca=None, temperatura=None, saturacion_oxigeno=None,
                      sistolica=None, escala_dolor=None, glucemia=None):
    """
    Calcula un puntaje estilo NEWS2-lite (sobre parámetros disponibles) y lo
    mapea a la escala de colores de Manchester:

        Rojo     >= 7 puntos o valor crítico aislado (paro inminente)
        Naranja  5 - 6 puntos
        Amarillo 3 - 4 puntos
        Verde    1 - 2 puntos
        Azul     0 puntos con dolor <= 1 (no urgente)
    """
    puntaje = 0

    if frecuencia_cardiaca is not None:
        fc = frecuencia_cardiaca
        if fc <= 40:
            puntaje += 3
        elif fc <= 50:
            puntaje += 1
        elif fc <= 90:
            pass
        elif fc <= 110:
            puntaje += 1
        elif fc <= 130:
            puntaje += 2
        else:
            puntaje += 3

    if temperatura is not None:
        t = temperatura
        if t < 35.0:
            puntaje += 3
        elif t < 36.1:
            puntaje += 1
        elif t <= 38.0:
            pass
        elif t <= 39.0:
            puntaje += 1
        else:
            puntaje += 2

    if saturacion_oxigeno is not None:
        s = saturacion_oxigeno
        if s <= 91:
            puntaje += 3
        elif s <= 93:
            puntaje += 2
        elif s <= 95:
            puntaje += 1

    if sistolica is not None:
        sis = sistolica
        if sis < 70:
            puntaje += 3
        elif sis < 90:
            puntaje += 2
        elif sis < 100:
            puntaje += 1

    if glucemia is not None:
        g = glucemia
        if g < 54:
            puntaje += 3
        elif g < 70:
            puntaje += 1
        elif g > 250:
            puntaje += 2

    dolor = int(escala_dolor) if escala_dolor is not None else None
    if dolor is not None:
        if dolor >= 7:
            puntaje += 2
        elif dolor >= 4:
            puntaje += 1

    # Valores críticos aislados: saltan directamente a Rojo
    falla_critica = (
        (saturacion_oxigeno is not None and saturacion_oxigeno < 80) or
        (frecuencia_cardiaca is not None and frecuencia_cardiaca < 25) or
        (sistolica is not None and sistolica < 65)
    )
    if falla_critica:
        return puntaje, 'Rojo'

    if puntaje >= 7:
        nivel = 'Rojo'
    elif puntaje >= 5:
        nivel = 'Naranja'
    elif puntaje >= 3:
        nivel = 'Amarillo'
    elif puntaje <= 0 and (dolor is None or dolor <= 1):
        nivel = 'Azul'
    else:
        nivel = 'Verde'
    return puntaje, nivel


def nivel_pizarra(puntaje):
    """Indicador de estado clínico simple para la pizarra: Verde/Amarillo/Rojo."""
    if puntaje >= 7:
        return 'Rojo'
    if puntaje >= 3:
        return 'Amarillo'
    return 'Verde'


def generar_qr_base64(contenido, box_size=8):
    """Devuelve un data-URI PNG del QR que apunta a `contenido` (None si falta qrcode)."""
    try:
        import qrcode
    except ImportError:
        current_app.logger.warning(
            "La librería 'qrcode' no está instalada. Instale con: pip install qrcode[pil]")
        return None
    try:
        qr = qrcode.QRCode(box_size=box_size, border=2)
        qr.add_data(contenido)
        qr.make(fit=True)
        imagen = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        imagen.save(buffer, format='PNG')
        return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')
    except Exception as exc:
        current_app.logger.error(f'Error generando QR: {exc}')
        return None


def asegurar_token_paciente(paciente, commit=True):
    """Genera uuid_token para el paciente si aún no lo tiene (idempotente)."""
    if getattr(paciente, 'uuid_token', None):
        return paciente.uuid_token
    paciente.uuid_token = uuid_lib.uuid4().hex
    if commit:
        db.session.commit()
    return paciente.uuid_token


# ---------------------------------------------------------------------------
# Instalación de esquema (idempotente, soporta MySQL 8 y SQLite)
# ---------------------------------------------------------------------------
MEJORAS_ESQUEMA = {
    'paciente': [
        ('uuid_token', 'VARCHAR(64)'),
        ('grupo_sanguineo', 'VARCHAR(10)'),
        ('alergias', 'TEXT'),
    ],
    'cama': [
        ('habitacion', 'VARCHAR(30)'),
    ],
}


def asegurar_esquema_modulos():
    """
    Crea las tablas nuevas, agrega columnas faltantes (paciente y cama) y
    genera tokens UUID para pacientes existentes. Debe llamarse dentro de un
    app_context (se invoca automáticamente al registrar el blueprint).
    """
    inspector = sa_inspect(db.engine)
    with db.engine.connect() as conexion:
        for tabla, columnas in MEJORAS_ESQUEMA.items():
            try:
                columnas_existentes = {c['name'].lower()
                                       for c in inspector.get_columns(tabla)}
            except Exception:
                continue
            for nombre, tipo in columnas:
                if nombre.lower() in columnas_existentes:
                    continue
                try:
                    conexion.execute(sa_text(f'ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}'))
                    columnas_existentes.add(nombre.lower())
                except Exception as exc:
                    current_app.logger.warning(f'Mantenimiento de esquema ({tabla}.{nombre}): {exc}')
        conexion.commit()

    db.create_all()

    # Tokens para pacientes existentes
    pendientes = Paciente.query.filter(
        or_(Paciente.uuid_token.is_(None), Paciente.uuid_token == '')
    ).all()
    for paciente in pendientes:
        paciente.uuid_token = uuid_lib.uuid4().hex
    if pendientes:
        db.session.commit()

    # Índice único sobre el token (tolerable si la BD lo crea vía DDL)
    try:
        with db.engine.connect() as conexion:
            conexion.execute(sa_text(
                'CREATE UNIQUE INDEX uq_paciente_uuid_token ON paciente (uuid_token)'))
            conexion.commit()
    except Exception:
        pass

    db.session.commit()


def _anexo_fuente():
    fuente = request.get_json(silent=True)
    if fuente is None:
        fuente = request.form.to_dict()
    return fuente or {}


# ---------------------------------------------------------------------------
# MÓDULO 1: TRIAJE Y ADMISIÓN
# ---------------------------------------------------------------------------
@clinico_bp.route('/recepcion/triaje')
@login_required
@role_required(*ROLES_TRIAJE)
def triaje():
    return render_template('triaje/cola.html')


@clinico_bp.route('/recepcion/triaje/admision', methods=['GET', 'POST'])
@login_required
@role_required(*ROLES_TRIAJE)
def admision_rapida():
    if request.method == 'POST':
        paciente_id = (request.form.get('paciente_id') or '').strip()
        if not paciente_id or not paciente_id.isdigit():
            flash('Debe seleccionar un paciente válido.', 'danger')
            return redirect(url_for('clinico.admision_rapida'))

        paciente = Paciente.query.get(int(paciente_id))
        if not paciente:
            flash('Paciente no encontrado en el sistema.', 'danger')
            return redirect(url_for('clinico.admision_rapida'))

        duplicada = Admision.query.filter(
            Admision.paciente_id == paciente.id,
            Admision.estado.in_(['En Espera', 'En Triaje'])
        ).first()
        if duplicada:
            flash(f'ATENCIÓN: El paciente ya tiene una admisión activa (#{duplicada.id}) en estado '
                  f'"{duplicada.estado}".', 'warning')
            return redirect(url_for('clinico.triaje'))

        tipo_atencion = request.form.get('tipo_atencion', 'Consulta')
        remitente = request.form.get('remitente', 'Particular')
        admision = Admision(
            paciente_id=paciente.id,
            tipo_atencion=tipo_atencion if tipo_atencion in TIPOS_ATENCION else 'Consulta',
            motivo_consulta=(request.form.get('motivo_consulta') or '').strip(),
            remitente=remitente if remitente in REMITENTES else 'Particular',
            acompanante_nombre=(request.form.get('acompanante_nombre') or '').strip(),
            acompanante_telefono=(request.form.get('acompanante_telefono') or '').strip(),
            estado='En Espera',
            registrado_por=getattr(current_user, 'username', None)
        )
        try:
            db.session.add(admision)
            db.session.commit()
            flash(f'Admisión #{admision.id} de {_nombre_completo(paciente)} registrada como '
                  f'"{admision.tipo_atencion}". Diríjase a la Cola de Triaje.', 'success')
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error(f'Error al registrar admisión: {exc}')
            flash(f'Error al registrar la admisión: {exc}', 'danger')
        return redirect(url_for('clinico.triaje'))
    return render_template('triaje/admision.html')


@clinico_bp.route('/api/pacientes/crear', methods=['POST'])
@login_required
def api_crear_paciente():
    """Alta rápida de paciente (JSON). Usado por el modal "Registrar paciente"
    incrustado en los formularios de admisión, triaje, consultas,
    emergencias, hospitalizaciones y recepción.

    Campos requeridos: dni, nombre, apellido, fecha_nacimiento, genero.
    Campos de contacto/facturación electrónica: telefono, email, direccion.
    """
    datos = request.get_json(silent=True) or request.form
    dni = (datos.get('dni') or '').strip()
    nombre = (datos.get('nombre') or '').strip()
    apellido = (datos.get('apellido') or '').strip()
    fecha_raw = (datos.get('fecha_nacimiento') or '').strip()
    genero = (datos.get('genero') or '').strip()

    if not all([dni, nombre, apellido, fecha_raw, genero]):
        return jsonify({'ok': False,
                        'error': 'Complete cédula, nombre, apellido, fecha de nacimiento y género.'}), 400
    if not (4 <= len(dni) <= 20):
        return jsonify({'ok': False,
                        'error': 'La cédula/RIF debe tener entre 4 y 20 caracteres.'}), 400
    try:
        fecha_nac = datetime.strptime(fecha_raw, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'ok': False,
                        'error': 'Fecha de nacimiento inválida (formato AAAA-MM-DD).'}), 400
    if Paciente.query.filter_by(dni=dni).first():
        return jsonify({'ok': False,
                        'error': f'Ya existe un paciente con la cédula/RIF {dni}.'}), 409

    paciente = Paciente(
        dni=dni,
        nombre=nombre,
        apellido=apellido,
        fecha_nacimiento=fecha_nac,
        genero=genero,
        telefono=(datos.get('telefono') or '').strip(),
        email=(datos.get('email') or '').strip(),
        direccion=(datos.get('direccion') or '').strip(),
        grupo_sanguineo=(datos.get('grupo_sanguineo') or '').strip() or None,
        alergias=(datos.get('alergias') or '').strip() or None,
        alergias_ninguna=bool(datos.get('alergias_ninguna')),
        antecedentes_medicos=(datos.get('antecedentes_medicos') or '').strip() or None,
        alertas_medicas=(datos.get('alertas_medicas') or '').strip() or None,
    )
    try:
        db.session.add(paciente)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(f'Error al crear paciente rápido: {exc}')
        return jsonify({'ok': False, 'error': 'No se pudo registrar el paciente.'}), 500

    return jsonify({
        'ok': True,
        'paciente': {
            'id': paciente.id,
            'dni': paciente.dni,
            'nombre': paciente.nombre,
            'apellido': paciente.apellido,
            'nombre_completo': f'{paciente.nombre} {paciente.apellido}',
            'telefono': paciente.telefono or '',
            'email': paciente.email or '',
            'direccion': paciente.direccion or '',
        },
        'mensaje': f'Paciente {paciente.nombre} {paciente.apellido} registrado.'
    })


@clinico_bp.route('/api/pacientes/buscar')
@login_required
def api_buscar_pacientes():
    """Búsqueda en vivo de pacientes (DNI, nombre, apellido)."""
    termino = (request.args.get('q') or '').strip()
    if len(termino) < 2:
        return jsonify({'ok': True, 'resultados': []})
    patron = f'%{termino}%'
    pacientes = Paciente.query.filter(or_(
        Paciente.dni.ilike(patron),
        Paciente.nombre.ilike(patron),
        Paciente.apellido.ilike(patron)
    )).order_by(Paciente.nombre).limit(15).all()

    resultados = []
    for p in pacientes:
        resumen = _paciente_resumen(p)
        seguro = Seguro.query.get(p.seguro_id) if p.seguro_id else None
        empresa = EmpresaAfiliadora.query.get(p.empresa_afiliadora_id) if p.empresa_afiliadora_id else None
        resumen['seguro'] = seguro.nombre if seguro else ''
        resumen['empresa'] = empresa.nombre if empresa else ''
        resultados.append(resumen)
    return jsonify({'ok': True, 'resultados': resultados})


@clinico_bp.route('/api/triaje/cola')
@login_required
@role_required(*ROLES_TRIAJE)
def api_cola_triaje():
    pendientes = Admision.query.filter(Admision.estado.in_(['En Espera', 'En Triaje'])).all()
    limite_atendidas = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    atendidas = Admision.query.filter(
        Admision.estado.in_(['Atendido', 'Hospitalizado']),
        Admision.fecha_ingreso >= limite_atendidas
    ).all()

    items = [a.a_dict() for a in pendientes] + [a.a_dict() for a in atendidas]

    def _orden(item):
        pendiente = item['estado'] in ('En Espera', 'En Triaje')
        triaje_item = item.get('triaje')
        if pendiente:
            nivel = NIVEL_ORDEN.get(triaje_item['nivel'], 4) if triaje_item else -1
            espera = item.get('espera_minutos') or 0
            return (0, nivel, -espera, item['id'])
        return (1, 0, 0, item['id'])

    items.sort(key=_orden)
    kpis = {
        'total': len(pendientes),
        'espera': sum(1 for a in pendientes if a.estado == 'En Espera'),
        'en_triaje': sum(1 for a in pendientes if a.estado == 'En Triaje'),
        'atendidas': sum(1 for a in atendidas if a.estado == 'Atendido'),
        'hospitalizadas': sum(1 for a in atendidas if a.estado == 'Hospitalizado'),
        'criticas': sum(1 for a in pendientes if a.ultimo_triaje and a.ultimo_triaje.nivel_urgencia in ('Rojo', 'Naranja')),
    }
    return jsonify({
        'ok': True,
        'actualizado': datetime.now().strftime('%d/%m/%Y %H:%M:%S'),
        'kpis': kpis,
        'items': items,
    })


@clinico_bp.route('/api/triaje', methods=['POST'])
@login_required
@role_required(*ROLES_TRIAJE)
def api_registrar_triaje():
    """Registra el triaje de una admisión con clasificación de Manchester automática."""
    fuentes = _anexo_fuente()
    try:
        admision_id = int(fuentes.get('admision_id') or 0)
    except (ValueError, TypeError):
        return api_resp(False, error='admision_id inválido')
    admision = Admision.query.get(admision_id)
    if not admision:
        return api_resp(False, error='Admisión no encontrada')

    numericos = claves_numericas(fuentes, ['frecuencia_cardiaca', 'temperatura', 'saturacion_oxigeno',
                                           'glucemia', 'escala_dolor'])
    presion = (fuentes.get('presion_arterial') or '').strip()
    sistolica = None
    if presion:
        partes = presion.replace(' ', '').split('/')
        try:
            sistolica = float(partes[0])
        except (IndexError, ValueError):
            sistolica = None

    puntaje, nivel = calcular_urgencia(
        frecuencia_cardiaca=numericos.get('frecuencia_cardiaca'),
        temperatura=numericos.get('temperatura'),
        saturacion_oxigeno=numericos.get('saturacion_oxigeno'),
        sistolica=sistolica,
        escala_dolor=numericos.get('escala_dolor'),
        glucemia=numericos.get('glucemia'),
    )

    nivel_manual = (fuentes.get('nivel_urgencia') or '').strip()
    if nivel_manual in NIVELES_URGENCIA:
        nivel = nivel_manual

    try:
        triaje_registro = Triage(
            admision_id=admision.id,
            enfermero_id=fuentes.get('enfermero_id') or None,
            presion_arterial=presion or None,
            frecuencia_cardiaca=numericos.get('frecuencia_cardiaca'),
            temperatura=numericos.get('temperatura'),
            saturacion_oxigeno=numericos.get('saturacion_oxigeno'),
            glucemia=numericos.get('glucemia'),
            escala_dolor=numericos.get('escala_dolor'),
            puntaje=puntaje,
            nivel_urgencia=nivel,
            observaciones=(fuentes.get('observaciones') or '').strip() or None,
        )
        db.session.add(triaje_registro)
        admision.estado = 'En Triaje'
        db.session.commit()
        return api_resp(True,
                        mensaje=f'Triaje de {_nombre_completo(admision.paciente)} registrado: '
                                f'nivel {nivel} ({NIVEL_TEXTO[nivel]}), puntaje {puntaje}.',
                        **triaje_registro.a_dict(), admision_id=admision.id,
                        estado_admision=admision.estado)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(f'Error registrando triaje: {exc}')
        return api_resp(False, error=f'No se pudo registrar el triaje: {exc}')


@clinico_bp.route('/api/triaje/<int:admision_id>/estado', methods=['POST'])
@login_required
@role_required(*ROLES_TRIAJE)
def api_cambiar_estado_admision(admision_id):
    admision = Admision.query.get_or_404(admision_id)
    nuevo_estado = (request.get_json(silent=True) or {}).get('estado') or request.form.get('estado')
    if nuevo_estado not in ESTADOS_ADMISION:
        return api_resp(False, error='Estado no válido')
    try:
        admision.estado = nuevo_estado
        if nuevo_estado == 'Atendido' and not admision.fecha_atencion:
            admision.fecha_atencion = datetime.utcnow()
        db.session.commit()
        return api_resp(True, mensaje=f'Admisión #{admision.id}: estado "{nuevo_estado}".',
                        estado=nuevo_estado)
    except Exception as exc:
        db.session.rollback()
        return api_resp(False, error=str(exc))


# ---------------------------------------------------------------------------
# MÓDULO 2: CARNETIZACIÓN Y CÓDIGO QR
# ---------------------------------------------------------------------------
@clinico_bp.route('/pacientes/carnetizacion')
@login_required
@role_required(*ROLES_CARNET)
def carnetizacion():
    return render_template('carnetizacion/index.html')


@clinico_bp.route('/paciente/carnet/<int:id>')
@login_required
@role_required(*ROLES_CARNET)
def carnet_imprimir(id):
    paciente = Paciente.query.get_or_404(id)
    asegurado = asegurar_token_paciente(paciente)
    portal_url = url_for('clinico.portal_verificar', token=asegurado, _external=True)
    seguro = Seguro.query.get(paciente.seguro_id) if paciente.seguro_id else None
    empresa = EmpresaAfiliadora.query.get(paciente.empresa_afiliadora_id) if paciente.empresa_afiliadora_id else None
    return render_template('carnet/imprimir.html',
                           paciente=paciente,
                           codigo_qr=generar_qr_base64(portal_url),
                           token_corto=asegurado[:8].upper(),
                           fecha_emision=datetime.now().strftime('%d/%m/%Y %H:%M'),
                           edad=_edad(paciente.fecha_nacimiento),
                           segura=seguro.nombre if seguro else '',
                           empresa=empresa.nombre if empresa else '')


@clinico_bp.route('/api/carnetizacion')
@login_required
@role_required(*ROLES_CARNET)
def api_carnetizacion():
    """Listado de pacientes con carnet para la tabla de gestión."""
    pacientes = Paciente.query.order_by(Paciente.apellido.asc(), Paciente.nombre.asc()).all()
    return jsonify({
        'ok': True,
        'total': len(pacientes),
        'items': [_paciente_resumen(p) for p in pacientes],
    })


@clinico_bp.route('/pacientes/carnetizacion/accion', methods=['POST'])
@login_required
@role_required(*ROLES_CARNET)
def carnetizacion_accion():
    """Acciones desde la pantalla de gestión: url (copiar enlace) y regenerar (token nuevo)."""
    data = _anexo_fuente()
    accion = (data.get('accion') or 'regenerar').strip()
    try:
        paciente_id = int(data.get('paciente_id') or 0)
    except (ValueError, TypeError):
        return api_resp(False, error='paciente_id inválido')
    paciente = Paciente.query.get(paciente_id)
    if not paciente:
        return api_resp(False, error='Paciente no encontrado')
    if accion == 'url':
        token = asegurar_token_paciente(paciente, commit=False)
        portal_url = url_for('clinico.portal_verificar', token=token, _external=True)
        db.session.commit()
        return api_resp(True, url=portal_url, token=token)
    if accion == 'regenerar':
        paciente.uuid_token = uuid_lib.uuid4().hex
        db.session.commit()
        return api_resp(True,
                        mensaje=f'Nuevo token QR generado para {_nombre_completo(paciente)}. '
                                f'Vuelva a imprimir el carnet.',
                        token=paciente.uuid_token)
    return api_resp(False, error=f'Acción desconocida: {accion}')


def _resumen_clinico_portal(paciente):
    """Datos clínicos que se muestran en los portales del paciente (QR y autoservicio)."""
    seguro = Seguro.query.get(paciente.seguro_id) if paciente.seguro_id else None
    empresa = EmpresaAfiliadora.query.get(paciente.empresa_afiliadora_id) \
        if paciente.empresa_afiliadora_id else None
    signos = (SignosVitales.query.filter_by(paciente_id=paciente.id)
              .order_by(SignosVitales.fecha_hora.desc()).limit(5).all())
    signos_vitales = [{
        'fecha': s.fecha_hora.strftime('%d/%m/%Y %H:%M'),
        'presion_arterial': s.presion_arterial,
        'frecuencia_cardiaca': s.frecuencia_cardiaca,
        'temperatura': s.temperatura,
        'saturacion_oxigeno': s.saturacion_oxigeno,
    } for s in signos]
    tratamientos_activos = (Tratamiento.query.filter_by(paciente_id=paciente.id, estado='activo')
                            .order_by(Tratamiento.fecha_inicio.desc()).limit(5).all())
    tratamientos = [{
        'fecha': t.fecha_inicio.strftime('%d/%m/%Y') if t.fecha_inicio else '',
        'descripcion': t.observaciones or '',
        'medicamentos_suministrados': t.medicamentos_suministrados or '',
        'estado': t.estado,
    } for t in tratamientos_activos]
    admisiones = (Admision.query.filter_by(paciente_id=paciente.id)
                  .order_by(Admision.fecha_ingreso.desc()).limit(3).all())
    hospitalizaciones = (Hospitalizacion.query.filter_by(paciente_id=paciente.id)
                         .order_by(Hospitalizacion.fecha_ingreso.desc()).limit(3).all())
    data = {
        'nombre_completo': _nombre_completo(paciente),
        'dni': paciente.dni,
        'edad': _edad(paciente.fecha_nacimiento),
        'genero': paciente.genero,
        'grupo_sanguineo': getattr(paciente, 'grupo_sanguineo', None) or '',
        'alergias': getattr(paciente, 'alergias', None) or '',
        'seguro': seguro.nombre if seguro else '',
        'empresa': empresa.nombre if empresa else '',
        'admisiones': [{"fecha": a.fecha_ingreso.strftime('%d/%m/%Y %H:%M'),
                        "tipo": a.tipo_atencion, "estado": a.estado} for a in admisiones],
        'hospitalizaciones': [
            {"fecha": h.fecha_ingreso.strftime('%d/%m/%Y %H:%M'),
             "medico": _nombre_completo(h.medico) if h.medico else '',
             "estado": h.estado} for h in hospitalizaciones],
    }
    return data, signos_vitales, tratamientos


@clinico_bp.route('/portal/verificar/<token>', methods=['GET', 'POST'])
def portal_verificar(token):
    """
    Portal público del paciente.
    Con una sesión ya atendido (GET sin verificación) muestra sólo que el
    registro es válido; con el DNI (POST `dni`) ofrece un resumen clínico básico.
    """
    paciente = Paciente.query.filter_by(uuid_token=token).first()
    if not paciente:
        return render_template('portal/verificar.html', token=None, paciente=None,
                               verificado=False, error='Código QR no válido o expirado.',
                               edad=None, signos_vitales=[], tratamientos=[],
                               data=None, anio=datetime.now().year), 404

    verificado = False
    error_msg = None
    data = None
    signos_vitales = []
    tratamientos = []
    if request.method == 'POST':
        dni_ingresado = (request.form.get('dni') or '').strip()
        if not dni_ingresado:
            error_msg = 'Ingrese su número de cédula para continuar.'
        elif dni_ingresado == (paciente.dni or '').strip():
            verificado = True
            data, signos_vitales, tratamientos = _resumen_clinico_portal(paciente)
        else:
            error_msg = 'La cédula ingresada no coincide con el registro del código.'

    return render_template('portal/verificar.html', token=token, paciente=paciente,
                           verificado=verificado, error=error_msg,
                           edad=_edad(paciente.fecha_nacimiento),
                           signos_vitales=signos_vitales, tratamientos=tratamientos,
                           data=data, anio=datetime.now().year)


# ---------------------------------------------------------------------------
# PORTAL AUTO-SERVICIO DEL PACIENTE (/portal-paciente)
# Acceso con cédula + fecha de nacimiento; la sesión se guarda en `session`.
# ---------------------------------------------------------------------------
PORTAL_SESSION_KEY = 'portal_paciente_id'


def _paciente_portal_sesion():
    paciente_id = session.get(PORTAL_SESSION_KEY)
    if not paciente_id:
        return None
    return Paciente.query.get(paciente_id)


@clinico_bp.route('/portal-paciente', methods=['GET', 'POST'])
def portal_paciente():
    paciente = _paciente_portal_sesion()

    if request.method == 'POST':
        if paciente:
            return redirect(url_for('clinico.portal_paciente'))
        dni = (request.form.get('dni') or '').strip()
        fecha_str = (request.form.get('fecha_nacimiento') or '').strip()
        error_msg = None
        if not dni or not fecha_str:
            error_msg = 'Ingrese su cédula y fecha de nacimiento.'
        else:
            try:
                fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
            except ValueError:
                fecha = None
            candidato = Paciente.query.filter_by(dni=dni).first() if fecha else None
            if candidato and candidato.fecha_nacimiento == fecha:
                session[PORTAL_SESSION_KEY] = candidato.id
                session.modified = True
                return redirect(url_for('clinico.portal_paciente'))
            error_msg = 'Los datos ingresados no coinciden con ningún registro.'
        return render_template('portal/autoservicio.html', paciente=None,
                               error=error_msg, anio=datetime.now().year)

    if not paciente:
        return render_template('portal/autoservicio.html', paciente=None,
                               error=None, anio=datetime.now().year)

    data, signos_vitales, tratamientos = _resumen_clinico_portal(paciente)
    return render_template('portal/autoservicio.html', paciente=paciente,
                           verificado=True, error=None, data=data,
                           signos_vitales=signos_vitales, tratamientos=tratamientos,
                           edad=_edad(paciente.fecha_nacimiento),
                           anio=datetime.now().year)


@clinico_bp.route('/portal-paciente/salir')
def portal_paciente_salir():
    session.pop(PORTAL_SESSION_KEY, None)
    return redirect(url_for('clinico.portal_paciente'))


# ---------------------------------------------------------------------------
# MÓDULO 3: PIZARRA DIGITAL DE PISO
# ---------------------------------------------------------------------------
def _calcular_puntos_signos(sv: SignosVitales):
    sistolica = None
    if sv.presion_arterial and '/' in sv.presion_arterial:
        try:
            sistolica = float(str(sv.presion_arterial).split('/')[0])
        except (ValueError, TypeError):
            sistolica = None
    puntaje, _ = calcular_urgencia(
        frecuencia_cardiaca=sv.frecuencia_cardiaca,
        temperatura=sv.temperatura,
        saturacion_oxigeno=sv.saturacion_oxigeno,
        sistolica=sistolica,
    )
    return puntaje


@clinico_bp.route('/enfermeria/pizarra')
@login_required
@role_required(*ROLES_PIZARRA)
def pizarra():
    pisos_registrados = sorted({c.piso for c in Cama.query.with_entities(Cama.piso).distinct()
                                if c.piso})
    enfermeras = Enfermera.query.order_by(Enfermera.apellido).all()
    enfermera_actual = None
    if getattr(current_user, 'rol', None) == 'enfermera' and getattr(current_user, 'enfermera_asignada', None):
        enfermera_actual = current_user.enfermera_asignada.id
    return render_template('enfermeria/pizarra.html', pisos=pisos_registrados,
                           enfermeras=enfermeras, enfermera_actual=enfermera_actual)


@clinico_bp.route('/api/enfermeria/pizarra/estado')
@login_required
@role_required(*ROLES_PIZARRA)
def api_pizarra_estado():
    camas = Cama.query.order_by(Cama.piso.asc(), Cama.habitacion.asc(), Cama.numero.asc()).all()
    todas_activas = Hospitalizacion.query.filter_by(estado='activa').all()
    activas = {h.cama_id: h for h in todas_activas if h.cama_id}
    ids_camas = {c.id for c in camas}
    sin_cama = [h for h in todas_activas
                if not h.cama_id or h.cama_id not in ids_camas]
    hosp_ids = [h.id for h in todas_activas]

    # último signo vital por hospitalización
    ultimo_signo_mapa = {}
    if hosp_ids:
        signos = (SignosVitales.query.filter(SignosVitales.hospitalizacion_id.in_(hosp_ids))
                  .order_by(SignosVitales.fecha_hora.desc()).all())
        for sv in signos:
            if sv.hospitalizacion_id not in ultimo_signo_mapa:
                ultimo_signo_mapa[sv.hospitalizacion_id] = sv

    # tratamientos activos por paciente (incluye hospitalizados sin cama).
    # Si el paciente tiene varias hospitalizaciones activas, el tratamiento se
    # muestra solo en la más reciente para evitar suministros duplicados.
    paciente_ids = {h.paciente_id for h in todas_activas}
    hosp_principal = {}
    for h in todas_activas:
        actual = hosp_principal.get(h.paciente_id)
        if actual is None or (h.fecha_ingreso or datetime.min) > (actual.fecha_ingreso or datetime.min):
            hosp_principal[h.paciente_id] = h
    tratamientos_pendientes = {}
    admin_recientes = {}
    if paciente_ids:
        activos = Tratamiento.query.filter(Tratamiento.paciente_id.in_(paciente_ids),
                                           Tratamiento.estado == 'activo').all()
        tratamientos_por_paciente = {}
        tratamiento_ids = []
        for t in activos:
            tratamientos_por_paciente.setdefault(t.paciente_id, []).append(t)
            tratamiento_ids.append(t.id)
        if tratamiento_ids:
            admins = (AdministracionTratamientoEnfermeria.query
                      .filter(AdministracionTratamientoEnfermeria.tratamiento_id.in_(tratamiento_ids))
                      .order_by(AdministracionTratamientoEnfermeria.fecha_administracion.desc()).all())
            for a in admins:
                admin_recientes.setdefault(a.tratamiento_id, a)
        for pid, lista in tratamientos_por_paciente.items():
            items = []
            for t in lista:
                ultima = admin_recientes.get(t.id)
                for med in _items_medicamentos_tratamiento(t):
                    items.append({
                        'id': t.id,
                        'med_key': med['key'],
                        'nombre': med['nombre'],
                        'detalle': med['detalle'],
                        'inicio': t.fecha_inicio.strftime('%d/%m/%Y') if t.fecha_inicio else '',
                        'ultima_dosis': ultima.fecha_administracion.strftime('%d/%m/%Y %H:%M')
                                        if ultima else 'Sin suministrar',
                    })
            tratamientos_pendientes[pid] = items

    pisos_payload = {}
    kpis = {'total_camas': len(camas), 'ocupadas': 0, 'disponibles': 0,
            'alertas_rojas': 0, 'alertas_amarillas': 0, 'sin_datos': 0}

    for cama in camas:
        hospitalizacion = activas.get(cama.id)
        item = {
            'id': cama.id,
            'numero': cama.numero,
            'piso': cama.piso or '—',
            'habitacion': cama.habitacion or cama.numero,
            'tipo': cama.tipo or '',
            'ocupada': False,
            'paciente': None,
            'dias_estancia': 0,
            'medico': '',
            'ultimo_signo': None,
            'nivel': 'Nivel_sin_datos',
            'color': '#9ca3af',
            'estado_texto': 'Libre',
            'puntaje': None,
            'tratamientos': [],
            'balance': None,
            'hospitalizacion_id': None,
        }
        if hospitalizacion:
            puntaje = None
            nivel = None
            signo_actual = ultimo_signo_mapa.get(hospitalizacion.id)
            if signo_actual:
                puntaje = _calcular_puntos_signos(signo_actual)
                nivel = nivel_pizarra(puntaje)
                # Factores críticos aislados escalan a Rojo aunque el puntaje sea medio
                sistolica_sv = None
                if signo_actual.presion_arterial and '/' in signo_actual.presion_arterial:
                    try:
                        sistolica_sv = float(str(signo_actual.presion_arterial).split('/')[0])
                    except (ValueError, TypeError):
                        sistolica_sv = None
                factor_critico = (
                    (signo_actual.saturacion_oxigeno is not None and signo_actual.saturacion_oxigeno < 90) or
                    (signo_actual.frecuencia_cardiaca is not None and signo_actual.frecuencia_cardiaca < 40) or
                    (sistolica_sv is not None and sistolica_sv < 70)
                )
                if factor_critico:
                    nivel = 'Rojo'
            dias_calculados = (datetime.utcnow() - (hospitalizacion.fecha_ingreso or datetime.utcnow())).days
            dias_calculados = max(0, dias_calculados)
            dias_estancia = hospitalizacion.dias_hospitalizado or dias_calculados

            item.update({
                'ocupada': True,
                'paciente': _paciente_resumen(hospitalizacion.paciente),
                'dias_estancia': dias_estancia,
                'medico': _nombre_completo(hospitalizacion.medico) if hospitalizacion.medico else '',
                'hospitalizacion_id': hospitalizacion.id,
                'ultimo_signo': {
                    'fecha': signo_actual.fecha_hora.strftime('%d/%m/%Y %H:%M') if signo_actual else '',
                    'temperatura': signo_actual.temperatura if signo_actual else None,
                    'presion_arterial': signo_actual.presion_arterial if signo_actual else None,
                    'frecuencia_cardiaca': signo_actual.frecuencia_cardiaca if signo_actual else None,
                    'frecuencia_respiratoria': signo_actual.frecuencia_respiratoria if signo_actual else None,
                    'saturacion_oxigeno': signo_actual.saturacion_oxigeno if signo_actual else None,
                    'observaciones': (signo_actual.observaciones or '') if signo_actual else '',
                } if signo_actual else None,
                'tratamientos': (tratamientos_pendientes.get(hospitalizacion.paciente_id, [])
                                 if hosp_principal.get(hospitalizacion.paciente_id)
                                 and hosp_principal[hospitalizacion.paciente_id].id == hospitalizacion.id
                                 else []),
            })

            if puntaje is None:
                item['nivel'] = 'Nivel_sin_datos'
                item['color'] = '#9ca3af'
                item['estado_texto'] = 'Sin datos de signos'
                kpis['sin_datos'] += 1
            elif nivel == 'Rojo':
                item.update({'nivel': 'Rojo', 'color': NIVEL_COLOR['Rojo'], 'estado_texto': 'Crítico'})
                kpis['alertas_rojas'] += 1
            elif nivel == 'Amarillo':
                item.update({'nivel': 'Amarillo', 'color': NIVEL_COLOR['Amarillo'], 'estado_texto': 'Requiere atención'})
                kpis['alertas_amarillas'] += 1
            else:
                item.update({'nivel': 'Verde', 'color': NIVEL_COLOR['Verde'], 'estado_texto': 'Estable'})

            sumas_ingreso = db.session.query(db.func.coalesce(db.func.sum(BalanceHidrico.cantidad_ml), 0.0)) \
                .filter(BalanceHidrico.hospitalizacion_id == hospitalizacion.id,
                        BalanceHidrico.tipo == 'Ingreso').scalar() or 0.0
            sumas_egreso = db.session.query(db.func.coalesce(db.func.sum(BalanceHidrico.cantidad_ml), 0.0)) \
                .filter(BalanceHidrico.hospitalizacion_id == hospitalizacion.id,
                        BalanceHidrico.tipo == 'Egreso').scalar() or 0.0
            item['balance'] = {'ingresos_ml': round(float(sumas_ingreso), 1),
                               'egresos_ml': round(float(sumas_egreso), 1),
                               'neto_ml': round(float(sumas_ingreso) - float(sumas_egreso), 1)}

        if item['ocupada']:
            kpis['ocupadas'] += 1
        else:
            kpis['disponibles'] += 1

        piso_clave = item['piso']
        piso_grupo = pisos_payload.setdefault(piso_clave, {'piso': piso_clave, 'habitaciones': []})
        habitacion_clave = item['habitacion']
        habitacion_grupo = next((h for h in piso_grupo['habitaciones']
                                 if h['habitacion'] == habitacion_clave), None)
        if habitacion_grupo is None:
            habitacion_grupo = {'habitacion': habitacion_clave, 'camas': []}
            piso_grupo['habitaciones'].append(habitacion_grupo)
        habitacion_grupo['camas'].append(item)

    pisos_lista = [{'piso': k, 'habitaciones': sorted(v['habitaciones'], key=lambda h: h['habitacion'])}
                   for k, v in pisos_payload.items()]

    # Hospitalizados sin cama asignada (no aparecen en la grilla de camas)
    sin_cama_payload = []
    for h in sin_cama:
        dias = h.dias_hospitalizado or max(
            0, (datetime.utcnow() - (h.fecha_ingreso or datetime.utcnow())).days)
        sin_cama_payload.append({
            'hospitalizacion_id': h.id,
            'paciente': _paciente_resumen(h.paciente),
            'medico': _nombre_completo(h.medico) if h.medico else '',
            'dias_estancia': dias,
            'ingreso': h.fecha_ingreso.strftime('%d/%m/%Y') if h.fecha_ingreso else '',
            'motivo': (h.sintomas_ingreso or '')[:120],
            'tratamientos': (tratamientos_pendientes.get(h.paciente_id, [])
                             if hosp_principal.get(h.paciente_id)
                             and hosp_principal[h.paciente_id].id == h.id else []),
        })
    kpis['sin_cama'] = len(sin_cama_payload)

    return jsonify({
        'ok': True,
        'actualizado': datetime.now().strftime('%d/%m/%Y %H:%M:%S'),
        'kpis': kpis,
        'pisos': pisos_lista,
        'sin_cama': sin_cama_payload,
    })


@clinico_bp.route('/api/enfermeria/signos', methods=['POST'])
@login_required
@role_required(*ROLES_PIZARRA)
def api_pizarra_registrar_signos():
    """Signos vitales rápidos desde la pizarra (modelo SignosVitales existente)."""
    fuentes = _anexo_fuente()
    try:
        hospitalizacion_id = int(fuentes.get('hospitalizacion_id') or 0)
    except (ValueError, TypeError):
        return api_resp(False, error='hospitalizacion_id inválido')
    hospitalizacion = Hospitalizacion.query.get(hospitalizacion_id)
    if not hospitalizacion:
        return api_resp(False, error='Hospitalización no encontrada')

    numericos = claves_numericas(fuentes, ['frecuencia_cardiaca', 'frecuencia_respiratoria',
                                           'temperatura', 'saturacion_oxigeno', 'glucosa',
                                           'sistolica', 'diastolica'])
    sistolica = numericos.get('sistolica')
    diastolica = numericos.get('diastolica')
    presion = (fuentes.get('presion_arterial') or '').strip()
    if not presion and sistolica is not None:
        presion = f"{int(sistolica)}/{int(diastolica) if diastolica is not None else '?'}"

    puntaje, nivel = calcular_urgencia(
        frecuencia_cardiaca=numericos.get('frecuencia_cardiaca'),
        temperatura=numericos.get('temperatura'),
        saturacion_oxigeno=numericos.get('saturacion_oxigeno'),
        sistolica=sistolica,
        escala_dolor=fuentes.get('escala_dolor') if fuentes.get('escala_dolor') not in (None, '') else None,
        glucemia=numericos.get('glucosa'),
    )
    try:
        registro = SignosVitales(
            paciente_id=hospitalizacion.paciente_id,
            hospitalizacion_id=hospitalizacion.id,
            temperatura=numericos.get('temperatura'),
            presion_arterial=presion or None,
            frecuencia_cardiaca=numericos.get('frecuencia_cardiaca'),
            frecuencia_respiratoria=numericos.get('frecuencia_respiratoria'),
            saturacion_oxigeno=numericos.get('saturacion_oxigeno'),
            observaciones=(fuentes.get('observaciones') or '').strip() or None,
            registrado_por=getattr(current_user, 'username', ''),
        )
        db.session.add(registro)
        if hospitalizacion:
            _cargo_revision_enfermeria(hospitalizacion, _enfermera_registro(fuentes), 'Signos Vitales')
        db.session.commit()
        return api_resp(True,
                        mensaje=f'Signos vitales registrados. Nivel: {nivel} (puntaje {puntaje}).',
                        nivel=nivel, color=NIVEL_COLOR.get(nivel, '#22c55e'),
                        puntaje=puntaje, id=registro.id)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(f'Error registrando signos vitales (pizarra): {exc}')
        return api_resp(False, error=f'No se pudieron registrar los signos vitales: {exc}')


@clinico_bp.route('/api/enfermeria/tratamientos/<int:tratamiento_id>/suministrar', methods=['POST'])
@login_required
@role_required(*ROLES_PIZARRA)
def api_pizarra_suministrar(tratamiento_id):
    """Marca un tratamiento del paciente hospitalizado como suministrado."""
    data = _anexo_fuente()
    tratamiento = Tratamiento.query.get_or_404(tratamiento_id)
    if tratamiento.estado != 'activo':
        return api_resp(False, error='El tratamiento seleccionado no está activo.')

    hospitalizacion_id = data.get('hospitalizacion_id')
    hospitalizacion = None
    if hospitalizacion_id:
        hospitalizacion = Hospitalizacion.query.get(int(hospitalizacion_id))
    if hospitalizacion is None:
        hospitalizacion = Hospitalizacion.query.filter_by(
            paciente_id=tratamiento.paciente_id, estado='activa').first()

    enfermera_id = data.get('enfermera_id')
    enfermera = None
    if getattr(current_user, 'rol', None) == 'enfermera' and getattr(current_user, 'enfermera_asignada', None):
        enfermera = current_user.enfermera_asignada
    elif enfermera_id:
        enfermera = Enfermera.query.get(int(enfermera_id))
    if enfermera is None:
        enfermera = Enfermera.query.first()
    if not enfermera:
        return api_resp(False, error='No hay personal de enfermería registrado en el sistema. '
                                     'Registre al menos una enfermera para suministrar tratamientos.')

    dosis = (data.get('dosis') or '').strip()
    via = (data.get('via') or '').strip()
    descripcion = (data.get('descripcion') or '').strip()
    if not dosis and not descripcion:
        return api_resp(False, error='Indique el medicamento y/o la dosis a administrar.')
    try:
        administracion = AdministracionTratamientoEnfermeria(
            paciente_id=tratamiento.paciente_id,
            hospitalizacion_id=hospitalizacion.id if hospitalizacion else None,
            tratamiento_id=tratamiento.id,
            medicamento_id=None,
            enfermera_id=enfermera.id,
            dosis=dosis or 'Según indicación',
            via_administracion=via or None,
            observaciones=descripcion or (data.get('observaciones') or '').strip() or None,
        )
        db.session.add(administracion)
        # Cargo por el medicamento suministrado (si se identifica en la dosis)
        if hospitalizacion:
            med_sum = _medicamento_en_texto(dosis or descripcion)
            if med_sum and med_sum.precio_unitario:
                _crear_cargo(
                    tratamiento.paciente_id,
                    f'Medicamento: {med_sum.nombre} - Suministro #{administracion.id}',
                    'medicamento',
                    monto_manual=med_sum.precio_unitario,
                    emergencia_id=hospitalizacion.emergencia_id)
        db.session.commit()
        return api_resp(True, mensaje=f'Suministro registrado ({_nombre_completo(tratamiento.paciente)}).',
                        id=administracion.id,
                        ultima_administracion=administracion.fecha_administracion.strftime('%d/%m/%Y %H:%M'))
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(f'Error suministrando tratamiento: {exc}')
        return api_resp(False, error=f'No se pudo registrar el suministro: {exc}')


@clinico_bp.route('/api/enfermeria/balance/<int:hospitalizacion_id>', methods=['GET', 'POST'])
@login_required
@role_required(*ROLES_PIZARRA)
def api_pizarra_balance(hospitalizacion_id):
    """Consulta y registro de hoja de balance hídrico para una hospitalización."""
    hospitalizacion = Hospitalizacion.query.get_or_404(hospitalizacion_id)
    if request.method == 'POST':
        data = _anexo_fuente()
        tipo = data.get('tipo')
        if tipo not in ('Ingreso', 'Egreso'):
            return api_resp(False, error='Tipo de registro inválido (Ingreso/Egreso).')
        prueba = claves_numericas(data, ['cantidad_ml'])
        if 'cantidad_ml' not in prueba or prueba['cantidad_ml'] <= 0:
            return api_resp(False, error='Cantidad (mL) inválida.')
        enfermera = None
        if getattr(current_user, 'rol', None) == 'enfermera' and getattr(current_user, 'enfermera_asignada', None):
            enfermera = current_user.enfermera_asignada
        if enfermera is None:
            enfermera = Enfermera.query.first()
        try:
            registro = BalanceHidrico(
                hospitalizacion_id=hospitalizacion.id,
                enfermera_id=enfermera.id if enfermera else None,
                tipo=tipo,
                descripcion=(data.get('descripcion') or '').strip() or None,
                cantidad_ml=prueba['cantidad_ml'],
            )
            db.session.add(registro)
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            return api_resp(False, error=f'No se pudo registrar el balance: {exc}')

    registros = (BalanceHidrico.query.filter_by(hospitalizacion_id=hospitalizacion.id)
                 .order_by(BalanceHidrico.fecha_registro.desc()).all())
    ingresos = sum(r.cantidad_ml for r in registros if r.tipo == 'Ingreso')
    egresos = sum(r.cantidad_ml for r in registros if r.tipo == 'Egreso')
    return api_resp(True,
                    paciente=_nombre_completo(hospitalizacion.paciente),
                    registros=[{
                        'id': r.id,
                        'tipo': r.tipo,
                        'descripcion': r.descripcion or '',
                        'cantidad_ml': round(float(r.cantidad_ml), 1),
                        'fecha': r.fecha_registro.strftime('%d/%m/%Y %H:%M'),
                    } for r in registros[:20]],
                    ingresos_ml=round(float(ingresos), 1),
                    egresos_ml=round(float(egresos), 1),
                    neto_ml=round(float(ingresos - egresos), 1))


def _cargo_revision_enfermeria(hospitalizacion, enfermera, tipo):
    """Cargo por cada revisión de enfermería registrada (signos, evaluación,
    curación). Se marca como honorario de la enfermera para el pago de
    profesionales."""
    concepto = f'Revisión de Enfermería - {tipo} - Hosp #{hospitalizacion.id}'
    _crear_cargo(
        hospitalizacion.paciente_id,
        concepto,
        'enfermeria',
        emergencia_id=hospitalizacion.emergencia_id,
        honorario_tipo='enfermera' if enfermera else None,
        honorario_profesional_id=enfermera.id if enfermera else None)


def _medicamento_en_texto(texto):
    """Identifica el medicamento cuyo nombre aparece en el texto (ej. la dosis
    prellenada del suministro). Devuelve el Medicamento o None."""
    if not texto:
        return None
    t = texto.casefold()
    for m in sorted(Medicamento.query.all(), key=lambda x: -len(x.nombre or '')):
        nombre = (m.nombre or '').strip()
        if nombre and nombre.casefold() in t:
            return m
    return None


def _enfermera_registro(data=None):
    """Resuelve la enfermera que registra: la logueada, la enviada o la primera."""
    enfermera = None
    if data and data.get('enfermera_id'):
        try:
            enfermera = Enfermera.query.get(int(data['enfermera_id']))
        except (TypeError, ValueError):
            enfermera = None
    if getattr(current_user, 'rol', None) == 'enfermera' and getattr(current_user, 'enfermera_asignada', None):
        enfermera = current_user.enfermera_asignada
    if enfermera is None:
        enfermera = Enfermera.query.first()
    return enfermera


@clinico_bp.route('/api/enfermeria/evaluacion/<int:hosp_id>', methods=['GET', 'POST'])
@login_required
@role_required(*ROLES_PIZARRA)
def api_pizarra_evaluacion(hosp_id):
    """Evaluación periódica de enfermería desde la pizarra (GET lista / POST crea)."""
    hospitalizacion = Hospitalizacion.query.get_or_404(hosp_id)
    if request.method == 'POST':
        data = _anexo_fuente()
        enfermera = _enfermera_registro(data)
        if not enfermera:
            return api_resp(False, error='No hay personal de enfermería registrado.')
        try:
            dolor = claves_numericas(data, ['nivel_dolor']).get('nivel_dolor')
            evaluacion = EvaluacionEnfermeria(
                paciente_id=hospitalizacion.paciente_id,
                hospitalizacion_id=hospitalizacion.id,
                enfermera_id=enfermera.id,
                nivel_conciencia=(data.get('nivel_conciencia') or '').strip() or None,
                nivel_dolor=int(dolor) if dolor is not None else None,
                estado_piel=(data.get('estado_piel') or '').strip() or None,
                estado_mucosas=(data.get('estado_mucosas') or '').strip() or None,
                estado_respiratorio=(data.get('estado_respiratorio') or '').strip() or None,
                estado_cardiovascular=(data.get('estado_cardiovascular') or '').strip() or None,
                estado_gastrointestinal=(data.get('estado_gastrointestinal') or '').strip() or None,
                estado_genitourinario=(data.get('estado_genitourinario') or '').strip() or None,
                estado_musculoesqueletico=(data.get('estado_musculoesqueletico') or '').strip() or None,
                observaciones=(data.get('observaciones') or '').strip() or None,
            )
            db.session.add(evaluacion)
            _cargo_revision_enfermeria(hospitalizacion, enfermera, 'Evaluación')
            db.session.commit()
            return api_resp(True, mensaje='Evaluación registrada.', id=evaluacion.id)
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error(f'Error registrando evaluación: {exc}')
            return api_resp(False, error=f'No se pudo registrar la evaluación: {exc}')

    evaluaciones = (EvaluacionEnfermeria.query
                    .filter_by(hospitalizacion_id=hospitalizacion.id)
                    .order_by(EvaluacionEnfermeria.fecha_evaluacion.desc()).limit(10).all())
    return api_resp(True, paciente=_nombre_completo(hospitalizacion.paciente),
                    registros=[{
                        'id': e.id,
                        'fecha': e.fecha_evaluacion.strftime('%d/%m/%Y %H:%M'),
                        'conciencia': e.nivel_conciencia or '',
                        'dolor': e.nivel_dolor,
                        'observaciones': (e.observaciones or '')[:80],
                    } for e in evaluaciones])


@clinico_bp.route('/api/enfermeria/curacion/<int:hosp_id>', methods=['GET', 'POST'])
@login_required
@role_required(*ROLES_PIZARRA)
def api_pizarra_curacion(hosp_id):
    """Registro de curación desde la pizarra (GET lista / POST crea)."""
    hospitalizacion = Hospitalizacion.query.get_or_404(hosp_id)
    if request.method == 'POST':
        data = _anexo_fuente()
        enfermera = _enfermera_registro(data)
        if not enfermera:
            return api_resp(False, error='No hay personal de enfermería registrado.')
        try:
            dolor = claves_numericas(data, ['dolor_procedimiento']).get('dolor_procedimiento')
            curacion = RegistroCuracionEnfermeria(
                paciente_id=hospitalizacion.paciente_id,
                hospitalizacion_id=hospitalizacion.id,
                enfermera_id=enfermera.id,
                localizacion_herida=(data.get('localizacion_herida') or '').strip() or None,
                tipo_herida=(data.get('tipo_herida') or '').strip() or None,
                estado_herida=(data.get('estado_herida') or '').strip() or None,
                tamano_herida=(data.get('tamano_herida') or '').strip() or None,
                tipo_curacion=(data.get('tipo_curacion') or '').strip() or None,
                materiales_usados=(data.get('materiales_usados') or '').strip() or None,
                dolor_procedimiento=int(dolor) if dolor is not None else None,
                observaciones=(data.get('observaciones') or '').strip() or None,
            )
            db.session.add(curacion)
            _cargo_revision_enfermeria(hospitalizacion, enfermera, 'Curación')
            db.session.commit()
            return api_resp(True, mensaje='Curación registrada.', id=curacion.id)
        except Exception as exc:
            db.session.rollback()
            current_app.logger.error(f'Error registrando curación: {exc}')
            return api_resp(False, error=f'No se pudo registrar la curación: {exc}')

    curaciones = (RegistroCuracionEnfermeria.query
                  .filter_by(hospitalizacion_id=hospitalizacion.id)
                  .order_by(RegistroCuracionEnfermeria.fecha_curacion.desc()).limit(10).all())
    return api_resp(True, paciente=_nombre_completo(hospitalizacion.paciente),
                    registros=[{
                        'id': c.id,
                        'fecha': c.fecha_curacion.strftime('%d/%m/%Y %H:%M'),
                        'localizacion': c.localizacion_herida or '',
                        'tipo_herida': c.tipo_herida or '',
                        'estado_herida': c.estado_herida or '',
                        'observaciones': (c.observaciones or '')[:80],
                    } for c in curaciones])
