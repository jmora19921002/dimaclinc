"""
routes/financiero.py
====================
Blueprint FINANCIERO para Dima Clinic:

  1. MOTOR CONTABLE AUTOMATICO  -> asientos por factura / pago / compra
  2. BANCOS Y CAJA (Venezuela)  -> /bancos, /caja, cuentas por pagar
  3. Enrutamiento automatico de pagos -> Cuenta bancaria o Caja interna

Se registra al final de app.py:
    from routes.financiero import financiero_bp, asegurar_esquema_financiero
    app.register_blueprint(financiero_bp)

Los modelos usan `db.Model` del db de app.py (portable SQLite/MySQL 8;
el DDL para MySQL 8 esta en sql/bancos_habitaciones.sql).
"""
from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import or_, inspect as sa_inspect, text as sa_text

from app import (
    db, role_required,
    Factura, Pago, RegistroCompra, Proveedor,
    AsientoContable, LineaContable, CuentaContable,
)

financiero_bp = Blueprint('financiero', __name__)

# ---------------------------------------------------------------------------
# Constantes de dominio
# ---------------------------------------------------------------------------
ROLES_FINANZAS = ('administrador', 'administracion', 'contador', 'gerente')
ROLES_TESORERIA = ('administrador', 'administracion', 'contador', 'gerente',
                   'cuentas_por_cobrar', 'cuentas_por_pagar', 'facturacion',
                   'recepcion')
ROLES_COMPRAS_FIN = ROLES_TESORERIA + ('almacen',)

TIPOS_CUENTA_BANCARIA = ('Corriente', 'Ahorro')
MONEDAS = ('Bs', 'USD')
TIPOS_MOVIMIENTO = ('Ingreso', 'Egreso')
ORIGENES = ('Pago Móvil', 'Punto de Venta', 'Transferencia', 'Efectivo',
            'Divisas', 'Interno')
ESTADOS_CUENTA_PAGAR = ('pendiente', 'parcial', 'pagada')

ORIGEN_MAP = {          # metodo_pago (form) -> origen del movimiento
    'efectivo': 'Efectivo',
    'divisas': 'Divisas',
    'tarjeta': 'Punto de Venta',
    'pos': 'Punto de Venta',
    'punto de venta': 'Punto de Venta',
    'pago_movil': 'Pago M\u00f3vil',
    'pago movil': 'Pago M\u00f3vil',
    'transferencia': 'Transferencia',
}
METODOS_CREDITO = ('credito', 'credito fiscal', 'seguro')   # -> CxC / CxP, sin tesoreria


def _norm(metodo):
    """Normaliza el metodo de pago: 'Pago M\u00f3vil' -> 'pago movil'."""
    return (metodo or '').strip().lower().replace('\u00f3', 'o')


def _origen_de(metodo):
    """Etiqueta de origen del movimiento segun el metodo de pago."""
    return ORIGEN_MAP.get(_norm(metodo), 'Interno')


def _es_credito(metodo):
    return _norm(metodo) in METODOS_CREDITO


def _id_usuario_actual():
    return getattr(current_user, 'id', None)


# ---------------------------------------------------------------------------
# Modelos SQLAlchemy
# ---------------------------------------------------------------------------
class Banco(db.Model):
    __tablename__ = 'bancos'

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(10), unique=True, nullable=False)   # 0171, 0105...
    nombre = db.Column(db.String(100), unique=True, nullable=False)  # Banesco...
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    cuentas = db.relationship('CuentaBancaria', backref='banco', lazy=True)


class CuentaBancaria(db.Model):
    __tablename__ = 'cuentas_bancarias'

    id = db.Column(db.Integer, primary_key=True)
    banco_id = db.Column(db.Integer, db.ForeignKey('bancos.id'), nullable=False)
    numero_cuenta = db.Column(db.String(25), unique=True, nullable=False)
    tipo_cuenta = db.Column(db.String(15), nullable=False, default='Corriente')
    titular = db.Column(db.String(100))
    rif = db.Column(db.String(20))
    moneda = db.Column(db.String(5), default='Bs', nullable=False)
    saldo_actual = db.Column(db.Float, default=0.0)
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    movimientos = db.relationship('MovimientoBancario', backref='cuenta_bancaria', lazy=True)

    def a_dict(self):
        return {
            'id': self.id, 'banco_id': self.banco_id, 'banco': self.banco.nombre,
            'numero_cuenta': self.numero_cuenta, 'tipo_cuenta': self.tipo_cuenta,
            'titular': self.titular, 'rif': self.rif, 'moneda': self.moneda,
            'saldo_actual': self.saldo_actual or 0.0,
        }


class Caja(db.Model):
    __tablename__ = 'cajas'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    # 'Bs' bolivares fisicos, 'USD' dolares fisicos
    moneda = db.Column(db.String(5), default='Bs', nullable=False)
    saldo_actual = db.Column(db.Float, default=0.0)
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    movimientos = db.relationship('MovimientoCaja', backref='caja', lazy=True)
    arqueos = db.relationship('ArqueoCaja', backref='caja', lazy=True)

    def a_dict(self):
        return {'id': self.id, 'nombre': self.nombre, 'moneda': self.moneda,
                'saldo_actual': self.saldo_actual or 0.0}


class MovimientoBancario(db.Model):
    __tablename__ = 'transacciones_bancarias'

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(10), nullable=False)                     # Ingreso / Egreso
    origen = db.Column(db.String(20), nullable=False, default='Transferencia')
    referencia = db.Column(db.String(100))
    concepto = db.Column(db.String(200))
    monto = db.Column(db.Float, nullable=False)
    # Moneda en que se registró el movimiento (la de la cuenta bancaria)
    moneda = db.Column(db.String(5))
    cuenta_bancaria_id = db.Column(db.Integer, db.ForeignKey('cuentas_bancarias.id'),
                                   nullable=False)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=True)
    compra_id = db.Column(db.Integer, db.ForeignKey('registro_compra.id'), nullable=True)
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))

    def a_dict(self):
        return {
            'id': self.id, 'tipo': self.tipo, 'origen': self.origen,
            'referencia': self.referencia, 'concepto': self.concepto,
            'monto': self.monto, 'moneda': self.moneda,
            'fecha': self.fecha.strftime('%d/%m/%Y %H:%M'),
            'factura_id': self.factura_id, 'compra_id': self.compra_id,
        }


class MovimientoCaja(db.Model):
    __tablename__ = 'movimientos_caja'

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(10), nullable=False)                     # Ingreso / Egreso
    origen = db.Column(db.String(20), nullable=False, default='Efectivo')
    referencia = db.Column(db.String(100))
    concepto = db.Column(db.String(200))
    monto = db.Column(db.Float, nullable=False)
    # Moneda en que se registró el movimiento (la de la caja)
    moneda = db.Column(db.String(5))
    caja_id = db.Column(db.Integer, db.ForeignKey('cajas.id'), nullable=False)
    cuenta_bancaria_id = db.Column(db.Integer, db.ForeignKey('cuentas_bancarias.id'), nullable=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('factura.id'), nullable=True)
    compra_id = db.Column(db.Integer, db.ForeignKey('registro_compra.id'), nullable=True)
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    registrado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))

    def a_dict(self):
        return {
            'id': self.id, 'tipo': self.tipo, 'origen': self.origen,
            'referencia': self.referencia, 'concepto': self.concepto,
            'monto': self.monto, 'moneda': self.moneda,
            'fecha': self.fecha.strftime('%d/%m/%Y %H:%M'),
            'factura_id': self.factura_id, 'compra_id': self.compra_id,
        }


class ArqueoCaja(db.Model):
    __tablename__ = 'arqueo_caja'

    id = db.Column(db.Integer, primary_key=True)
    caja_id = db.Column(db.Integer, db.ForeignKey('cajas.id'), nullable=False)
    fecha_arqueo = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    monto_sistema = db.Column(db.Float, nullable=False, default=0.0)
    monto_contado = db.Column(db.Float, nullable=False, default=0.0)
    diferencia = db.Column(db.Float, nullable=False, default=0.0)
    observaciones = db.Column(db.Text)
    responsable_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))


class CuentaPorPagar(db.Model):
    __tablename__ = 'cuentas_por_pagar'

    id = db.Column(db.Integer, primary_key=True)
    proveedor_id = db.Column(db.Integer, db.ForeignKey('proveedor.id'), nullable=True)
    compra_id = db.Column(db.Integer, db.ForeignKey('registro_compra.id'), nullable=True)
    documento = db.Column(db.String(50))          # numero de referencia (RC-...)
    concepto = db.Column(db.String(200), nullable=False)
    monto_total = db.Column(db.Float, nullable=False, default=0.0)
    monto_pendiente = db.Column(db.Float, nullable=False, default=0.0)
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    fecha_vencimiento = db.Column(db.Date)
    estado = db.Column(db.String(15), nullable=False, default='pendiente')
    pagado_por_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))

    proveedor = db.relationship('Proveedor', backref='cuentas_pagar')
    compra = db.relationship('RegistroCompra', backref='cuentas_pagar')


# ---------------------------------------------------------------------------
# PLAN DE CUENTAS BASE + numeracion de asientos
# ---------------------------------------------------------------------------
PLAN_BASE = [
    ('1.1.01.01', 'Caja Bol\u00edvares', 'activo', 'Tesorer\u00eda'),
    ('1.1.01.02', 'Caja Divisas (USD)', 'activo', 'Tesorer\u00eda'),
    ('1.1.03.01', 'Cuentas por Cobrar - Clientes', 'activo', 'Clientes'),
    ('1.1.03.02', 'Cuentas por Cobrar - Seguros y Empresas', 'activo', 'Clientes'),
    ('1.1.04.01', 'IVA Cr\u00e9dito Fiscal', 'activo', 'Impuestos'),
    ('1.2.01.01', 'Inventario de Medicamentos', 'activo', 'Inventario'),
    ('1.2.02.01', 'Inventario de Insumos', 'activo', 'Inventario'),
    ('2.1.01.01', 'Cuentas por Pagar - Proveedores', 'pasivo', 'Proveedores'),
    ('2.1.02.01', 'IVA Por Pagar', 'pasivo', 'Impuestos'),
    ('4.1.01.01', 'Ingresos por Servicios Cl\u00ednicos', 'ingreso', 'Ingresos'),
    ('4.1.03.01', 'Descuentos Concedidos', 'ingreso', 'Ingresos'),
    ('5.1.01.01', 'Gastos Operativos', 'egreso', 'Gastos'),
]
COD_CAJA_BS = '1.1.01.01'
COD_CAJA_USD = '1.1.01.02'
COD_CXC_CLIENTES = '1.1.03.01'
COD_CXC_SEGUROS = '1.1.03.02'
COD_IVA_CREDITO = '1.1.04.01'
COD_INV_MEDS = '1.2.01.01'
COD_INV_INSUMOS = '1.2.02.01'
COD_CXP = '2.1.01.01'
COD_IVA_POR_PAGAR = '2.1.02.01'
COD_INGRESOS = '4.1.01.01'
COD_DESCUENTOS = '4.1.03.01'
COD_GASTOS_OPER = '5.1.01.01'


def asegurar_cuentas_base():
    """Crea en el plan de cuentas las cuentas base que falten (idempotente)."""
    for codigo, nombre, tipo, categoria in PLAN_BASE:
        existe = CuentaContable.query.filter_by(codigo=codigo).first()
        if not existe:
            db.session.add(CuentaContable(codigo=codigo, nombre=nombre, tipo=tipo,
                                          categoria=categoria, nivel=4, activa=True))
    db.session.commit()


def _cuenta_contable(codigo):
    """Busca en el plan de cuentas (la crea si falta, segun PLAN_BASE)."""
    cuenta = CuentaContable.query.filter_by(codigo=codigo).first()
    if not cuenta:
        for codigo_base, nombre, tipo, categoria in PLAN_BASE:
            if codigo_base == codigo:
                cuenta = CuentaContable(codigo=codigo, nombre=nombre, tipo=tipo,
                                        categoria=categoria, nivel=4)
                db.session.add(cuenta)
                db.session.flush()
                break
    return cuenta


def _cuenta_bancaria_contable(cuenta_bancaria):
    """
    Cuenta contable propia por cuenta bancaria: codigo 1.1.02.{id:03d}
    (se crea automaticamente la primera vez que se usa).
    """
    codigo = f'1.1.02.{cuenta_bancaria.id:03d}'
    cuenta = CuentaContable.query.filter_by(codigo=codigo).first()
    if not cuenta:
        cuenta = CuentaContable(
            codigo=codigo,
            nombre=f'Banco {cuenta_bancaria.banco.nombre} ({cuenta_bancaria.numero_cuenta[-4:]})',
            tipo='activo', categoria='Bancos', nivel=4)
        db.session.add(cuenta)
        db.session.flush()
    return cuenta


def _siguiente_numero_asiento():
    year = datetime.utcnow().year
    count = AsientoContable.query.filter(
        AsientoContable.numero.like(f'AST-{year}-%')).count() + 1
    return f'AST-{year}-{count:04d}'


def _crear_asiento(descripcion, tipo, referencia, referencia_id, lineas):
    """
    lineas: lista de dicts:
        {'tipo': 'debe'|'haber', 'cuenta': CuentaContable, 'monto': float, 'desc': str}
    Valida que la partida este balanceada (tolerancia 0.05) y la deja registrada.
    """
    lineas_planas = []
    total_debe = 0.0
    total_haber = 0.0
    for linea in lineas:
        if not linea:
            continue
        monto = round(float(linea.get('monto') or 0), 2)
        if monto <= 0:
            continue
        cuenta = linea.get('cuenta')
        naturaleza = linea.get('tipo')
        if cuenta is None or naturaleza not in ('debe', 'haber'):
            continue
        if naturaleza == 'debe':
            total_debe += monto
        else:
            total_haber += monto
        lineas_planas.append({
            'cuenta_codigo': cuenta.codigo,
            'cuenta_nombre': cuenta.nombre,
            'tipo': naturaleza,
            'monto': monto,
            'descripcion': linea.get('desc') or descripcion,
        })
    if not lineas_planas:
        return None
    total_debe = round(total_debe, 2)
    total_haber = round(total_haber, 2)
    if abs(total_debe - total_haber) > 0.05:
        return None    # asiento descuadrado: no se registra
    asiento = AsientoContable(
        numero=_siguiente_numero_asiento(),
        descripcion=descripcion[:300],
        tipo=tipo,
        referencia=referencia,
        referencia_id=referencia_id,
        total_debe=total_debe,
        total_haber=total_haber,
        estado='registrado',
        creado_por_id=_id_usuario_actual(),
        fecha_registro=datetime.utcnow(),
    )
    db.session.add(asiento)
    db.session.flush()
    for linea in lineas_planas:
        db.session.add(LineaContable(
            asiento_id=asiento.id,
            cuenta_codigo=linea['cuenta_codigo'],
            cuenta_nombre=linea['cuenta_nombre'],
            tipo=linea['tipo'],
            monto=linea['monto'],
            descripcion=linea['descripcion'][:200],
        ))
    return asiento


# ---------------------------------------------------------------------------
# Servicios contables automaticos (los ganchos se invocan desde app.py)
# ---------------------------------------------------------------------------
def _resolver_destino(metodo, cuenta_bancaria_id=None, caja_id=None):
    """
    Enrutamiento de pagos segun metodo:
      - Efectivo/Divisas              -> Caja interna
      - Pago Movil/POS/Transferencia  -> Cuenta bancaria
      - credito/seguro                -> (None, None)  -> CxC / CxP
    Devuelve (destino, instancia): destino in {'caja', 'banco', None}.
    """
    metodo_n = _norm(metodo)
    if _es_credito(metodo):
        return None, None
    if metodo_n in ('efectivo', 'divisas'):
        instancia = Caja.query.filter_by(activo=True, id=caja_id).first() if caja_id else None
        if not instancia:
            instancia = Caja.query.filter_by(activo=True).order_by(Caja.id.asc()).first()
        return ('caja', instancia)
    if metodo_n in ORIGEN_MAP:
        instancia = None
        if cuenta_bancaria_id and str(cuenta_bancaria_id).isdigit():
            instancia = CuentaBancaria.query.filter_by(activo=True,
                                                       id=int(cuenta_bancaria_id)).first()
        if not instancia:
            instancia = (CuentaBancaria.query.filter_by(activo=True)
                         .order_by(CuentaBancaria.id.asc()).first())
        return ('banco', instancia)
    return None, None


def _cuenta_contable_de_caja(caja):
    codigo = COD_CAJA_USD if (caja.moneda or 'Bs') == 'USD' else COD_CAJA_BS
    return _cuenta_contable(codigo)


def _cxc_para_factura(factura):
    """CxC de seguros/empresas si el metodo de pago es 'seguro'; si no, clientes."""
    if _norm(factura.metodo_pago) == 'seguro':
        return _cuenta_contable(COD_CXC_SEGUROS)
    return _cuenta_contable(COD_CXC_CLIENTES)


def registrar_movimiento_banco(cuenta_bancaria, tipo, origen, monto,
                               referencia=None, concepto=None,
                               factura_id=None, compra_id=None, commit=False,
                               moneda=None):
    """Registra el movimiento y actualiza el saldo de la cuenta bancaria."""
    mov = MovimientoBancario(
        tipo=tipo, origen=origen if origen in ORIGENES else 'Interno',
        referencia=referencia, concepto=concepto, monto=round(float(monto), 2),
        moneda=moneda or cuenta_bancaria.moneda,
        cuenta_bancaria_id=cuenta_bancaria.id, factura_id=factura_id,
        compra_id=compra_id, registrado_por_id=_id_usuario_actual(),
        fecha=datetime.utcnow(),
    )
    db.session.add(mov)
    saldo = float(cuenta_bancaria.saldo_actual or 0)
    cuenta_bancaria.saldo_actual = round(
        saldo + (monto if tipo == 'Ingreso' else -monto), 2)
    if commit:
        db.session.commit()
    return mov


def registrar_movimiento_caja(caja, tipo, origen, monto, referencia=None, concepto=None,
                              factura_id=None, compra_id=None, commit=False,
                              moneda=None):
    """Registra el movimiento y actualiza el saldo de la caja."""
    mov = MovimientoCaja(
        tipo=tipo, origen=origen if origen in ORIGENES else 'Efectivo',
        referencia=referencia, concepto=concepto, monto=round(float(monto), 2),
        moneda=moneda or caja.moneda,
        caja_id=caja.id, factura_id=factura_id, compra_id=compra_id,
        registrado_por_id=_id_usuario_actual(), fecha=datetime.utcnow(),
    )
    db.session.add(mov)
    saldo = float(caja.saldo_actual or 0)
    caja.saldo_actual = round(
        saldo + (monto if tipo == 'Ingreso' else -monto), 2)
    if commit:
        db.session.commit()
    return mov


def financiar_factura_emitida(factura, cuenta_bancaria_id=None, caja_id=None):
    """
    ASIENTO AUTOMATICO al emitir una factura.
      Debe:  CxP clientes (credito) o Caja/Banco si se marca pagada de inmediato
      Haber: Ingresos por servicios (- Descuentos), IVA por pagar
    """
    destino, instancia = None, None
    total = float(factura.total_ajustado or factura.total or 0)
    if (factura.estado or '') == 'pagada' and float(factura.monto_pagado or 0) >= total - 0.01:
        destino, instancia = _resolver_destino(factura.metodo_pago, cuenta_bancaria_id, caja_id)

    if destino == 'caja' and instancia:
        linea_debe = {'tipo': 'debe', 'cuenta': _cuenta_contable_de_caja(instancia),
                      'monto': total, 'desc': f'Cobro factura {factura.numero_factura}'}
    elif destino == 'banco' and instancia:
        linea_debe = {'tipo': 'debe', 'cuenta': _cuenta_bancaria_contable(instancia),
                      'monto': total, 'desc': f'Cobro factura {factura.numero_factura}'}
    else:
        linea_debe = {'tipo': 'debe', 'cuenta': _cxc_para_factura(factura),
                      'monto': total, 'desc': f'CxC factura {factura.numero_factura}'}

    lineas = [
        linea_debe,
        {'tipo': 'haber', 'cuenta': _cuenta_contable(COD_INGRESOS),
         'monto': round(float(factura.subtotal or 0) - float(factura.descuento or 0), 2),
         'desc': f'Ingresos factura {factura.numero_factura}'},
        {'tipo': 'haber', 'cuenta': _cuenta_contable(COD_IVA_POR_PAGAR),
         'monto': round(float(factura.subtotal or 0) * float(factura.impuesto or 0) / 100, 2),
         'desc': f'IVA factura {factura.numero_factura}'},
    ]
    if float(factura.descuento or 0) > 0:
        lineas.append({'tipo': 'debe', 'cuenta': _cuenta_contable(COD_DESCUENTOS),
                       'monto': float(factura.descuento),
                       'desc': f'Descuento factura {factura.numero_factura}'})
    asiento = _crear_asiento(
        f'Asiento automatico por factura {factura.numero_factura}',
        'ingreso', f'FACTURA-{factura.numero_factura}', factura.id, lineas)
    db.session.commit()
    return asiento


def _monto_en_moneda_destino(moneda_destino, detalle, pago):
    """
    Convierte el monto cobrado a la moneda de la cuenta/caja destino.
    `detalle` es el FacturaPago (tiene moneda, montos equivalentes y tasa);
    sin él se usa el equivalente USD del Pago legado.
    """
    if detalle is not None:
        if moneda_destino == 'Bs':
            ves = float(getattr(detalle, 'monto_equivalente_ves', 0) or 0)
            if ves > 0:
                return ves
            if (getattr(detalle, 'moneda', '') or '').upper() == 'VES':
                return float(getattr(detalle, 'monto_moneda', 0) or 0)
            tasa = float(getattr(detalle, 'tasa_cambio', 0) or 0)
            if tasa > 0:
                return round(float(pago.monto) * tasa, 2)
        usd = float(getattr(detalle, 'monto_equivalente_usd', 0) or 0)
        if usd > 0:
            return usd
    # Sin detalle (pago legado en USD): convertir a Bs si el destino es Bs
    monto = float(pago.monto)
    if moneda_destino == 'Bs':
        try:
            from routes.fiscal import tasa_vigente
            t = tasa_vigente('USD', 'VES')
            if t and float(t.tasa) > 0:
                return round(monto * float(t.tasa), 2)
        except Exception:
            pass
    return monto


def financiar_pago_cobro(pago, factura, cuenta_bancaria_id=None, caja_id=None,
                         detalle=None):
    """
    ASIENTO + MOVIMIENTO AUTOMATICO al registrar un cobro de factura.
      Debe:  Caja o Banco segun el metodo de pago (enrutamiento automatico)
      Haber: Cuentas por Cobrar
    El asiento contable queda en USD (equivalente); el movimiento de
    tesorería se registra en la moneda de la cuenta/caja destino para que
    el saldo cuadre con el estado de cuenta real.
    """
    destino, instancia = _resolver_destino(pago.metodo_pago, cuenta_bancaria_id, caja_id)
    origen = _origen_de(pago.metodo_pago)
    asiento = None
    mov = None
    if destino == 'caja' and instancia:
        monto_mov = _monto_en_moneda_destino(instancia.moneda, detalle, pago)
        mov = registrar_movimiento_caja(
            instancia, 'Ingreso', origen, monto_mov,
            referencia=pago.referencia,
            concepto=f'Cobro factura {factura.numero_factura}', factura_id=factura.id,
            moneda=instancia.moneda)
        asiento = _crear_asiento(
            f'Asiento automatico por cobro factura {factura.numero_factura}',
            'ingreso', f'COBRO-{factura.numero_factura}', factura.id,
            [{'tipo': 'debe', 'cuenta': _cuenta_contable_de_caja(instancia),
              'monto': pago.monto, 'desc': f'Cobro en {origen}'},
             {'tipo': 'haber', 'cuenta': _cxc_para_factura(factura),
              'monto': pago.monto, 'desc': f'CxC factura {factura.numero_factura}'}])
    elif destino == 'banco' and instancia:
        monto_mov = _monto_en_moneda_destino(instancia.moneda, detalle, pago)
        mov = registrar_movimiento_banco(
            instancia, 'Ingreso', origen, monto_mov,
            referencia=pago.referencia,
            concepto=f'Cobro factura {factura.numero_factura}', factura_id=factura.id,
            moneda=instancia.moneda)
        asiento = _crear_asiento(
            f'Asiento automatico por cobro factura {factura.numero_factura}',
            'ingreso', f'COBRO-{factura.numero_factura}', factura.id,
            [{'tipo': 'debe', 'cuenta': _cuenta_bancaria_contable(instancia),
              'monto': pago.monto, 'desc': f'Abono {instancia.banco.nombre}'},
             {'tipo': 'haber', 'cuenta': _cxc_para_factura(factura),
              'monto': pago.monto, 'desc': f'CxC factura {factura.numero_factura}'}])
    db.session.commit()
    return asiento, mov


def financiar_compra_registrada(compra, cuenta_bancaria_id=None, caja_id=None,
                                fecha_vencimiento=None):
    """
    ASIENTO AUTOMATICO al registrar una compra/gasto.
      Debe:  Inventario (medicamentos/insumos) o Gastos Operativos + IVA credito fiscal
      Haber: CxP (credito, crea el registro) o Caja/Banco (contado, crea el egreso)
    """
    tipo_n = _norm(compra.tipo).replace(' ', '_')
    if 'medicamento' in tipo_n:
        cuenta_costo = _cuenta_contable(COD_INV_MEDS)
    elif 'insumo' in tipo_n:
        cuenta_costo = _cuenta_contable(COD_INV_INSUMOS)
    else:
        cuenta_costo = _cuenta_contable(COD_GASTOS_OPER)

    destino, instancia = _resolver_destino(
        None if _es_credito(compra.metodo_pago) else compra.metodo_pago,
        cuenta_bancaria_id, caja_id)
    if _es_credito(compra.metodo_pago):
        destino = None

    lineas = [
        {'tipo': 'debe', 'cuenta': cuenta_costo, 'monto': compra.monto_subtotal,
         'desc': f'Costo {compra.numero}'} if float(compra.monto_subtotal or 0) else None,
        {'tipo': 'debe', 'cuenta': _cuenta_contable(COD_IVA_CREDITO),
         'monto': compra.impuesto, 'desc': f'IVA credito fiscal {compra.numero}'}
        if float(compra.impuesto or 0) else None,
    ]
    if destino == 'caja' and instancia:
        linea_haber = {'tipo': 'haber', 'cuenta': _cuenta_contable_de_caja(instancia),
                       'monto': compra.monto_total, 'desc': f'Pago contado {compra.numero}'}
        registrar_movimiento_caja(instancia, 'Egreso', _origen_de(compra.metodo_pago),
                                  compra.monto_total, referencia=compra.referencia_pago,
                                  concepto=f'Compra {compra.numero}', compra_id=compra.id)
    elif destino == 'banco' and instancia:
        linea_haber = {'tipo': 'haber', 'cuenta': _cuenta_bancaria_contable(instancia),
                       'monto': compra.monto_total, 'desc': f'Pago contado {compra.numero}'}
        registrar_movimiento_banco(instancia, 'Egreso', _origen_de(compra.metodo_pago),
                                   compra.monto_total, referencia=compra.referencia_pago,
                                   concepto=f'Compra {compra.numero}', compra_id=compra.id)
    else:
        linea_haber = {'tipo': 'haber', 'cuenta': _cuenta_contable(COD_CXP),
                       'monto': compra.monto_total, 'desc': f'CxP {compra.numero}'}
        db.session.add(CuentaPorPagar(
            proveedor_id=compra.proveedor_id, compra_id=compra.id,
            documento=compra.numero,
            concepto=(compra.concepto or compra.descripcion or 'Compra a credito'),
            monto_total=compra.monto_total, monto_pendiente=compra.monto_total,
            fecha=datetime.utcnow(), fecha_vencimiento=fecha_vencimiento,
            estado='pendiente'))
    lineas.append(linea_haber)
    asiento = _crear_asiento(
        f'Asiento automatico por compra {compra.numero}',
        'egreso', f'COMPRA-{compra.numero}', compra.id, lineas)
    db.session.commit()
    return asiento


def pagar_cuenta_por_pagar(cxp, cuenta_bancaria_id=None, caja_id=None):
    """
    ASIENTO AUTOMATICO al pagar una cuenta por pagar a un proveedor:
      Debe:  Cuentas por Pagar   Haber: Caja o Banco (segun destino elegido)
    """
    monto = float(cxp.monto_pendiente or 0)
    if monto <= 0:
        return None, None
    destino, instancia = _resolver_destino(
        'transferencia' if (cuenta_bancaria_id and str(cuenta_bancaria_id).isdigit())
        else 'efectivo', cuenta_bancaria_id, caja_id)
    asiento = None
    mov = None
    if destino == 'banco' and instancia:
        mov = registrar_movimiento_banco(instancia, 'Egreso', 'Transferencia', monto,
                                         referencia=cxp.documento,
                                         concepto=f'Pago a proveedor {cxp.documento}',
                                         compra_id=cxp.compra_id)
        cuenta_contra = _cuenta_bancaria_contable(instancia)
    elif destino == 'caja' and instancia:
        mov = registrar_movimiento_caja(instancia, 'Egreso', 'Efectivo', monto,
                                        referencia=cxp.documento,
                                        concepto=f'Pago a proveedor {cxp.documento}',
                                        compra_id=cxp.compra_id)
        cuenta_contra = _cuenta_contable_de_caja(instancia)
    else:
        return None, None
    cxp.monto_pendiente = 0.0
    cxp.estado = 'pagada'
    cxp.pagado_por_id = _id_usuario_actual()
    asiento = _crear_asiento(
        f'Asiento automatico por pago a proveedor ({cxp.documento})',
        'egreso', f'CXP-{cxp.documento}', cxp.id,
        [{'tipo': 'debe', 'cuenta': _cuenta_contable(COD_CXP), 'monto': monto,
          'desc': f'Cancelacion {cxp.concepto}'},
         {'tipo': 'haber', 'cuenta': cuenta_contra, 'monto': monto,
          'desc': 'Salida de tesoreria'}])
    db.session.commit()
    return asiento, mov


# ---------------------------------------------------------------------------
# Instalacion de esquema (idempotente, SQLite y MySQL 8)
# ---------------------------------------------------------------------------
def asegurar_esquema_financiero():
    """Crea tablas del modulo financiero y datos base idempotentes."""
    db.create_all()
    asegurar_cuentas_base()

    # Columna moneda en movimientos (tesorería en la moneda de la cuenta/caja)
    for _tabla in ('transacciones_bancarias', 'movimientos_caja'):
        try:
            db.session.execute(db.text(
                f'ALTER TABLE {_tabla} ADD COLUMN IF NOT EXISTS moneda VARCHAR(5)'))
        except Exception:
            try:
                db.session.execute(db.text(
                    f'ALTER TABLE {_tabla} ADD COLUMN moneda VARCHAR(5)'))
            except Exception:
                pass
    db.session.commit()

    # Cajas internas predeterminadas
    if not Caja.query.filter_by(activo=True, moneda='Bs').first():
        db.session.add(Caja(nombre='Caja Principal', moneda='Bs', saldo_actual=0.0))
    if not Caja.query.filter_by(activo=True, moneda='USD').first():
        db.session.add(Caja(nombre='Caja Divisas', moneda='USD', saldo_actual=0.0))
    # Bancos venezolanos de partida
    if not Banco.query.filter_by(activo=True).first():
        db.session.add_all([
            Banco(codigo='0000', nombre='Banco Universal Otros'),
            Banco(codigo='0105', nombre='Banco Mercantil'),
            Banco(codigo='0114', nombre='Banco Provincial (BBVA)'),
            Banco(codigo='0134', nombre='Banesco'),
            Banco(codigo='0138', nombre='Banco Plaza'),
            Banco(codigo='0151', nombre='BFC Banco Fondo Comun'),
            Banco(codigo='0168', nombre='Banco Provincial Santander'),
            Banco(codigo='0172', nombre='Bancamiga'),
            Banco(codigo='0175', nombre='Banco Bicentenario'),
            Banco(codigo='0191', nombre='Banco Nacional de Credito (BNC)'),
            Banco(codigo='0215', nombre='Banco Activo'),
            Banco(codigo='1149', nombre='Banco Julioc + Banco'),
        ])
    db.session.commit()


# ---------------------------------------------------------------------------
# PANTALLA: BANCOS Y CUENTAS BANCARIAS / CAJAS
# ---------------------------------------------------------------------------
@financiero_bp.route('/bancos')
@login_required
@role_required(*ROLES_TESORERIA)
def bancos_gestion():
    bancos = Banco.query.order_by(Banco.codigo).all()
    cajas = Caja.query.filter_by(activo=True).all()
    cuentas_pagar_pendientes = (CuentaPorPagar.query.filter_by(estado='pendiente')
                                .order_by(CuentaPorPagar.fecha.desc()).limit(25).all())
    saldos = {
        'bancos': round(sum(float(c.saldo_actual or 0) for b in bancos
                            for c in b.cuentas if c.activo), 2),
        'cajas': round(sum(float(c.saldo_actual or 0) for c in cajas), 2),
        'por_pagar': round(sum(float(c.monto_pendiente or 0) for c in cuentas_pagar_pendientes), 2),
    }
    return render_template('bancos/gestion.html', bancos=bancos, cajas=cajas,
                           saldos=saldos, cuentas_pagar=cuentas_pagar_pendientes)


@financiero_bp.route('/bancos/banco', methods=['POST'])
@login_required
@role_required(*ROLES_COMPRAS_FIN)
def banco_crear():
    codigo = (request.form.get('codigo') or '').strip()
    nombre = (request.form.get('nombre') or '').strip()
    if not codigo or not nombre:
        flash('Codigo y nombre del banco son obligatorios.', 'danger')
        return redirect(url_for('financiero.bancos_gestion'))
    if Banco.query.filter(or_(Banco.codigo == codigo, Banco.nombre == nombre)).first():
        flash('Ya existe un banco con ese codigo o nombre.', 'warning')
        return redirect(url_for('financiero.bancos_gestion'))
    db.session.add(Banco(codigo=codigo, nombre=nombre))
    db.session.commit()
    flash(f'Banco {nombre} registrado.', 'success')
    return redirect(url_for('financiero.bancos_gestion'))


@financiero_bp.route('/bancos/cuenta', methods=['POST'])
@login_required
@role_required(*ROLES_COMPRAS_FIN)
def cuenta_bancaria_crear():
    banco_id = (request.form.get('banco_id') or '').strip()
    numero = (request.form.get('numero_cuenta') or '').replace(' ', '').strip()
    if not banco_id.isdigit() or Banco.query.get(int(banco_id)) is None:
        flash('Debe elegir un banco valido.', 'danger')
        return redirect(url_for('financiero.bancos_gestion'))
    if not numero.isdigit() or len(numero) != 20:
        flash('El numero de cuenta debe contener exactamente 20 digitos.', 'danger')
        return redirect(url_for('financiero.bancos_gestion'))
    if CuentaBancaria.query.filter_by(numero_cuenta=numero).first():
        flash('Ya existe una cuenta con ese numero.', 'warning')
        return redirect(url_for('financiero.bancos_gestion'))
    tipo = 'Ahorro' if request.form.get('tipo_cuenta') == 'Ahorro' else 'Corriente'
    moneda = 'USD' if request.form.get('moneda') == 'USD' else 'Bs'
    db.session.add(CuentaBancaria(
        banco_id=int(banco_id), numero_cuenta=numero, tipo_cuenta=tipo,
        titular=(request.form.get('titular') or '').strip() or 'Dima Clinic, C.A.',
        rif=(request.form.get('rif') or '').strip(), moneda=moneda,
        saldo_actual=round(float(request.form.get('saldo_inicial', 0) or 0), 2)))
    db.session.commit()
    flash('Cuenta bancaria registrada.', 'success')
    return redirect(url_for('financiero.bancos_gestion'))


@financiero_bp.route('/bancos/caja', methods=['POST'])
@login_required
@role_required(*ROLES_COMPRAS_FIN)
def caja_crear_ruta():
    nombre = (request.form.get('nombre') or '').strip()
    if not nombre:
        flash('El nombre de la caja es obligatorio.', 'danger')
        return redirect(url_for('financiero.bancos_gestion'))
    if Caja.query.filter_by(nombre=nombre).first():
        flash('Ya existe una caja con ese nombre.', 'warning')
        return redirect(url_for('financiero.bancos_gestion'))
    moneda = 'USD' if request.form.get('moneda') == 'USD' else 'Bs'
    db.session.add(Caja(nombre=nombre, moneda=moneda,
                        saldo_actual=round(float(request.form.get('saldo_inicial', 0) or 0), 2)))
    db.session.commit()
    flash(f'Caja {nombre} registrada.', 'success')
    return redirect(url_for('financiero.bancos_gestion'))


@financiero_bp.route('/bancos/cuenta/<int:id>')
@login_required
@role_required(*ROLES_TESORERIA)
def extracto_cuenta(id):
    cuenta = CuentaBancaria.query.get_or_404(id)
    movimientos = (MovimientoBancario.query.filter_by(cuenta_bancaria_id=id)
                   .order_by(MovimientoBancario.fecha.desc()).limit(100).all())
    return render_template('bancos/extracto.html', cuenta=cuenta,
                           movimientos=[m.a_dict() for m in movimientos], es_caja=False)


@financiero_bp.route('/bancos/caja/<int:id>')
@login_required
@role_required(*ROLES_TESORERIA)
def extracto_caja(id):
    caja = Caja.query.get_or_404(id)
    movimientos = (MovimientoCaja.query.filter_by(caja_id=id)
                   .order_by(MovimientoCaja.fecha.desc()).limit(100).all())
    return render_template('bancos/extracto.html', cuenta=caja,
                           movimientos=[m.a_dict() for m in movimientos], es_caja=True)


@financiero_bp.route('/bancos/cuenta/<int:id>/movimiento', methods=['POST'])
@login_required
@role_required(*ROLES_TESORERIA)
def movimiento_cuenta(id):
    """Movimiento bancario manual directo (ingreso/egreso)."""
    cuenta = CuentaBancaria.query.get_or_404(id)
    tipo = request.form.get('tipo')
    monto = float(request.form.get('monto', 0) or 0)
    if tipo not in TIPOS_MOVIMIENTO or monto <= 0:
        flash('Datos de movimiento invalidos.', 'danger')
        return redirect(url_for('financiero.extracto_cuenta', id=id))
    if tipo == 'Egreso' and monto > float(cuenta.saldo_actual or 0):
        flash('Saldo insuficiente en la cuenta bancaria.', 'warning')
        return redirect(url_for('financiero.extracto_cuenta', id=id))
    try:
        origen_form = _origen_de(request.form.get('origen'))
        registrar_movimiento_banco(
            cuenta, tipo, origen_form, monto,
            referencia=(request.form.get('referencia') or '').strip() or None,
            concepto=(request.form.get('concepto') or '').strip() or 'Movimiento manual',
            commit=True)
        db.session.commit()
        flash('Movimiento bancario registrado.', 'success')
    except Exception as exc:
        db.session.rollback()
        flash(f'Error al registrar el movimiento: {exc}', 'danger')
    return redirect(url_for('financiero.extracto_cuenta', id=id))


@financiero_bp.route('/bancos/caja/<int:id>/movimiento', methods=['POST'])
@login_required
@role_required(*ROLES_TESORERIA)
def movimiento_caja_ruta(id):
    caja = Caja.query.get_or_404(id)
    tipo = request.form.get('tipo')
    monto = float(request.form.get('monto', 0) or 0)
    if tipo not in TIPOS_MOVIMIENTO or monto <= 0:
        flash('Datos de movimiento invalidos.', 'danger')
        return redirect(url_for('financiero.extracto_caja', id=id))
    if tipo == 'Egreso' and monto > float(caja.saldo_actual or 0):
        flash('Saldo insuficiente en la caja.', 'warning')
        return redirect(url_for('financiero.extracto_caja', id=id))
    try:
        origen_form = _origen_de(request.form.get('origen'))
        registrar_movimiento_caja(
            caja, tipo, origen_form, monto,
            referencia=(request.form.get('referencia') or '').strip() or None,
            concepto=(request.form.get('concepto') or '').strip() or 'Movimiento manual',
            commit=True)
        db.session.commit()
        flash('Movimiento de caja registrado.', 'success')
    except Exception as exc:
        db.session.rollback()
        flash(f'Error al registrar el movimiento: {exc}', 'danger')
    return redirect(url_for('financiero.extracto_caja', id=id))


# ---------------------------------------------------------------------------
# PANTALLA: CAJA ABIERTA / ARQUEO POR TURNO (endpoint 'caja_arqueo' del menu)
# ---------------------------------------------------------------------------
@financiero_bp.route('/caja')
@login_required
@role_required(*ROLES_TESORERIA)
def caja_arqueo():
    cajas = Caja.query.filter_by(activo=True).all()
    hoy0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    detalle = []
    for caja in cajas:
        movs = (MovimientoCaja.query.filter(MovimientoCaja.caja_id == caja.id,
                                            MovimientoCaja.fecha >= hoy0)
                .order_by(MovimientoCaja.fecha.desc()).all())
        ingresos = round(sum(float(m.monto) for m in movs if m.tipo == 'Ingreso'), 2)
        egresos = round(sum(float(m.monto) for m in movs if m.tipo == 'Egreso'), 2)
        detalle.append({
            'caja': caja,
            'movimientos': [m.a_dict() for m in movs[:15]],
            'num_mov': len(movs), 'ingresos': ingresos, 'egresos': egresos,
        })
    arqueos = ArqueoCaja.query.order_by(ArqueoCaja.fecha_arqueo.desc()).limit(30).all()
    return render_template('caja/arqueo.html', detalle=detalle, arqueos=arqueos,
                           fecha_hoy=datetime.now().strftime('%d/%m/%Y'))


@financiero_bp.route('/caja/movimiento', methods=['POST'])
@login_required
@role_required(*ROLES_TESORERIA)
def caja_movimiento_manual():
    caja = Caja.query.get(request.form.get('caja_id'))
    if not caja:
        flash('Caja no encontrada.', 'danger')
        return redirect(url_for('financiero.caja_arqueo'))
    tipo = request.form.get('tipo')
    monto = float(request.form.get('monto', 0) or 0)
    if tipo not in TIPOS_MOVIMIENTO or monto <= 0:
        flash('Datos de movimiento invalidos.', 'danger')
        return redirect(url_for('financiero.caja_arqueo'))
    if tipo == 'Egreso' and monto > float(caja.saldo_actual or 0):
        flash('Saldo insuficiente en la caja.', 'warning')
        return redirect(url_for('financiero.caja_arqueo'))
    concepto = (request.form.get('concepto') or '').strip() or 'Movimiento manual'
    try:
        origen_form = _origen_de(request.form.get('origen'))
        registrar_movimiento_caja(
            caja, tipo, origen_form, monto,
            referencia=(request.form.get('referencia') or '').strip() or None,
            concepto=concepto, commit=False)
        cuenta_caja = _cuenta_contable_de_caja(caja)
        if tipo == 'Ingreso':
            lineas = [{'tipo': 'debe', 'cuenta': cuenta_caja, 'monto': monto,
                       'desc': f'{concepto} ({caja.nombre})'},
                      {'tipo': 'haber', 'cuenta': _cuenta_contable(COD_INGRESOS),
                       'monto': monto, 'desc': f'Ingreso manual caja {caja.nombre}'}]
        else:
            lineas = [{'tipo': 'debe', 'cuenta': _cuenta_contable(COD_GASTOS_OPER),
                       'monto': monto, 'desc': f'Egreso manual caja {caja.nombre}'},
                      {'tipo': 'haber', 'cuenta': cuenta_caja, 'monto': monto,
                       'desc': f'{concepto} ({caja.nombre})'}]
        _crear_asiento(f'Movimiento manual de caja: {concepto}', 'ajuste',
                       f'CAJA-{caja.id}', caja.id, lineas)
        db.session.commit()
        flash('Movimiento de caja registrado con asiento automatico.', 'success')
    except Exception as exc:
        db.session.rollback()
        flash(f'Error al registrar el movimiento: {exc}', 'danger')
    return redirect(url_for('financiero.caja_arqueo'))


@financiero_bp.route('/caja/arqueo', methods=['POST'])
@login_required
@role_required(*ROLES_TESORERIA)
def caja_registrar_arqueo():
    caja = Caja.query.get(request.form.get('caja_id'))
    if not caja:
        flash('Caja no encontrada.', 'danger')
        return redirect(url_for('financiero.caja_arqueo'))
    try:
        contado = round(float(request.form.get('monto_contado', 0) or 0), 2)
        sistema = round(float(caja.saldo_actual or 0), 2)
        arqueo = ArqueoCaja(
            caja_id=caja.id, fecha_arqueo=datetime.utcnow(),
            monto_sistema=sistema, monto_contado=contado,
            diferencia=round(contado - sistema, 2),
            observaciones=(request.form.get('observaciones') or '').strip() or None,
            responsable_id=_id_usuario_actual())
        db.session.add(arqueo)
        db.session.commit()
        diff = arqueo.diferencia
        if diff == 0:
            flash('Caja cuadrada. Diferencia: 0,00 Bs', 'success')
        elif diff > 0:
            flash(f'Arqueo registrado con diferencia POSITIVA: {diff:+,.2f} Bs', 'warning')
        else:
            flash(f'Arqueo registrado con diferencia NEGATIVA: {diff:+,.2f} Bs', 'danger')
    except Exception as exc:
        db.session.rollback()
        flash(f'Error al registrar el arqueo: {exc}', 'danger')
    return redirect(url_for('financiero.caja_arqueo'))


# ---------------------------------------------------------------------------
# PANTALLA: CUENTAS POR PAGAR (PROVEEDORES)
# ---------------------------------------------------------------------------
@financiero_bp.route('/cuentas_por_pagar')
@login_required
@role_required(*ROLES_COMPRAS_FIN)
def cuentas_pagar():
    estado_filtro = request.args.get('estado', 'pendiente')
    consulta = CuentaPorPagar.query
    if estado_filtro in ESTADOS_CUENTA_PAGAR:
        consulta = consulta.filter_by(estado=estado_filtro)
    registros = consulta.order_by(CuentaPorPagar.fecha.desc()).all()
    cajas = Caja.query.filter_by(activo=True).all()
    cuentas_bancarias = CuentaBancaria.query.filter_by(activo=True).all()
    total_pendiente = round(sum(float(r.monto_pendiente or 0) for r in registros
                                if r.estado != 'pagada'), 2)
    return render_template('cuentas_pagar/index.html', registros=registros,
                           estado_filtro=estado_filtro, cajas=cajas,
                           cuentas_bancarias=cuentas_bancarias,
                           total_pendiente=total_pendiente)


@financiero_bp.route('/cuentas_por_pagar/<int:id>/pagar', methods=['POST'])
@login_required
@role_required(*ROLES_COMPRAS_FIN)
def pagar_cxp_ruta(id):
    """Paga una cuenta por pagar generando asiento + movimiento automatico."""
    cxp = CuentaPorPagar.query.get_or_404(id)
    destino = request.form.get('destino_pago', 'caja')          # 'caja' | 'banco'
    cuenta_bancaria_id = request.form.get('cuenta_bancaria_id') or None
    caja_id = request.form.get('caja_id') or None
    if destino == 'banco':
        caja_id = None
        if not (cuenta_bancaria_id and cuenta_bancaria_id.isdigit()):
            flash('Seleccione una cuenta bancaria valida.', 'danger')
            return redirect(url_for('financiero.cuentas_pagar'))
    else:
        cuenta_bancaria_id = None
        if not (caja_id and caja_id.isdigit()):
            primera = Caja.query.filter_by(activo=True).order_by(Caja.id.asc()).first()
            if not primera:
                flash('No hay cajas activas registradas.', 'danger')
                return redirect(url_for('financiero.cuentas_pagar'))
            caja_id = str(primera.id)
    try:
        asiento, mov = pagar_cuenta_por_pagar(
            cxp, cuenta_bancaria_id if destino == 'banco' else None,
            caja_id if destino == 'caja' else None)
        if asiento is None:
            flash('No se pudo registrar el pago (saldo pendiente invalido).', 'danger')
        else:
            flash(f'Pago de proveedor registrado. Asiento {asiento.numero} '
                  f'generado automaticamente.', 'success')
    except Exception as exc:
        db.session.rollback()
        flash(f'Error al pagar: {exc}', 'danger')
    return redirect(url_for('financiero.cuentas_pagar'))


@financiero_bp.route('/api/financiero/saldos')
@login_required
def api_saldos_tesoreria():
    """Saldo de cajas y cuentas bancarias para pantallas AJAX."""
    bancos = Banco.query.filter_by(activo=True).all()
    cajas = Caja.query.filter_by(activo=True).all()
    return jsonify({
        'ok': True,
        'cuentas_bancarias': [c.a_dict() for b in bancos for c in b.cuentas if c.activo],
        'cajas': [c.a_dict() for c in cajas],
    })
