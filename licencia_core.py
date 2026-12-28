"""
Núcleo de licenciamiento DimaClinic — sin dependencias de Flask.

Lo comparten el sistema (app.py) y la herramienta del vendor (vendor_tool.py)
para que las claves firmadas validen en cualquier instalación.

Formato de clave:  DIMA1.<payload_b64url>.<firma_b64url>
  payload = JSON {c: cliente, p: plan, i: emision, v: vencimiento, m: maquina, n: nonce}
  firma   = HMAC-SHA256(secret, payload_b64url)

El `secret` NO está en el código: vive en la tabla `licencia_config` de la BD
del cliente. La herramienta vendor lo lee/escribe al conectarse a esa BD.
"""
import base64
import hashlib
import hmac
import json
import platform
import uuid
from datetime import date, timedelta

PREFIJO = 'DIMA1'


def b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip('=')


def b64url_decode(s: str) -> bytes:
    s += '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s.encode())


def machine_fingerprint() -> str:
    """Huella del equipo: hostname + MAC + arquitectura. Estable entre reinicios."""
    try:
        raw = '|'.join([platform.node() or '',
                        hex(uuid.getnode()),
                        platform.machine() or ''])
    except Exception:
        raw = 'unknown'
    return hashlib.sha256(raw.encode()).hexdigest()[:24].upper()


def _firmar(payload_b64: str, secret: str) -> str:
    return b64url_encode(hmac.new(secret.encode(), payload_b64.encode(),
                                  hashlib.sha256).digest())


def generar_clave(cliente, plan='estandar', fecha_emision=None,
                  fecha_vencimiento=None, machine=None, notas='',
                  secret=None, nonce=None):
    """Genera una clave de licencia firmada."""
    if secret is None:
        raise ValueError('Se requiere el secreto de licencia (licencia_config.secret)')
    hoy = fecha_emision or date.today()
    payload = {
        'c': cliente,
        'p': plan,
        'i': (hoy if isinstance(hoy, date) else date.today()).isoformat()
             if not isinstance(hoy, str) else hoy,
        'v': (fecha_vencimiento or (date.today() + timedelta(days=365))).isoformat(),
        'm': machine or '',
        'n': nonce or hashlib.sha256(
            f'{cliente}{date.today().isoformat()}{uuid.uuid4()}'.encode()
        ).hexdigest()[:12],
    }
    payload_b64 = b64url_encode(
        json.dumps(payload, separators=(',', ':'), sort_keys=True).encode())
    return f'{PREFIJO}.{payload_b64}.{_firmar(payload_b64, secret)}'


def parsear_clave(clave, secret):
    """Valida formato y firma. Devuelve (payload_dict, error_str)."""
    clave = (clave or '').strip()
    partes = clave.split('.')
    if len(partes) != 3 or partes[0] != PREFIJO:
        return None, 'Formato de clave inválido. Debe ser DIMA1.xxxx.yyyy'
    _, payload_b64, firma_b64 = partes
    if not hmac.compare_digest(firma_b64, _firmar(payload_b64, secret)):
        return None, 'La firma de la licencia no es válida para esta instalación.'
    try:
        payload = json.loads(b64url_decode(payload_b64))
    except Exception:
        return None, 'El contenido de la licencia está corrupto.'
    return payload, None
