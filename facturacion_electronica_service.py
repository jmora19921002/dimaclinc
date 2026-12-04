# -*- coding: utf-8 -*-
"""
facturacion_electronica_service.py
==================================
Prepara el payload JSON de facturación electrónica (emisor, cliente, ítems,
impuestos IVA, desglose IGTF y pagos) y lo envía al proveedor autorizado
configurado en `configuracion_fiscal`.

Proveedores soportados por configuración:
  * 'api_externa'   -> POST JSON a url_endpoint_facturacion con token Bearer
  * 'impresora_fiscal' -> solo prepara/prepara el payload (sin envío remoto)
  * vacío/otros     -> queda en 'pendiente_prov' (schema listo, sin envío)

Estados en facturas.fe_estado:
  None -> sin intentar | pendiente_prov | enviada | rechazada | impresa_fiscal
"""
import json
import uuid
from datetime import datetime

import requests


def _cfg():
    from routes.fiscal import ConfiguracionFiscal
    return ConfiguracionFiscal.unica()


def _empresa():
    from app import Empresa
    return Empresa.query.first()


def preparar_payload(factura, empresa=None, cfg=None):
    """Arma el documento electrónico listo para transmitir al proveedor."""
    if cfg is None:
        cfg = _cfg()
    if empresa is None:
        empresa = _empresa()

    tasa_bcv = float(factura.tasa_cambio_aplicada or 0)
    items_ec = []
    for item in factura.items:
        items_ec.append({
            'codigo': item.servicio_id or None,
            'descripcion': item.descripcion,
            'cantidad': float(item.cantidad or 1),
            'precio_unitario': float(item.precio_unitario or 0),
            'subtotal': float(item.subtotal or 0),
        })

    impuestos = {
        'iva': {
            'porcentaje': float(factura.impuesto or 0),
            'base_imponible': float(factura.subtotal or 0),
            'monto': round(float(factura.subtotal or 0) * float(factura.impuesto or 0) / 100.0, 2),
        },
        'igtf': {
            'porcentaje': round(float(cfg.tasa_igtf or 0.03) * 100, 2),
            'monto': float(factura.igtf_total or 0),
            'base': 'Pagos en divisas efectivo (MICSUT)',
            'metodos_aplicados': sorted({
                p.metodo_pago for p in (factura.pagos_detalle or []) if p.aplica_igtf
            }),
        },
    }

    pagos = []
    for pago in (factura.pagos_detalle or []):
        pagos.append({
            'metodo_pago': pago.metodo_pago,
            'moneda': pago.moneda,
            'monto_moneda': float(pago.monto_moneda or 0),
            'tasa_cambio': float(pago.tasa_cambio or 0) or None,
            'monto_equivalente_ves': float(pago.monto_equivalente_ves or 0),
            'monto_igtf': float(pago.monto_igtf_moneda or 0),
            'aplica_igtf': bool(pago.aplica_igtf),
            'referencia': pago.referencia,
            'banco_origen': pago.banco_origen,
        })

    receptor = None
    if factura.paciente:
        receptor = {
            'tipo_documento': 'V' if not (factura.paciente.dni or '').startswith(('J-', 'G-')) else 'J',
            'documento': factura.paciente.dni,
            'razon_social': f'{factura.paciente.nombre} {factura.paciente.apellido or ""}'.strip(),
            'correo': factura.paciente.email,
            'telefono': factura.paciente.telefono,
            'direccion': factura.paciente.direccion,
        }

    payload = {
        'ambiente': cfg.ambiente_facturacion,
        'emisor': {
            'razon_social': empresa.razon_social if empresa else 'Dima Clinic, C.A.',
            'rif': empresa.rif if empresa else None,
            'direccion': empresa.direccion if empresa else None,
        },
        'receptor': receptor,
        'documento': {
            'tipo': 'FACTURA',
            'numero': factura.numero_factura,
            'numero_control': factura.numero_control,
            'fecha_emision': factura.fecha_emision.isoformat()
            if factura.fecha_emision else datetime.utcnow().isoformat(),
            'fecha_vencimiento': factura.fecha_vencimiento.isoformat()
            if factura.fecha_vencimiento else None,
            'condicion': 'CONTADO' if factura.estado == 'pagada' else 'CREDITO',
            'observaciones': factura.observaciones,
        },
        'moneda': factura.moneda or 'USD',
        'tasa_cambio_bcv': tasa_bcv or None,
        'items': items_ec,
        'impuestos': impuestos,
        'pagos': pagos,
        'totales': {
            'subtotal': float(factura.subtotal or 0),
            'descuento': float(factura.descuento or 0),
            'iva': impuestos['iva']['monto'],
            'igtf': impuestos['igtf']['monto'],
            'total_sin_igtf': float(factura.total or 0),
            'total_con_igtf': round(float(factura.total or 0) + float(factura.igtf_total or 0), 2),
            'total_en_bolivares': (round(float(factura.total or 0) * tasa_bcv, 2)
                                   if tasa_bcv else None),
            'total_ajustado': float(factura.total_ajustado or 0),
            'monto_pagado': float(factura.monto_pagado or 0),
        },
        'transaccion_id': str(uuid.uuid4()),
        'fecha_generacion': datetime.utcnow().isoformat(),
    }
    return payload


def emitir_factura(factura):
    """
    Punto de entrada: prepara y transmite. Actualiza feathers fe_* en factura.
    Devuelve dict {estado, mensaje, respuesta}.
    """
    cfg = _cfg()
    empresa = _empresa()
    payload = preparar_payload(factura, empresa=empresa, cfg=cfg)
    estado, mensaje, respuesta = 'pendiente_prov', None, None
    proveedor = (cfg.proveedor_facturacion_electronica or '').strip().lower()

    if not cfg.habilitar_facturacion_electronica:
        estado = 'desactivada'
    elif proveedor.startswith('impresora'):
        estado = 'impresa_fiscal'
        respuesta = {'payload': 'preparado para impresora fiscal'}
    elif cfg.url_endpoint_facturacion:
        token = (cfg.token_api_facturacion or '').strip()
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = f'Bearer {token}'
        try:
            resp = requests.post(
                cfg.url_endpoint_facturacion, data=json.dumps(payload),
                headers=headers, timeout=30)
            try:
                respuesta = resp.json()
            except Exception:
                respuesta = {'http_status': resp.status_code,
                             'texto': (resp.text or '')[:500]}
            if 200 <= resp.status_code < 300:
                estado = 'enviada'
            else:
                estado = 'rechazada'
        except Exception as exc:
            estado = 'rechazada'
            respuesta = {'error': str(exc)}

    factura.fe_estado = estado
    factura.fe_payload = json.dumps(payload, ensure_ascii=False)
    if estado == 'enviada':
        factura.fe_enviada_at = datetime.utcnow()
        factura.fe_referencia = (respuesta or {}).get('id') or \
            (respuesta or {}).get('numero') or payload['transaccion_id']
    try:
        from app import db
        db.session.commit()
    except Exception:
        pass
    return {'estado': estado, 'mensaje': mensaje, 'respuesta': respuesta,
            'transaccion_id': payload['transaccion_id']}


def vista_resumen(factura):
    """Resumen FE para plantillas."""
    return {
        'estado': factura.fe_estado,
        'referencia': factura.fe_referencia,
        'enviada_at': (factura.fe_enviada_at.strftime('%d/%m/%Y %H:%M')
                       if factura.fe_enviada_at else None),
    }
