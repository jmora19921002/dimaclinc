"""
Módulo Fiscal (routes/fiscal.py)
=================================
Postgres 18 / SQLite dual.sealed por diseño (SQLAlchemy), normativo Venezuela:
  * Tasa de cambio de referencia BCV (tasas_cambio)
  * Multipago + IGTF automático 3% sobre divisas en efectivo (factura_pagos)
  * Series de facturación por usuario (series_facturacion)
  * Parámetros de facturación electrónica (configuracion_fiscal)

Nota: ticket accounting engine lives in routes/financiero.py (reusado);
IGTF gets its own PGC (2.1.02.02) + caja movements.
"""
from datetime import date, datetime

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, url_for)
from flask_login import current_user, login_required
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import text as sa_text

from app import db, role_required
from routes.financiero import (Caja, CuentaBancaria, CuentaContable,
                               financiar_pago_cobro, registrar_movimiento_caja,
                               _cuenta_contable, _crear_asiento)

fiscal_bp = Blueprint('fiscal', __name__)

ROLES_FISCAL = ('administrador', 'administracion', 'contador', 'gerente')
MONEDA_BASE = 'USD'       # facturas se emiten en USD
MONEDA_LOCAL = 'VES'      # Bolívares


# ---------------------------------------------------------------------------
# Modelos SQLAlchemy (PG 18: SERIAL, NUMERIC, TSTZ; SQLite: compatibles)
# ---------------------------------------------------------------------------
class TasaCambio(db.Model):
    __tablename__ = 'tasas_cambio'
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    moneda_origen = db.Column(db.String(10), nullable=False, default='USD')
    moneda_destino = db.Column(db.String(10), nullable=False, default='VES')
    tasa = db.Column(db.Numeric(18, 4), nullable=False)
    es_actual = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))

    __table_args__ = (db.UniqueConstraint('fecha', 'moneda_origen', 'moneda_destino',
                                          name='uq_tasas_fecha_par'),)

    def a_dict(self):
        return {
            'id': self.id, 'fecha': self.fecha.strftime('%d/%m/%Y'),
            'iso': self.fecha.isoformat(),
            'moneda_origen': self.moneda_origen, 'moneda_destino': self.moneda_destino,
            'tasa': float(self.tasa), 'es_actual': self.es_actual,
        }


class FacturaPago(db.Model):
    __tablename__ = 'factura_pagos'
    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=False)
    metodo_pago = db.Column(db.String(50), nullable=False)
    moneda = db.Column(db.String(10), nullable=False, default='USD')
    monto_moneda = db.Column(db.Numeric(18, 2), nullable=False)
    tasa_cambio = db.Column(db.Numeric(18, 4), nullable=True)
    monto_equivalente_ves = db.Column(db.Numeric(18, 2), default=0)
    monto_equivalente_usd = db.Column(db.Numeric(18, 2), default=0)
    aplica_igtf = db.Column(db.Boolean, nullable=False, default=False)
    monto_igtf_moneda = db.Column(db.Numeric(18, 2), default=0)
    monto_igtf_usd = db.Column(db.Numeric(18, 2), default=0)
    referencia = db.Column(db.String(100))
    banco_origen = db.Column(db.String(100))
    # Datos adicionales del instrumento de pago (transferencia / pago móvil)
    numero_operacion = db.Column(db.String(50))   # N° referencia/operación bancaria
    telefono = db.Column(db.String(30))            # teléfono del pagador (pago móvil)
    cedula = db.Column(db.String(20))              # cédula/RIF del pagador (pago móvil)
    caja_id = db.Column(db.Integer, db.ForeignKey('cajas.id'))
    cuenta_bancaria_id = db.Column(db.Integer, db.ForeignKey('cuentas_bancarias.id'))
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))

    factura = db.relationship('Factura', backref='pagos_detalle')

    def a_dict(self):
        return {
            'id': self.id, 'metodo_pago': self.metodo_pago, 'moneda': self.moneda,
            'monto_moneda': float(self.monto_moneda or 0),
            'tasa_cambio': float(self.tasa_cambio or 0),
            'equivalente_ves': float(self.monto_equivalente_ves or 0),
            'equivalente_usd': float(self.monto_equivalente_usd or 0),
            'aplica_igtf': bool(self.aplica_igtf),
            'igtf_moneda': float(self.monto_igtf_moneda or 0),
            'igtf_usd': float(self.monto_igtf_usd or 0),
            'referencia': self.referencia, 'banco_origen': self.banco_origen,
        }


class SerieFacturacion(db.Model):
    __tablename__ = 'series_facturacion'
    id = db.Column(db.Integer, primary_key=True)
    prefijo_serie = db.Column(db.String(20), unique=True, nullable=False)
    numero_actual = db.Column(db.Integer, nullable=False, default=1)
    usuario_asignado_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    activo = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

    usuario_asignado = db.relationship('Usuario', backref='series_facturacion')

    def siguiente(self):
        """Devuelve (numero, control) y avanza el consecutivo."""
        numero = int(self.numero_actual or 1)
        self.numero_actual = numero + 1
        numero_factura = f'{self.prefijo_serie}-{numero:08d}'
        numero_control = f'{self.prefijo_serie}{numero:06d}'
        return numero_factura, numero_control

    def a_dict(self):
        return {
            'id': self.id, 'prefijo': self.prefijo_serie,
            'numero_actual': self.numero_actual, 'activo': self.activo,
            'usuario': (self.usuario_asignado.username
                        if self.usuario_asignado else None),
        }


class ConfiguracionFiscal(db.Model):
    __tablename__ = 'configuracion_fiscal'
    id = db.Column(db.Integer, primary_key=True)
    tasa_igtf = db.Column(db.Numeric(6, 4), nullable=False, default=0.03)
    metodos_igtf = db.Column(db.String(255), nullable=False, default='Efectivo USD')
    habilitar_facturacion_electronica = db.Column(db.Boolean, nullable=False, default=False)
    proveedor_facturacion_electronica = db.Column(db.String(100))
    token_api_facturacion = db.Column(db.Text)
    url_endpoint_facturacion = db.Column(db.String(255))
    ambiente_facturacion = db.Column(db.String(20), nullable=False, default='sandbox')
    created_at = db.Column(db.DateTime(timezone=True), default=datetime.utcnow)

    @classmethod
    def unica(cls):
        cfg = cls.query.first()
        if not cfg:
            cfg = cls()
            db.session.add(cfg)
            db.session.commit()
        return cfg

    def metodos_igtf_lista(self):
        return [m.strip() for m in (self.metodos_igtf or '').split(',') if m.strip()]

    def a_dict(self, ocultar_token=True):
        return {
            'tasa_igtf': float(self.tasa_igtf or 0.03),
            'metodos_igtf': self.metodos_igtf,
            'habilitar_fe': self.habilitar_facturacion_electronica,
            'proveedor_fe': self.proveedor_facturacion_electronica,
            'token_api': None if ocultar_token else (self.token_api_facturacion or ''),
            'url_endpoint': self.url_endpoint_facturacion,
            'ambiente': self.ambiente_facturacion,
        }


# ---------------------------------------------------------------------------
# Catálogo de métodos de pago (multipago)
# ---------------------------------------------------------------------------
METODOS_PAGO = {
    'Efectivo USD':   {'moneda': 'USD', 'destino': 'caja',  'legacy': 'divisas'},
    'Efectivo VES':   {'moneda': 'VES', 'destino': 'caja',  'legacy': 'efectivo'},
    'Efectivo':       {'moneda': 'USD', 'destino': 'caja',  'legacy': 'divisas'},
    'Zelle':          {'moneda': 'USD', 'destino': 'banco', 'legacy': 'transferencia'},
    'Transferencia':  {'moneda': 'VES', 'destino': 'banco', 'legacy': 'transferencia'},
    'Punto de Venta': {'moneda': 'VES', 'destino': 'banco', 'legacy': 'tarjeta'},
    'Pago Móvil':     {'moneda': 'VES', 'destino': 'banco', 'legacy': 'pago_movil'},
    'Cripto':         {'moneda': 'USD', 'destino': 'banco', 'legacy': 'transferencia'},
    'Seguro médico':  {'moneda': 'USD', 'destino': None,    'legacy': 'seguro'},
}

COD_IGTF_POR_PAGAR = '2.1.02.02'
COD_CAJA_USD = '1.1.01.02'


def _f(v, defecto=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return defecto


def _r2(monto):
    return round(_f(monto), 2)


# ---------------------------------------------------------------------------
# Tasa de cambio BCV
# ---------------------------------------------------------------------------
def tasa_vigente(origen='USD', destino='VES'):
    return (TasaCambio.query
            .filter_by(moneda_origen=origen, moneda_destino=destino)
            .order_by(TasaCambio.fecha.desc(), TasaCambio.id.desc())
            .first())


def convertir_a_usd(monto, moneda, tasa):
    """Monto equivalente en USD. tasa = unidades por 1 USD (Bs/USD)."""
    monto = _f(monto)
    if moneda == 'USD':
        return monto, (monto * _f(tasa, 0)) if tasa else 0.0
    if moneda == 'VES':
        if not tasa or _f(tasa) <= 0:
            raise ValueError('No hay tasa de cambio BCV vigente para convertir Bs a USD.')
        return monto / _f(tasa), monto
    return monto, 0.0


# ---------------------------------------------------------------------------
# Numeración con series de facturación
# ---------------------------------------------------------------------------
def _ctx_serie():
    """Serie activada para el usuario actual (o la primera activa)."""
    sid = getattr(current_user, 'id', None)
    if sid:
        serie = (SerieFacturacion.query
                 .filter_by(activo=True, usuario_asignado_id=sid).first())
        if serie:
            return serie
    return SerieFacturacion.query.filter_by(activo=True).first()


def siguiente_numeracion():
    """Devuelve (numero_factura, numero_control). Sin serie activa, FAC-00001."""
    serie = _ctx_serie()
    if serie:
        return serie.siguiente()
    return _legado_numero(), ''


def _legado_numero():
    from app import Factura
    ultima = Factura.query.order_by(Factura.id.desc()).first()
    if ultima:
        try:
            num = int((ultima.numero_factura or '').split('-')[1]) + 1
        except Exception:
            num = ultima.id + 1
    else:
        num = 1
    return f'FAC-{num:05d}'


# ---------------------------------------------------------------------------
# Instalación de esquema idempotente (PG 18 y SQLite)
# ---------------------------------------------------------------------------
COLUMNAS_FACTURA = [
    ('numero_control', 'VARCHAR(30)'),
    ('moneda', "VARCHAR(10) DEFAULT 'USD'"),
    ('igtf_total', 'NUMERIC(18,2) DEFAULT 0'),
    ('tasa_cambio_aplicada', 'NUMERIC(18,4)'),
    ('fe_estado', 'VARCHAR(20)'),
    ('fe_enviada_at', 'TIMESTAMP'),
    ('fe_referencia', 'VARCHAR(100)'),
    ('fe_payload', 'TEXT'),
]


COLUMNAS_CONFIG_FISCAL = [
    ('token_api_facturacion', 'TEXT'),
]

# Columnas de factura_pagos agregadas después (transferencia / pago móvil)
COLUMNAS_FACTURA_PAGOS = [
    ('numero_operacion', 'VARCHAR(50)'),
    ('telefono', 'VARCHAR(30)'),
    ('cedula', 'VARCHAR(20)'),
]


def asegurar_esquema_fiscal():
    db.create_all()
    inspector = sa_inspect(db.engine)
    try:
        columnas_facturas = {c['name'].lower() for c in inspector.get_columns('factura')}
    except Exception:
        columnas_facturas = set()
    try:
        columnas_cfg = {c['name'].lower() for c in inspector.get_columns('configuracion_fiscal')}
    except Exception:
        columnas_cfg = set()
    try:
        columnas_fp = {c['name'].lower() for c in inspector.get_columns('factura_pagos')}
    except Exception:
        columnas_fp = set()
    with db.engine.begin() as conexion:
        for nombre, tipo in COLUMNAS_FACTURA_PAGOS:
            if not columnas_fp or nombre.lower() in columnas_fp:
                continue
            try:
                conexion.execute(sa_text(f'ALTER TABLE factura_pagos ADD COLUMN {nombre} {tipo}'))
            except Exception:
                pass  # idempotente
        for nombre, tipo in COLUMNAS_FACTURA:
            if not columnas_facturas or nombre.lower() in columnas_facturas:
                continue
            try:
                conexion.execute(sa_text(f'ALTER TABLE factura ADD COLUMN {nombre} {tipo}'))
            except Exception:
                pass  # columna creada por otro proceso (idempotente)
        for nombre, tipo in COLUMNAS_CONFIG_FISCAL:
            if not columnas_cfg or nombre.lower() in columnas_cfg:
                continue
            try:
                conexion.execute(sa_text(f'ALTER TABLE configuracion_fiscal ADD COLUMN {nombre} {tipo}'))
            except Exception:
                pass  # columna creada por otro proceso (idempotente)
    cuenta = CuentaContable.query.filter_by(codigo=COD_IGTF_POR_PAGAR).first()
    if not cuenta:
        db.session.add(CuentaContable(codigo=COD_IGTF_POR_PAGAR,
                                      nombre='IGTF por Pagar (3% MICSUT)',
                                      tipo='pasivo', categoria='Impuestos',
                                      nivel=4, activa=True))
    ConfiguracionFiscal.unica()
    if not SerieFacturacion.query.first():
        db.session.add(SerieFacturacion(prefijo_serie='FAC', numero_actual=1,
                                        usuario_asignado_id=None, activo=True))
    db.session.commit()


# ---------------------------------------------------------------------------
# Núcleo de negocio: MULTIPAGO + IGTF
# ---------------------------------------------------------------------------
def _caja_para_moneda(moneda):
    # Las cajas usan 'Bs'/'USD'; el pago llega como 'VES'/'USD'
    moneda_caja = 'USD' if (moneda or '').upper() == 'USD' else 'Bs'
    return (Caja.query.filter_by(activo=True, moneda=moneda_caja).first()
            or Caja.query.filter_by(activo=True).first())


def _cuenta_para_pago(cuenta_bancaria_id=None):
    if cuenta_bancaria_id:
        cuenta = CuentaBancaria.query.filter_by(
            activo=True, id=int(cuenta_bancaria_id)).first()
        if cuenta:
            return cuenta
    return (CuentaBancaria.query.filter_by(activo=True)
            .order_by(CuentaBancaria.id.asc()).first())


def calcular_igtf(metodo_pago, monto_moneda, moneda):
    """(aplica, monto_igtf_moneda). Solo divisas en efectivo (configurable)."""
    cfg = ConfiguracionFiscal.unica()
    aplica = metodo_pago in cfg.metodos_igtf_lista()
    pct = _f(cfg.tasa_igtf, 0.03)
    igtf = _r2(_f(monto_moneda) * pct) if aplica else 0.0
    return aplica, igtf


def _registrar_igtf(factura, metodo, igtf_usd, igtf_moneda, moneda, referencia):
    """Caja recibe el IGTF; pasivo fiscal (2.1.02.02) por asiento automático."""
    caja = _caja_para_moneda('USD' if moneda == 'USD' else 'Bs')
    if not caja or igtf_moneda <= 0:
        return None
    try:
        registrar_movimiento_caja(
            caja, 'Ingreso', 'Divisas' if moneda == 'USD' else 'Efectivo',
            igtf_moneda, referencia=referencia,
            concepto=f'IGTF 3% - {metodo} factura {factura.numero_factura}',
            factura_id=factura.id)
        asiento = _crear_asiento(
            f'IGTF 3% por cobro factura {factura.numero_factura}',
            'ingreso', f'IGTF-{factura.numero_factura}', factura.id,
            [{'tipo': 'debe', 'cuenta': _cuenta_contable(COD_CAJA_USD),
              'monto': igtf_usd, 'desc': 'Cobro IGTF' if moneda == 'USD' else 'Cobro IGTF (equiv. USD)'},
             {'tipo': 'haber', 'cuenta': _cuenta_contable(COD_IGTF_POR_PAGAR),
              'monto': igtf_usd, 'desc': 'IGTF por pagar'}])
        db.session.commit()
        return asiento
    except Exception as exc:
        current_app.logger.error(f'IGTF asiento {factura.numero_factura}: {exc}')
        return None


def procesar_multipago(factura, filas, usuario_id):
    """
    filas: [{'metodo_pago','moneda','monto_moneda','tasa_cambio','referencia',
             'banco_origen','caja_id','cuenta_bancaria_id'}]
    Valida que la suma de equivalentes USD (excl. IGTF) cubra el saldo
    pendiente, aplica IGTF por fila y enruta caja/banco vía motor contable.
    """
    if factura.estado == 'anulada':
        raise ValueError('No se pueden registrar pagos en una factura anulada.')
    if not filas:
        raise ValueError('Debe agregar al menos un medio de pago.')

    tasa_bc = tasa_vigente('USD', 'VES')
    tasa_base = _f(tasa_bc.tasa) if tasa_bc else 0.0

    filas_norm, total_base_usd, total_igtf_usd = [], 0.0, 0.0
    avisos = []
    for fila in filas:
        metodo = (fila.get('metodo_pago') or '').strip()
        info = METODOS_PAGO.get(metodo)
        if not info:
            raise ValueError(f'Método de pago no válido: "{metodo}".')
        moneda = (fila.get('moneda') or info['moneda']).strip().upper()
        if moneda not in ('USD', 'VES'):
            raise ValueError(f'Moneda no válida: {moneda}.')
        monto = _f(fila.get('monto_moneda'))
        if monto <= 0:
            raise ValueError(f'El monto de "{metodo}" debe ser mayor a cero.')
        if metodo == 'Transferencia' and not (
                (fila.get('numero_operacion') or '').strip()
                and (fila.get('banco_origen') or '').strip()):
            raise ValueError('La transferencia requiere N° de operación y banco origen.')
        if metodo == 'Pago Móvil' and not (
                (fila.get('cedula') or '').strip()
                and (fila.get('telefono') or '').strip()
                and (fila.get('banco_origen') or '').strip()):
            raise ValueError('El pago móvil requiere cédula, teléfono y banco origen.')
        tasa = _f(fila.get('tasa_cambio')) or tasa_base
        if moneda == 'VES' and tasa <= 0:
            raise ValueError('No hay tasa BCV vigente para cobros en Bolívares.')
        equiv_usd, equiv_ves = convertir_a_usd(monto, moneda, tasa)
        aplica_igtf, igtf_moneda = calcular_igtf(metodo, monto, moneda)
        igtf_usd, igtf_ves = (convertir_a_usd(igtf_moneda, moneda, tasa)
                              if igtf_moneda else (0.0, 0.0))
        total_base_usd += equiv_usd
        total_igtf_usd += igtf_usd
        filas_norm.append({
            'metodo_pago': metodo, 'info': info, 'moneda': moneda,
            'monto_moneda': monto, 'tasa': tasa,
            'equiv_usd': _r2(equiv_usd), 'equiv_ves': _r2(equiv_ves),
            'aplica_igtf': aplica_igtf, 'igtf_moneda': igtf_moneda,
            'igtf_usd': _r2(igtf_usd), 'igtf_ves': _r2(igtf_ves),
            'referencia': (fila.get('referencia') or '').strip() or None,
            'banco_origen': (fila.get('banco_origen') or '').strip() or None,
            'numero_operacion': (fila.get('numero_operacion') or '').strip() or None,
            'telefono': (fila.get('telefono') or '').strip() or None,
            'cedula': (fila.get('cedula') or '').strip() or None,
            'caja_id': fila.get('caja_id'),
            'cuenta_bancaria_id': fila.get('cuenta_bancaria_id'),
        })

    saldo = float(factura.saldo_pendiente or 0)
    if total_base_usd + (0.011 if saldo > 0 else -0.011) < saldo:
        raise ValueError(
            f'Los pagos totalizan {total_base_usd:,.2f} USD y no cubren el '
            f'saldo pendiente de {saldo:,.2f} USD.')
    if saldo > 0 and total_base_usd - saldo > 0.02:
        raise ValueError(
            f'Los pagos ({total_base_usd:,.2f} USD) exceden el saldo pendiente '
            f'({saldo:,.2f} USD). Ajuste los montos para no sobrepagar la factura.')

    from app import Pago

    for fila in filas_norm:
        destino = fila['info']['destino']
        caja_id, cuenta_id = fila['caja_id'], fila['cuenta_bancaria_id']
        if destino == 'caja':
            caja = None
            if _id_valido(caja_id):
                caja = Caja.query.filter_by(activo=True, id=int(caja_id)).first()
            if not caja:
                caja = _caja_para_moneda(fila['moneda'])
            caja_id = caja.id if caja else None
        elif destino == 'banco':
            cuenta = _cuenta_para_pago(cuenta_id)
            cuenta_id = cuenta.id if cuenta else None

        detalle = FacturaPago(
            factura_id=factura.id,
            metodo_pago=fila['metodo_pago'],
            moneda=fila['moneda'],
            monto_moneda=fila['monto_moneda'],
            tasa_cambio=fila['tasa'] or None,
            monto_equivalente_ves=fila['equiv_ves'],
            monto_equivalente_usd=fila['equiv_usd'],
            aplica_igtf=fila['aplica_igtf'],
            monto_igtf_moneda=fila['igtf_moneda'],
            monto_igtf_usd=fila['igtf_usd'],
            referencia=fila['referencia'], banco_origen=fila['banco_origen'],
            numero_operacion=fila['numero_operacion'],
            telefono=fila['telefono'], cedula=fila['cedula'],
            caja_id=caja_id if (destino == 'caja' and caja_id) else None,
            cuenta_bancaria_id=cuenta_id if (destino == 'banco' and cuenta_id) else None,
            registrado_por_id=usuario_id)
        db.session.add(detalle)

        # Compatibilidad legada: un Pago por fila en USD equivalentes (base, sin IGTF)
        legado = Pago(
            factura_id=factura.id, monto=fila['equiv_usd'],
            metodo_pago=fila['info']['legacy'], referencia=fila['referencia'],
            observaciones=(f"Multipago {fila['metodo_pago']} "
                           f"({fila['moneda']} {_r2(fila['monto_moneda'])}; "
                           f"tasa {fila['tasa'] or 'n/a'})"),
            registrado_por_id=usuario_id)
        db.session.add(legado)
        db.session.flush()
        factura.monto_pagado = _r2(_f(factura.monto_pagado) + fila['equiv_usd'])
        # Motor contable (caja / banco + asiento Debe-Haber)
        try:
            _asiento, _mov = financiar_pago_cobro(
                legado, factura,
                caja_id=caja_id if destino == 'caja' else None,
                cuenta_bancaria_id=cuenta_id if destino == 'banco' else None,
                detalle=detalle)
            if destino and not (_asiento or _mov):
                avisos.append(
                    f'{fila["metodo_pago"]}: no se generó asiento/movimiento '
                    f'(revise caja abierta o cuenta bancaria).')
        except Exception as exc:
            avisos.append(f'{fila["metodo_pago"]}: error contable ({exc}).')
            current_app.logger.error(
                f'Asiento multipago {factura.numero_factura}: {exc}')

        if fila['aplica_igtf'] and fila['igtf_moneda'] > 0:
            _registrar_igtf(factura, fila['metodo_pago'], fila['igtf_usd'],
                            fila['igtf_moneda'], fila['moneda'],
                            fila['referencia'])

    # El cliente paga el neto: total ajustado menos retenciones (IVA/ISLR)
    neto = float(factura.total_ajustado or 0) - float(factura.total_retenciones or 0)
    if _f(factura.monto_pagado) >= neto - 0.011:
        factura.estado = 'pagada'
    elif _f(factura.monto_pagado) > 0:
        factura.estado = 'parcial'
    factura.moneda = MONEDA_BASE
    if not factura.tasa_cambio_aplicada and tasa_base:
        factura.tasa_cambio_aplicada = tasa_base
    factura.igtf_total = _r2(sum(_f(p.monto_igtf_usd or 0)
                                 for p in FacturaPago.query.filter_by(
                                     factura_id=factura.id).all()))
    db.session.commit()

    return {
        'factura_id': factura.id, 'pagos': len(filas_norm),
        'total_base_usd': _r2(total_base_usd), 'igtf_usd': _r2(total_igtf_usd),
        'saldo_pendiente': float(factura.saldo_pendiente),
        'estado': factura.estado,
        'avisos': avisos,
    }


def _id_valido(v):
    try:
        return int(v) > 0
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# RUTAS: tasa de cambio
# ---------------------------------------------------------------------------
@fiscal_bp.route('/configuracion/tasas-cambio', methods=['GET'])
@login_required
@role_required(*ROLES_FISCAL)
def tasas_cambio():
    cfg = ConfiguracionFiscal.unica()
    vigente = tasa_vigente()
    historial = (TasaCambio.query.order_by(TasaCambio.fecha.desc(),
                                           TasaCambio.id.desc())
                 .limit(45).all())
    return render_template('fiscal/tasas_cambio.html', vigente=vigente,
                           historial=historial, cfg_fiscal=cfg)


@fiscal_bp.route('/configuracion/tasas-cambio', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def tasas_cambio_guardar():
    try:
        tasa = _f(request.form.get('tasa'))
        if tasa <= 0:
            flash('La tasa debe ser un valor mayor a cero.', 'danger')
            return redirect(url_for('fiscal.tasas_cambio'))
        fecha = date.today()
        if request.form.get('fecha'):
            fecha = date.fromisoformat(request.form['fecha'])
        origen = (request.form.get('moneda_origen') or 'USD').upper()[:10]
        destino = (request.form.get('moneda_destino') or 'VES').upper()[:10]
        registro = (TasaCambio.query
                    .filter_by(fecha=fecha, moneda_origen=origen,
                               moneda_destino=destino).first())
        if registro:
            registro.tasa = tasa
            registro.registrado_por_id = getattr(current_user, 'id', None)
        else:
            registro = TasaCambio(fecha=fecha, moneda_origen=origen,
                                  moneda_destino=destino, tasa=tasa,
                                  es_actual=True,
                                  registrado_por_id=getattr(current_user, 'id', None))
            db.session.add(registro)
        TasaCambio.query.filter(TasaCambio.moneda_origen == origen,
                                TasaCambio.moneda_destino == destino,
                                TasaCambio.id != registro.id).update(
            {'es_actual': False}, synchronize_session=False)
        registro.es_actual = True
        db.session.commit()
        flash(f'Tasa {origen}→{destino} {tasa:,.4f} registrada para el {fecha.strftime("%d/%m/%Y")}.',
              'success')
    except Exception as exc:
        db.session.rollback()
        flash(f'Error al registrar la tasa: {exc}', 'danger')
    return redirect(url_for('fiscal.tasas_cambio'))


@fiscal_bp.route('/api/tasa-cambio/vigente')
@login_required
def api_tasa_vigente():
    origen = (request.args.get('origen') or 'USD').upper()
    destino = (request.args.get('destino') or 'VES').upper()
    vigente = tasa_vigente(origen, destino)
    if not vigente:
        return jsonify({'ok': False, 'error': f'Sin tasa {origen}→{destino} registrada.'}), 404
    data = vigente.a_dict()
    data['ok'] = True
    data.update({'moneda_origen': origen, 'moneda_destino': destino})
    resp = jsonify(data)
    resp.headers['Cache-Control'] = 'no-store'
    return resp


# ---------------------------------------------------------------------------
# RUTAS: series de facturación + facturación electrónica
# ---------------------------------------------------------------------------
@fiscal_bp.route('/configuracion/series', methods=['GET'])
@login_required
@role_required(*ROLES_FISCAL)
def series_facturacion():
    from app import Usuario
    series = SerieFacturacion.query.order_by(SerieFacturacion.prefijo_serie).all()
    usuarios = Usuario.query.order_by(Usuario.username).all()
    cfg = ConfiguracionFiscal.unica()
    return render_template('fiscal/series.html', series=series, usuarios=usuarios,
                           cfg=cfg)


@fiscal_bp.route('/configuracion/series', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def series_crear():
    prefijo = (request.form.get('prefijo_serie') or '').strip().upper()
    if not prefijo:
        flash('El prefijo de la serie es obligatorio.', 'danger')
        return redirect(url_for('fiscal.series_facturacion'))
    if SerieFacturacion.query.filter_by(prefijo_serie=prefijo).first():
        flash(f'La serie "{prefijo}" ya existe.', 'warning')
        return redirect(url_for('fiscal.series_facturacion'))
    usuario_id = request.form.get('usuario_asignado_id') or None
    if usuario_id and not str(usuario_id).isdigit():
        usuario_id = None
    serie = SerieFacturacion(
        prefijo_serie=prefijo,
        numero_actual=max(1, int(request.form.get('numero_actual') or 1)),
        usuario_asignado_id=int(usuario_id) if usuario_id else None,
        activo=bool(request.form.get('activo')))
    db.session.add(serie)
    db.session.commit()
    flash(f'Serie "{prefijo}" creada.', 'success')
    return redirect(url_for('fiscal.series_facturacion'))


@fiscal_bp.route('/configuracion/series/<int:id>/estado', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def series_estado(id):
    serie = SerieFacturacion.query.get_or_404(id)
    serie.activo = not serie.activo
    db.session.commit()
    flash(f'Serie "{serie.prefijo_serie}" '
          f'{"activada" if serie.activo else "desactivada"}.', 'info')
    return redirect(url_for('fiscal.series_facturacion'))


@fiscal_bp.route('/configuracion/series/<int:id>/asignar', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def series_asignar(id):
    serie = SerieFacturacion.query.get_or_404(id)
    usuario_id = request.form.get('usuario_asignado_id') or None
    serie.usuario_asignado_id = int(usuario_id) if (usuario_id and str(usuario_id).isdigit()) else None
    serie.numero_actual = max(1, int(request.form.get('numero_actual') or serie.numero_actual))
    db.session.commit()
    flash(f'Serie "{serie.prefijo_serie}" actualizada.', 'success')
    return redirect(url_for('fiscal.series_facturacion'))


@fiscal_bp.route('/configuracion/fiscal-electronica', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def fiscal_electronica_guardar():
    cfg = ConfiguracionFiscal.unica()
    cfg.habilitar_facturacion_electronica = bool(request.form.get('habilitar_fe'))
    cfg.proveedor_facturacion_electronica = (request.form.get('proveedor_fe') or '').strip()[:100]
    cfg.token_api_facturacion = (request.form.get('token_api') or '').strip() or None
    cfg.url_endpoint_facturacion = (request.form.get('url_endpoint') or '').strip()[:255]
    cfg.ambiente_facturacion = 'production' if request.form.get('ambiente') == 'production' else 'sandbox'
    db.session.commit()
    flash('Configuración de facturación electrónica actualizada.', 'success')
    return redirect(url_for('configuracion', _anchor='tabFE'))


@fiscal_bp.route('/configuracion/fiscal-igtf', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def fiscal_igtf_guardar():
    cfg = ConfiguracionFiscal.unica()
    tasa_igtf = _f(request.form.get('tasa_igtf'), 3.0)
    cfg.tasa_igtf = round(tasa_igtf / 100.0, 4) if tasa_igtf > 1 else round(tasa_igtf, 4)
    cfg.metodos_igtf = (request.form.get('metodos_igtf') or 'Efectivo USD').strip()[:255]
    db.session.commit()
    flash('Configuración de IGTF actualizada.', 'success')
    return redirect(url_for('configuracion', _anchor='tabIGTF'))


# ---------------------------------------------------------------------------
# RUTAS: multipago / facturación electrónica sobre facturas
# ---------------------------------------------------------------------------
@fiscal_bp.route('/facturacion/<int:id>/multipago', methods=['POST'])
@login_required
def factura_multipago(id):
    from app import Factura
    factura = Factura.query.get_or_404(id)
    data = request.get_json(silent=True) or {}
    filas = data.get('pagos') or []
    origen = data.get('origen', '')
    try:
        resumen = procesar_multipago(factura, filas, getattr(current_user, 'id', None))
    except ValueError as exc:
        return jsonify({'ok': False, 'error': str(exc)}), 400
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(f'Multipago factura {id}: {exc}')
        return jsonify({'ok': False, 'error': f'Error inesperado: {exc}'}), 500

    fe = None
    try:
        from facturacion_electronica_service import emitir_factura
        fe = emitir_factura(factura)
    except Exception as exc:
        current_app.logger.error(f'Facturación electrónica factura {id}: {exc}')
    return jsonify({'ok': True, 'resumen': resumen, 'fe': fe,
                    'mensaje_full': f'Multipago registrado; IGTF discriminado.',
                    'origen': origen})


@fiscal_bp.route('/facturacion/<int:id>/enviar-electronica', methods=['POST'])
@login_required
@role_required(*ROLES_FISCAL)
def factura_enviar_electronica(id):
    from app import Factura
    factura = Factura.query.get_or_404(id)
    try:
        from facturacion_electronica_service import emitir_factura
        resultado = emitir_factura(factura)
        flash(f"Facturación electrónica: {resultado.get('estado')}", 'success')
    except Exception as exc:
        flash(f'Error en facturación electrónica: {exc}', 'danger')
    return redirect(url_for('detalle_factura', id=factura.id))


# ---------------------------------------------------------------------------
# RUTAS API auxiliares (para el front del multipago)
# ---------------------------------------------------------------------------
@fiscal_bp.route('/api/fiscal/config')
@login_required
def api_config_fiscal():
    cfg = ConfiguracionFiscal.unica()
    tasa_bc = tasa_vigente()
    return jsonify({
        'ok': True,
        'tasa_igtf_pct': _f(cfg.tasa_igtf, 0.03) * 100,
        'metodos_igtf': cfg.metodos_igtf_lista(),
        'tasa_bcv': float(tasa_bc.tasa) if tasa_bc else None,
        'tasa_bcv_fecha': tasa_bc.fecha.isoformat() if tasa_bc else None,
    })
