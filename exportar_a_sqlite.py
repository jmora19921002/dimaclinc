# -*- coding: utf-8 -*-
"""
Exporta toda la base de datos PostgreSQL actual a un archivo SQLite.

Uso:
    python exportar_a_sqlite.py [ruta_salida.db]

Por defecto genera: instance/dimaclinic_render.db

En Render se puede subir este archivo como disco persistente o usarlo como
punto de partida (DATABASE_URL=sqlite:////data/dimaclinic.db).
"""
import os
import sys
from decimal import Decimal

from sqlalchemy import create_engine, inspect, text


def _adaptar(v):
    """Convierte tipos que sqlite3 no soporta (Decimal, etc.)."""
    if isinstance(v, Decimal):
        return float(v)
    return v

# URI de origen: la misma que usa la app (PostgreSQL según .env)
from config import _construir_uri_bd

ORIGEN = _construir_uri_bd()
DESTINO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    'instance', 'dimaclinic_render.db')


def main():
    print(f'Origen : {ORIGEN.split("@")[-1] if "@" in ORIGEN else ORIGEN}')
    print(f'Destino: {DESTINO}')

    # Esquema destino: el mismo que crea la app (db.create_all)
    from app import app, db
    os.makedirs(os.path.dirname(os.path.abspath(DESTINO)), exist_ok=True)
    if os.path.exists(DESTINO):
        os.remove(DESTINO)
    engine_dest = create_engine(f'sqlite:///{DESTINO}')
    with app.app_context():
        db.metadata.create_all(engine_dest)

    eng_origen = create_engine(ORIGEN)
    insp_o = inspect(eng_origen)
    insp_d = inspect(engine_dest)
    tablas_dest = set(insp_d.get_table_names())

    total_tablas = 0
    with eng_origen.connect() as conn_o, engine_dest.connect() as conn_d:
        for tabla in insp_o.get_table_names():
            if tabla not in tablas_dest:
                print(f'  [omitida] {tabla} (no existe en el esquema destino)')
                continue
            cols_dest = {c['name'] for c in insp_d.get_columns(tabla)}
            rows = conn_o.execute(text(f'SELECT * FROM "{tabla}"')).mappings().all()
            cols = [c for c in insp_o.get_columns(tabla) if c['name'] in cols_dest]
            if not rows:
                print(f'  {tabla}: 0 filas')
                continue
            nombres = ', '.join(f'"{c["name"]}"' for c in cols)
            marcas = ', '.join(f':p{i}' for i in range(len(cols)))
            sql = f'INSERT INTO "{tabla}" ({nombres}) VALUES ({marcas})'
            datos = [{f'p{i}': _adaptar(r[c['name']]) for i, c in enumerate(cols)}
                     for r in rows]
            conn_d.execute(text(sql), datos)
            total_tablas += 1
            print(f'  {tabla}: {len(rows)} filas')
        conn_d.commit()

    print(f'\nListo: {DESTINO} ({total_tablas} tablas con datos)')
    print('Para usarlo: MOTOR_BD=sqlite  o  DATABASE_URL=sqlite:///' + DESTINO.replace(os.sep, '/'))


if __name__ == '__main__':
    main()
