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


# ---------------------------------------------------------------------------
# Adaptador THE FACTORY HKA (Imprenta Digital Venezuela)
# ---------------------------------------------------------------------------
TFHKA_TIMEOUT = 30


def _tfhka_credenciales(cfg):
    """Extrae (usuario, clave) del campo token_api_facturacion.

    Acepta JSON {"usuario": "..", "clave": ".."}, "usuario:clave" o
    "usuario|clave". Devuelve (None, None) si no se puede interpretar.
    """
    crudo = (cfg.token_api_facturacion or '').strip()
    if not crudo:
        return None, None
    try:
        datos = json.loads(crudo)
        if isinstance(datos, dict):
            return (datos.get('usuario') or datos.get('user'),
                    datos.get('clave') or datos.get('password'))
    except (ValueError, TypeError):
        pass
    for sep in (':', '|'):
        if sep in crudo:
            u, _, c = crudo.partition(sep)
            return u.strip(), c.strip()
    return None, None


def _tfhka_base_url(cfg):
    url = (cfg.url_endpoint_facturacion or '').strip().rstrip('/')
    return url or 'https://demoemisionv2.thefactoryhka.com.ve'


def _f2(v):
    try:
        return f'{float(v or 0):.2f}'
    except (TypeError, ValueError):
        return '0.00'


def _tfhka_fecha(fecha):
    if not fecha:
        fecha = datetime.utcnow()
    return fecha.strftime('%d/%m/%Y')


def _tfhka_hora(fecha):
    if not fecha:
        fecha = datetime.utcnow()
    return fecha.strftime('%I:%M:%S %p').lower()


def _tfhka_tipo_id_paciente(paciente):
    dni = (paciente.dni or '').strip().upper() if paciente else ''
    if dni.startswith(('J', 'G', 'E', 'P', 'C')):
        return 'J' if dni[0] in 'JG' else dni[0]
    return 'V'


def _tfhka_numero_documento(factura):
    """NumeroDocumento: numérico, <=19 dígitos. Usa el id secuencial de la factura."""
    return str(int(factura.id or 0))


def _tfhka_documento(factura, cfg):
    """Traduce una Factura local al DocumentoElectronico de TFHKA (tipo 01)."""
    paciente = factura.paciente
    items = list(factura.items or [])
    tasa_iva = float(factura.impuesto or 0)
    subtotal = float(factura.subtotal or 0)
    total_iva = round(subtotal * tasa_iva / 100.0, 2)
    total_sin_igtf = float(factura.total or 0)
    igtf = float(factura.igtf_total or 0)
    total_pagar = round(total_sin_igtf + igtf, 2)
    moneda = (factura.moneda or 'USD').upper()
    tasa_bcv = float(factura.tasa_cambio_aplicada or 0)

    # El sistema opera en USD pero TFHKA/SENIAT exige bolívares: el documento
    # se emite en VES multiplicando por la tasa vigente (fallback: tasa de la factura)
    moneda_doc = moneda
    factor = 1.0
    if moneda == 'USD':
        tasa_dia = 0.0
        try:
            from routes.fiscal import tasa_vigente
            tv = tasa_vigente()
            tasa_dia = float(tv.tasa) if tv and tv.tasa else 0.0
        except Exception:
            tasa_dia = 0.0
        if tasa_dia <= 0:
            tasa_dia = tasa_bcv
        if tasa_dia > 0:
            moneda_doc = 'VES'
            factor = tasa_dia

    def conv(v):
        return round(float(v or 0) * factor, 2)

    fecha_emision = factura.fecha_emision or datetime.utcnow()
    identificacion = {
        'TipoDocumento': '01',
        'NumeroDocumento': _tfhka_numero_documento(factura),
        'TipoTransaccion': '01',
        'FechaEmision': _tfhka_fecha(fecha_emision),
        'HoraEmision': _tfhka_hora(fecha_emision),
        'Anulado': False,
        'TipoDePago': 'Inmediato' if factura.estado == 'pagada' else 'Credito',
        'Serie': '',
        'Sucursal': '0001',
        'TipoDeVenta': 'Interna',
        'Moneda': moneda_doc if moneda_doc in ('USD', 'VES', 'EUR') else 'USD',
    }
    if factura.fecha_vencimiento:
        identificacion['FechaVencimiento'] = _tfhka_fecha(factura.fecha_vencimiento)
    identificacion['transaccionId'] = uuid.uuid4().hex

    comprador = None
    if paciente:
        dni = (paciente.dni or '').strip()
        comprador = {
            'TipoIdentificacion': _tfhka_tipo_id_paciente(paciente),
            'NumeroIdentificacion': ''.join(ch for ch in dni if ch.isdigit()) or dni,
            'RazonSocial': f'{paciente.nombre or ""} {paciente.apellido or ""}'.strip() or 'Cliente',
            'Direccion': (paciente.direccion or '').strip() or 'No especificada',
            'Pais': 'VE',
            'Notificar': 'No',
        }
        if paciente.telefono:
            comprador['Telefono'] = [str(paciente.telefono)]
        if paciente.email:
            comprador['Correo'] = [str(paciente.email)]
    else:
        comprador = {
            'TipoIdentificacion': 'V',
            'NumeroIdentificacion': '00000000',
            'RazonSocial': 'Cliente',
            'Direccion': 'No especificada',
            'Pais': 'VE',
            'Notificar': 'No',
        }

    detalles = []
    for i, item in enumerate(items, start=1):
        cantidad = float(item.cantidad or 1)
        precio = float(item.precio_unitario or 0)
        subtotal_item = float(item.subtotal or cantidad * precio)
        iva_item = round(subtotal_item * tasa_iva / 100.0, 2)
        detalles.append({
            'NumeroLinea': str(i),
            'IndicadorBienoServicio': '2',
            'Descripcion': (item.descripcion or 'Servicio')[:255],
            'Cantidad': f'{cantidad:.2f}',
            'UnidadMedida': 'NIU',
            'PrecioUnitario': _f2(conv(precio)),
            'PrecioItem': _f2(conv(subtotal_item)),
            'CodigoImpuesto': 'G' if tasa_iva > 0 else 'E',
            'TasaIVA': f'{tasa_iva:.2f}'.rstrip('0').rstrip('.'),
            'ValorIVA': _f2(conv(iva_item)),
            'ValorTotalItem': _f2(conv(subtotal_item + iva_item)),
        })

    impuestos_subtotal = [{
        'CodigoTotalImp': 'G' if tasa_iva > 0 else 'E',
        'AlicuotaImp': f'{tasa_iva:.2f}',
        'BaseImponibleImp': _f2(conv(subtotal)),
        'ValorTotalImp': _f2(conv(total_iva)),
    }]
    if igtf > 0:
        impuestos_subtotal.append({
            'CodigoTotalImp': 'IGTF',
            'AlicuotaImp': '3.00',
            'BaseImponibleImp': _f2(conv(total_sin_igtf)),
            'ValorTotalImp': _f2(conv(igtf)),
        })

    formas_pago = []
    pagos = list(factura.pagos_detalle or [])
    if not pagos:
        for p in (factura.pagos or []):
            pagos.append(p)
    for p in pagos:
        monto = float(getattr(p, 'monto_moneda', None) or getattr(p, 'monto', 0) or 0)
        if monto <= 0:
            continue
        fp_fecha = getattr(p, 'created_at', None) or getattr(p, 'fecha', None) or fecha_emision
        fp_moneda = (getattr(p, 'moneda', None) or moneda).upper()
        if moneda_doc == 'VES':
            # Documento en bolívares: usar el equivalente Bs registrado o convertir
            monto_fp = float(getattr(p, 'monto_equivalente_ves', 0) or 0)
            if monto_fp <= 0:
                # monto ya está en Bs si la forma de pago fue en VES; si no, convertir
                monto_fp = round(monto, 2) if fp_moneda == 'VES' else conv(monto)
            fp = {
                'Descripcion': (getattr(p, 'metodo_pago', None) or 'Pago')[:100],
                'Fecha': _tfhka_fecha(fp_fecha),
                'Forma': '01',
                'Monto': _f2(monto_fp),
                'Moneda': 'VES',
                'TipoCambio': '1',
            }
        else:
            fp = {
                'Descripcion': (getattr(p, 'metodo_pago', None) or 'Pago')[:100],
                'Fecha': _tfhka_fecha(fp_fecha),
                'Forma': '01',
                'Monto': _f2(monto),
                'Moneda': fp_moneda,
                # TipoCambio convierte el monto de la forma de pago a la moneda
                # del documento: misma moneda => 1; Bs->USD => tasa vigente
                'TipoCambio': ('1' if fp_moneda == moneda
                               else (f'{tasa_bcv:.2f}' if tasa_bcv > 0 else '1')),
            }
        formas_pago.append(fp)
    if not formas_pago and total_pagar > 0:
        # Factura a crédito sin pagos registrados: se reporta la forma pendiente
        fp = {
            'Descripcion': 'Credito',
            'Fecha': _tfhka_fecha(fecha_emision),
            'Forma': '99',
            'Monto': _f2(conv(total_pagar)),
            'Moneda': moneda_doc,
            'TipoCambio': '1',
        }
        formas_pago.append(fp)

    totales = {
        'NroItems': str(len(detalles)),
        'MontoGravadoTotal': _f2(conv(subtotal)),
        'MontoExentoTotal': '0.00',
        'Subtotal': _f2(conv(subtotal)),
        'TotalIVA': _f2(conv(total_iva)),
        'MontoTotalConIVA': _f2(conv(total_sin_igtf)),
        'TotalAPagar': _f2(conv(total_pagar)),
        'ImpuestosSubtotal': impuestos_subtotal,
        'FormasPago': formas_pago,
    }
    if igtf > 0:
        totales['TotalIGTF'] = _f2(conv(igtf))

    # TFHKA exige TotalesOtraMoneda cuando la moneda global no es Bs
    totales_otra_moneda = None
    if moneda_doc != 'VES':
        totales_otra_moneda = {k: v for k, v in totales.items()
                               if k != 'FormasPago'}
        totales_otra_moneda['Moneda'] = moneda
        # Al espejar la misma moneda del documento el factor debe ser 1:
        # TFHKA valida que los montos de TotalesOtraMoneda sean Totales/TipoCambio
        totales_otra_moneda['TipoCambio'] = '1'

    info_adicional = []
    if factura.numero_control:
        info_adicional.append({'Campo': 'NumeroControl', 'Valor': str(factura.numero_control)})
    if factura.observaciones:
        info_adicional.append({'Campo': 'Observaciones', 'Valor': str(factura.observaciones)[:500]})

    documento = {
        'Encabezado': {
            'IdentificacionDocumento': identificacion,
            'Comprador': comprador,
            'Totales': totales,
        },
        'DetallesItems': detalles,
    }
    if totales_otra_moneda:
        documento['Encabezado']['TotalesOtraMoneda'] = totales_otra_moneda
    if info_adicional:
        documento['InfoAdicional'] = info_adicional
    return {'DocumentoElectronico': documento}


def _tfhka_autenticar(base_url, usuario, clave):
    resp = requests.post(
        f'{base_url}/api/Autenticacion',
        json={'usuario': usuario, 'clave': clave}, timeout=TFHKA_TIMEOUT)
    data = resp.json() if resp.content else {}
    token = data.get('token')
    if resp.status_code == 200 and data.get('codigo') == 200 and token:
        return token, None
    return None, (data.get('mensaje') or f'HTTP {resp.status_code}')


def _emitir_tfhka(factura, cfg, payload_preparado):
    """Emite la factura contra THE FACTORY HKA y devuelve el resultado."""
    usuario, clave = _tfhka_credenciales(cfg)
    if not usuario or not clave:
        return {'estado': 'rechazada', 'respuesta': {
            'error': 'Credenciales TFHKA no configuradas (token_api_facturacion).'}}
    base_url = _tfhka_base_url(cfg)
    documento = _tfhka_documento(factura, cfg)

    token, error = _tfhka_autenticar(base_url, usuario, clave)
    if error:
        return {'estado': 'rechazada', 'respuesta': {'error': f'Autenticación TFHKA: {error}'}}

    try:
        resp = requests.post(
            f'{base_url}/api/Emision', json=documento,
            headers={'Content-Type': 'application/json',
                     'Authorization': f'Bearer {token}'},
            timeout=TFHKA_TIMEOUT)
    except Exception as exc:
        return {'estado': 'rechazada', 'respuesta': {'error': str(exc)}}
    try:
        data = resp.json() if resp.content else {}
    except Exception:
        data = {'http_status': resp.status_code, 'texto': (resp.text or '')[:500]}

    codigo = str(data.get('codigo') or '')
    mensaje = data.get('mensaje') or ''
    resultado = data.get('resultado') or {}
    if resp.status_code == 200 and codigo == '200':
        estado = 'enviada'
        referencia = (resultado.get('numeroControl')
                      or resultado.get('numeroDocumento')
                      or payload_preparado.get('transaccion_id'))
    elif codigo == '201':
        estado = 'enviada'
        mensaje = mensaje or 'Documento duplicado; se devuelve el original.'
        referencia = (resultado.get('numeroControl')
                      or resultado.get('numeroDocumento')
                      or payload_preparado.get('transaccion_id'))
    else:
        estado = 'rechazada'
        referencia = None
    return {
        'estado': estado,
        'mensaje': mensaje or None,
        'respuesta': {'codigo': codigo, 'mensaje': mensaje,
                      'validaciones': data.get('validaciones'),
                      'resultado': resultado,
                      'payload_tfhka': documento},
        'transaccion_id': payload_preparado.get('transaccion_id'),
        'referencia': referencia,
    }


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
    fe_referencia = None

    if not cfg.habilitar_facturacion_electronica:
        estado = 'desactivada'
    elif 'tfhka' in proveedor or 'factory' in proveedor:
        resultado = _emitir_tfhka(factura, cfg, payload)
        estado = resultado['estado']
        mensaje = resultado.get('mensaje')
        respuesta = resultado.get('respuesta')
        fe_referencia = resultado.get('referencia')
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

    if 'payload_tfhka' in (respuesta or {}):
        payload = respuesta['payload_tfhka']

    factura.fe_estado = estado
    factura.fe_payload = json.dumps(payload, ensure_ascii=False)
    if estado == 'enviada':
        factura.fe_enviada_at = datetime.utcnow()
        factura.fe_referencia = fe_referencia or (respuesta or {}).get('id') or \
            (respuesta or {}).get('numero') or payload.get('transaccion_id')
    try:
        from app import db
        db.session.commit()
    except Exception:
        pass
    return {'estado': estado, 'mensaje': mensaje, 'respuesta': respuesta,
            'transaccion_id': payload.get('transaccion_id')}


def descargar_archivo_tfhka(factura, tipo='pdf'):
    """Descarga el documento emitido desde TFHKA (pdf/xml/json).

    Devuelve (contenido_bytes, error). tipo se normaliza a minúsculas.
    """
    cfg = _cfg()
    usuario, clave = _tfhka_credenciales(cfg)
    if not usuario or not clave:
        return None, 'Credenciales TFHKA no configuradas.'
    base_url = _tfhka_base_url(cfg)
    token, error = _tfhka_autenticar(base_url, usuario, clave)
    if error:
        return None, f'Autenticación TFHKA: {error}'
    tipo = (tipo or 'pdf').lower()
    if tipo not in ('pdf', 'xml', 'json'):
        tipo = 'pdf'
    try:
        resp = requests.post(
            f'{base_url}/api/DescargaArchivo',
            json={'tipoDocumento': '01',
                  'numeroDocumento': _tfhka_numero_documento(factura),
                  'serie': '', 'tipoArchivo': tipo},
            headers={'Content-Type': 'application/json',
                     'Authorization': f'Bearer {token}'},
            timeout=TFHKA_TIMEOUT)
        data = resp.json() if resp.content else {}
    except Exception as exc:
        return None, str(exc)
    archivo = data.get('archivo')
    if data.get('codigo') == '200' and archivo:
        import base64
        try:
            return base64.b64decode(archivo), None
        except Exception:
            return archivo.encode('utf-8'), None
    return None, (data.get('mensaje') or 'Archivo no disponible.')


def consultar_estado_tfhka(factura):
    """Consulta el estado del documento en TFHKA (/api/EstadoDocumento)."""
    cfg = _cfg()
    usuario, clave = _tfhka_credenciales(cfg)
    if not usuario or not clave:
        return None, 'Credenciales TFHKA no configuradas.'
    base_url = _tfhka_base_url(cfg)
    token, error = _tfhka_autenticar(base_url, usuario, clave)
    if error:
        return None, f'Autenticación TFHKA: {error}'
    try:
        resp = requests.post(
            f'{base_url}/api/EstadoDocumento',
            json={'tipoDocumento': '01',
                  'numeroDocumento': _tfhka_numero_documento(factura),
                  'serie': ''},
            headers={'Content-Type': 'application/json',
                     'Authorization': f'Bearer {token}'},
            timeout=TFHKA_TIMEOUT)
        return resp.json() if resp.content else {}, None
    except Exception as exc:
        return None, str(exc)


def vista_resumen(factura):
    """Resumen FE para plantillas."""
    return {
        'estado': factura.fe_estado,
        'referencia': factura.fe_referencia,
        'enviada_at': (factura.fe_enviada_at.strftime('%d/%m/%Y %H:%M')
                       if factura.fe_enviada_at else None),
    }
