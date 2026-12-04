# -*- coding: utf-8 -*-
"""
Script de migración para el módulo de Farmacia - HistClin v1.3
Ejecutar:  python migrar_farmacia.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from app import app, db

COLUMNAS_MEDICAMENTO = [
    ("categoria",       "VARCHAR(80)"),
    ("ubicacion",       "VARCHAR(80)"),
    ("proveedor_id",    "INTEGER"),
    ("activo",          "BOOLEAN DEFAULT 1"),
]

SQL_MOVIMIENTO_INVENTARIO = """
CREATE TABLE IF NOT EXISTS movimiento_inventario (
    id               INTEGER      PRIMARY KEY AUTOINCREMENT,
    medicamento_id   INTEGER      NOT NULL,
    tipo             VARCHAR(20)  NOT NULL,
    cantidad         INTEGER      NOT NULL,
    stock_anterior   INTEGER,
    stock_nuevo      INTEGER,
    motivo           VARCHAR(200),
    referencia       VARCHAR(100),
    usuario_id       INTEGER,
    fecha            DATETIME     DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(medicamento_id) REFERENCES medicamento(id),
    FOREIGN KEY(usuario_id) REFERENCES usuario(id)
);
"""

SQL_DESPACHO_MEDICAMENTO = """
CREATE TABLE IF NOT EXISTS despacho_medicamento (
    id               INTEGER      PRIMARY KEY AUTOINCREMENT,
    numero_despacho  VARCHAR(20)  UNIQUE NOT NULL,
    paciente_id      INTEGER      NOT NULL,
    medico_id        INTEGER,
    medicamento_id   INTEGER      NOT NULL,
    cantidad         INTEGER      NOT NULL,
    precio_unitario  FLOAT        DEFAULT 0.0,
    total            FLOAT        DEFAULT 0.0,
    indicaciones     TEXT,
    estado           VARCHAR(20)  DEFAULT 'despachado',
    despachado_por_id INTEGER,
    fecha            DATETIME     DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(paciente_id) REFERENCES paciente(id),
    FOREIGN KEY(medico_id) REFERENCES medico(id),
    FOREIGN KEY(medicamento_id) REFERENCES medicamento(id),
    FOREIGN KEY(despachado_por_id) REFERENCES usuario(id)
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
        print("\n[1/3] Creando tablas con SQLAlchemy (create_all)...")
        # Esto creará las tablas nuevas definidas en los modelos
        db.create_all()
        print("      Hecho.\n")

        engine = db.engine
        raw = engine.raw_connection()
        try:
            print("[2/3] Verificando columnas en tabla 'medicamento'...")
            for col, typ in COLUMNAS_MEDICAMENTO:
                agregar_columna_si_no_existe(raw, "medicamento", col, typ)

            print("\n[3/3] Asegurando tablas movimiento_inventario y despacho_medicamento...")
            raw.execute(SQL_MOVIMIENTO_INVENTARIO)
            raw.execute(SQL_DESPACHO_MEDICAMENTO)
            raw.commit()
            print("      Hecho.")
        finally:
            raw.close()

    print("\n[EXITOSO] Migración de Farmacia completada.")
    print("  Inicia la app: python app.py")
    print("  Luego navega: http://127.0.0.1:5000/farmacia\n")

if __name__ == '__main__':
    migrar()
