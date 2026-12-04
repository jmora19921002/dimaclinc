"""
routes/habitaciones.py
======================
Blueprint de GESTION DE HABITACIONES Y CAMAS para Dima Clinic.

- CRUD de habitaciones (numero, piso, tipo, estado)
- Camas asociadas a habitaciones (codigo/nombre de cama, estado)
- Estados sincronizados con el campo legacy `Cama.ocupada`

Se registra al final de app.py (despues de crear Habitacion/Cama):
    from routes.habitaciones import habitaciones_bp, asegurar_esquema_habitaciones
    app.register_blueprint(habitaciones_bp)

DDL de referencia para MySQL 8: sql/bancos_habitaciones.sql
"""
from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from sqlalchemy import inspect as sa_inspect, func as sa_func, text as sa_text

from app import db, role_required, Habitacion, Cama, Hospitalizacion

habitaciones_bp = Blueprint('habitaciones', __name__)

ROLES_HABITACIONES = ('administrador', 'administracion', 'enfermera', 'medico',
                      'admision', 'recepcion')
ROLES_HAB_ADMIN = ('administrador', 'administracion', 'enfermera')

TIPOS_HABITACION = ('General', 'Privada', 'UCI', 'Emergencia')
ESTADOS_HABITACION = ('Disponible', 'Ocupada', 'Mantenimiento', 'Limpieza')
ESTADOS_CAMA = ('Disponible', 'Ocupada', 'Mantenimiento', 'Limpieza')


def _id_usuario_actual():
    return getattr(current_user, 'id', None)


def _estado_efectivo_cama(cama):
    """Estado visible de la cama cuando la BD legacy no tiene estado_cama."""
    return cama.estado_cama or ('Ocupada' if cama.ocupada else 'Disponible')


def _cambiar_estado_cama(cama, nuevo_estado):
    """Cambia el estado de una cama sincronizando el flag legacy `ocupada`."""
    nuevo_estado = nuevo_estado if nuevo_estado in ESTADOS_CAMA else 'Disponible'
    if nuevo_estado != 'Ocupada':
        activa = Hospitalizacion.query.filter_by(cama_id=cama.id, estado='activa').first()
        if activa:
            return False, (f'La cama {cama.numero or cama.codigo_cama} tiene una '
                           f'hospitalización activa; no puede liberarse.')
    cama.estado_cama = nuevo_estado
    cama.ocupada = (nuevo_estado == 'Ocupada')
    return True, None


def _habitacion_esta_ocupada(habitacion):
    return any(_estado_efectivo_cama(c) == 'Ocupada' for c in habitacion.camas)


def asegurar_esquema_habitaciones():
    """
    Backfill idempotente para bases legacy:
      - agrupa camas antiguas por (piso, habitacion) y crea habitaciones
      - asigna habitacion_id, codigo_cama y estado_cama iniciales
    """
    existen_cols = {c['name'] for c in sa_inspect(db.engine).get_columns('cama')}
    cols_faltantes = ['habitacion_id', 'codigo_cama', 'estado_cama']
    faltan = [c for c in cols_faltantes if c not in existen_cols]
    if faltan:
        with db.engine.begin() as conexion:
            dialect = db.engine.dialect.name
            for col in faltan:
                if col == 'habitacion_id':
                    ddl = ("ALTER TABLE cama ADD COLUMN habitacion_id INT NULL"
                           if dialect == 'mysql' else
                           "ALTER TABLE cama ADD COLUMN habitacion_id INTEGER REFERENCES habitaciones (id)")
                elif col == 'codigo_cama':
                    ddl = ("ALTER TABLE cama ADD COLUMN codigo_cama VARCHAR(20) NULL"
                           if dialect == 'mysql' else
                           "ALTER TABLE cama ADD COLUMN codigo_cama VARCHAR(20)")
                else:
                    ddl = ("ALTER TABLE cama ADD COLUMN estado_cama VARCHAR(20) NULL"
                           if dialect == 'mysql' else
                           "ALTER TABLE cama ADD COLUMN estado_cama VARCHAR(20)")
                try:
                    conexion.execute(sa_text(ddl))
                except Exception:
                    pass  # la columna pudo aparecer por otro proceso (idempotente)

    huerfanas = Cama.query.filter(Cama.habitacion_id.is_(None)).all() or []
    for cama in huerfanas:
        piso = (cama.piso or 'Planta Baja').strip() or 'Planta Baja'
        numero_hab = (cama.habitacion or 'S/N').strip() or 'S/N'
        habitacion = Habitacion.query.filter_by(numero=numero_hab, piso=piso).first()
        if not habitacion:
            habitacion = Habitacion(numero=numero_hab, piso=piso,
                                    tipo=(cama.tipo or 'General'), estado='Disponible')
            db.session.add(habitacion)
            db.session.flush()
        if not cama.codigo_cama:
            existentes = Cama.query.filter(Cama.habitacion_id == habitacion.id,
                                           Cama.id != cama.id).count()
            cama.codigo_cama = f'{habitacion.numero}-{existentes + 1}'
        cama.habitacion_id = habitacion.id
        if not cama.codigo_cama:
            existentes = Cama.query.filter_by(habitacion_id=habitacion.id).count()
            cama.codigo_cama = f'{habitacion.numero}-{existentes + 1}'
        if not cama.estado_cama:
            cama.estado_cama = 'Ocupada' if cama.ocupada else 'Disponible'
    if huerfanas:
        db.session.commit()


# ---------------------------------------------------------------------------
# PANTALLA PRINCIPAL
# ---------------------------------------------------------------------------
@habitaciones_bp.route('/habitaciones')
@login_required
@role_required(*ROLES_HABITACIONES)
def habitaciones_gestion():
    habitaciones = (Habitacion.query
                    .order_by(Habitacion.piso.asc(), Habitacion.numero.asc()).all())
    total_camas = Cama.query.count()
    camas_ocupadas = sum(1 for h in habitaciones for c in h.camas
                         if _estado_efectivo_cama(c) == 'Ocupada')
    por_piso = {}
    for habitacion in habitaciones:
        por_piso.setdefault(habitacion.piso or 'Sin piso', []).append(habitacion)
    return render_template('habitaciones/gestion.html',
                           por_piso=por_piso,
                           pisos=sorted(por_piso.keys()),
                           tipos=TIPOS_HABITACION,
                           estados=ESTADOS_HABITACION,
                           total_camas=total_camas,
                           camas_ocupadas=camas_ocupadas)


@habitaciones_bp.route('/habitaciones', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def habitacion_crear():
    numero = (request.form.get('numero') or '').strip()
    piso = (request.form.get('piso') or '').strip() or None
    tipo = request.form.get('tipo') if request.form.get('tipo') in TIPOS_HABITACION else 'General'
    if not numero:
        flash('El número de habitación es obligatorio.', 'danger')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    if Habitacion.query.filter_by(numero=numero, piso=piso).first():
        flash('Ya existe una habitación con ese número en ese piso.', 'warning')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    db.session.add(Habitacion(
        numero=numero, piso=piso, tipo=tipo,
        observaciones=(request.form.get('observaciones') or '').strip() or None))
    db.session.commit()
    flash(f'Habitación {numero} registrada.', 'success')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/habitaciones/<int:id>/editar', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def habitacion_editar(id):
    habitacion = Habitacion.query.get_or_404(id)
    numero = (request.form.get('numero') or '').strip()
    if not numero:
        flash('El número de habitación es obligatorio.', 'danger')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    numero_anterior = habitacion.numero
    habitacion.numero = numero
    habitacion.piso = (request.form.get('piso') or '').strip() or None
    if request.form.get('tipo') in TIPOS_HABITACION:
        habitacion.tipo = request.form.get('tipo')
    habitacion.observaciones = (request.form.get('observaciones') or '').strip() or None
    try:
        db.session.commit()
        # Renombrar los códigos de las camas si cambió el número de la habitación
        if numero_anterior and numero_anterior != numero:
            for c in Cama.query.filter_by(habitacion_id=habitacion.id):
                if c.codigo_cama and c.codigo_cama.startswith(f'{numero_anterior}-'):
                    c.codigo_cama = f'{numero}{c.codigo_cama[len(numero_anterior):]}'
            db.session.commit()
        flash('Habitación actualizada.', 'success')
    except Exception as exc:
        db.session.rollback()
        flash(f'No se pudo actualizar (¿número/piso duplicado?): {exc}', 'danger')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/habitaciones/<int:id>/estado', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def habitacion_estado(id):
    habitacion = Habitacion.query.get_or_404(id)
    nuevo = request.form.get('estado')
    if nuevo not in ESTADOS_HABITACION:
        flash('Estado inválido.', 'danger')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    if nuevo != 'Ocupada' and _habitacion_esta_ocupada(habitacion):
        flash('La habitación tiene camas con pacientes; libere las camas primero.', 'warning')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    habitacion.estado = nuevo
    db.session.commit()
    flash(f'Habitación {habitacion.numero} ahora está {nuevo}.', 'success')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/habitaciones/<int:id>/eliminar', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def habitacion_eliminar(id):
    habitacion = Habitacion.query.get_or_404(id)
    if _habitacion_esta_ocupada(habitacion):
        flash('No se puede eliminar: hay camas ocupadas en la habitación.', 'danger')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    for cama in list(habitacion.camas):
        cama.habitacion_id = None
    db.session.delete(habitacion)
    db.session.commit()
    flash(f'Habitación {habitacion.numero} eliminada.', 'success')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/habitaciones/<int:id>/camas', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def cama_crear(id):
    habitacion = Habitacion.query.get_or_404(id)
    codigo = (request.form.get('codigo_cama') or '').strip()
    if not codigo:
        existentes = sum(1 for c in Cama.query.filter_by(habitacion_id=habitacion.id).all())
        codigo = f'{habitacion.numero}-{existentes + 1}'
    if Cama.query.filter_by(codigo_cama=codigo).first():
        flash('Ya existe una cama con ese código.', 'warning')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    numero_legacy = (request.form.get('numero_legacy') or '').strip() or None
    if numero_legacy and Cama.query.filter_by(numero=numero_legacy).first():
        numero_legacy = None
    if not numero_legacy:
        base = datetime.now().strftime('%y%m%d%H%M%S')
        numero_legacy = f'C{base}'
        contador = 0
        while Cama.query.filter_by(numero=numero_legacy).first():
            contador += 1
            numero_legacy = f'C{base}{contador}'
    cama = Cama(numero=numero_legacy or f'C{datetime.now().strftime("%y%m%d%H%M%S")}',
                piso=habitacion.piso, habitacion=habitacion.numero,
                tipo=habitacion.tipo, ocupada=False,
                habitacion_id=habitacion.id, codigo_cama=codigo,
                estado_cama='Disponible',
                observaciones=(request.form.get('observaciones') or '').strip() or None)
    db.session.add(cama)
    db.session.commit()
    flash(f'Cama {codigo} agregada a la habitación {habitacion.numero}.', 'success')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/habitaciones/camas/<int:id>/estado', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def cama_estado(id):
    cama = Cama.query.get_or_404(id)
    ok, mensaje = _cambiar_estado_cama(cama, request.form.get('estado'))
    if ok:
        db.session.commit()
        flash(f'Cama {cama.codigo_cama or cama.numero} actualizada.', 'success')
    else:
        db.session.rollback()
        flash(mensaje, 'warning')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/habitaciones/camas/<int:id>/eliminar', methods=['POST'])
@login_required
@role_required(*ROLES_HAB_ADMIN)
def cama_eliminar(id):
    cama = Cama.query.get_or_404(id)
    if cama.ocupada or _estado_efectivo_cama(cama) == 'Ocupada':
        flash('No se puede eliminar una cama ocupada.', 'danger')
        return redirect(url_for('habitaciones.habitaciones_gestion'))
    db.session.delete(cama)
    db.session.commit()
    flash('Cama eliminada.', 'success')
    return redirect(url_for('habitaciones.habitaciones_gestion'))


@habitaciones_bp.route('/api/habitaciones/mapa')
@login_required
@role_required(*ROLES_HABITACIONES)
def api_mapa_habitaciones():
    """Mapa de camas por habitación para la pizarra y pantallas AJAX."""
    payload = []
    for habitacion in Habitacion.query.order_by(Habitacion.piso, Habitacion.numero):
        camas = []
        for cama in habitacion.camas:
            camas.append({
                'id': cama.id,
                'codigo': cama.codigo_cama or cama.numero,
                'estado': _estado_efectivo_cama(cama),
                'paciente_id': cama.paciente_id,
            })
        payload.append({
            'id': habitacion.id,
            'numero': habitacion.numero,
            'piso': habitacion.piso,
            'tipo': habitacion.tipo,
            'estado': habitacion.estado,
            'camas': camas,
        })
    return jsonify({'ok': True, 'habitaciones': payload})
