"""
Generador de claves de licencia para DimaClinic (uso del VENDOR, no del cliente).

Uso:
    python generar_licencia.py --cliente "Clinica XYZ" --plan profesional \
        --dias 365 [--vencimiento 2027-01-31] [--maquina XXXX] [--notas "..."]

Opciones:
    --maquina   Huella del equipo del cliente (opcional; si se omite la licencia
                se vincula a la primera máquina que la active).
                El cliente puede ver su ID en /licencia.

Requisitos: usa el secreto de firma almacenado en la BD del cliente
(tabla licencia_config). Para generar claves de forma gráfica usa
vendor_tool.py, que se conecta a la BD y gestiona todo.
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Evitar iniciar el servidor al importar app.py: solo necesitamos las funciones
os.environ.setdefault('WERKZEUG_RUN_MAIN', 'true')

from app import app, generar_clave_licencia  # noqa: E402


def main():
    p = argparse.ArgumentParser(description='Generar clave de licencia DimaClinic')
    p.add_argument('--cliente', required=True, help='Nombre del cliente')
    p.add_argument('--plan', default='estandar',
                   choices=['trial', 'basico', 'profesional', 'empresarial'])
    p.add_argument('--dias', type=int, default=365, help='Días de vigencia desde hoy')
    p.add_argument('--vencimiento', help='Fecha de vencimiento YYYY-MM-DD (tiene prioridad sobre --dias)')
    p.add_argument('--maquina', help='Huella del equipo del cliente (opcional)')
    p.add_argument('--notas', default='', help='Notas internas')
    args = p.parse_args()

    from datetime import date, timedelta
    venc = (date.fromisoformat(args.vencimiento) if args.vencimiento
            else date.today() + timedelta(days=args.dias))

    # generar_clave_licencia lee el secreto desde licencia_config (requiere contexto)
    with app.app_context():
        clave = generar_clave_licencia(
            cliente=args.cliente, plan=args.plan,
            fecha_vencimiento=venc, machine=args.maquina, notas=args.notas)

    print()
    print('=' * 70)
    print('CLAVE DE LICENCIA')
    print('=' * 70)
    print(clave)
    print('=' * 70)
    print(f'Cliente:      {args.cliente}')
    print(f'Plan:         {args.plan}')
    print(f'Vencimiento:  {venc.isoformat()}')
    print(f'Máquina:      {args.maquina or "(sin vincular - se vincula al activar)"}')
    print()


if __name__ == '__main__':
    main()
