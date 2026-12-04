# -*- coding: utf-8 -*-
"""
Script de migracion para el modulo de Facturacion - HistClin v1.3
Ejecutar:  python migrar_facturacion.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from app import app, db

COLUMNAS_FACTURA = [
    ("numero_factura",   "VARCHAR(20)  DEFAULT ''"),
    ("medico_id",        "INTEGER"),
    ("fecha_emision",    "DATETIME     DEFAULT CURRENT_TIMESTAMP"),
    ("fecha_vencimiento","DATE"),
    ("subtotal",         "FLOAT        DEFAULT 0.0"),
    ("descuento",        "FLOAT        DEFAULT 0.0"),
    ("impuesto",         "FLOAT        DEFAULT 16.0"),
    ("total",            "FLOAT        DEFAULT 0.0"),
    ("monto_pagado",     "FLOAT        DEFAULT 0.0"),
    ("metodo_pago",      "VARCHAR(50)  DEFAULT 'efectivo'"),
    ("creado_por_id",    "INTEGER"),
    ("fecha_registro",   "DATETIME     DEFAULT CURRENT_TIMESTAMP"),
    ("observaciones",    "TEXT"),
]

COLUMNAS_CUENTA_POR_COBRAR = [
    ("factura_id",       "INTEGER"),
    ("monto_total",      "FLOAT        DEFAULT 0.0"),
    ("monto_pendiente",  "FLOAT        DEFAULT 0.0"),
    ("fecha_vencimiento","DATE"),
]

SQL_FACTURA_ITEM = """
CREATE TABLE IF NOT EXISTS factura_item (
    id               INTEGER      PRIMARY KEY AUTOINCREMENT,
    factura_id       INTEGER      NOT NULL,
    servicio_id      INTEGER,
    descripcion      VARCHAR(200) NOT NULL,
    cantidad         FLOAT        DEFAULT 1.0,
    precio_unitario  FLOAT        NOT NULL,
    subtotal         FLOAT        NOT NULL
);
"""

SQL_PAGO = """
CREATE TABLE IF NOT EXISTS pago (
    id                    INTEGER      PRIMARY KEY AUTOINCREMENT,
    factura_id            INTEGER      NOT NULL,
    monto                 FLOAT        NOT NULL,
    fecha                 DATETIME     DEFAULT CURRENT_TIMESTAMP,
    metodo_pago           VARCHAR(50)  DEFAULT 'efectivo',
    referencia            VARCHAR(100),
    observaciones         TEXT,
    registrado_por_id     INTEGER
);
"""


def agregar_columna_si_no_existe(raw_conn, tabla, columna, tipo_sql):
    cursor = raw_conn.execute(f"PRAGMA table_info({tabla});")
    cols = [row[1] for row in cursor.fetchall()]
    if columna not in cols:
        try:
            raw_conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo_sql};")
            print(f"  [OK] {tabla}.{columna} agregado.")
        except Exception as e:
            print(f"  [!]  {tabla}.{columna} - {e}")
    else:
        print(f"  [=]  {tabla}.{columna} ya existe.")


def migrar():
    with app.app_context():
        print("\n[1/4] Creando tablas con SQLAlchemy (create_all)...")
        db.create_all()
        print("      Hecho.\n")

        engine = db.engine
        # Obtener conexion raw de SQLite
        raw = engine.raw_connection()
        try:
            print("[2/4] Verificando columnas en tabla 'factura'...")
            for col, typ in COLUMNAS_FACTURA:
                agregar_columna_si_no_existe(raw, "factura", col, typ)

            print("\n[3/4] Verificando columnas en tabla 'cuenta_por_cobrar'...")
            for col, typ in COLUMNAS_CUENTA_POR_COBRAR:
                agregar_columna_si_no_existe(raw, "cuenta_por_cobrar", col, typ)

            print("\n[4/4] Creando tablas factura_item y pago si no existen...")
            raw.execute(SQL_FACTURA_ITEM)
            raw.execute(SQL_PAGO)
            raw.commit()
            print("      Hecho.")
        finally:
            raw.close()

    print("\n[EXITOSO] Migracion de Facturacion completada.")
    print("  Inicia la app: python app.py")
    print("  Luego navega: http://127.0.0.1:5000/facturacion\n")


if __name__ == '__main__':
    migrar()
