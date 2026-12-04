"""
Migración para crear la tabla de radiólogos
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de tabla de radiólogos...")

            engine = db.engine
            inspector = db.inspect(engine)

            # Verificar si la tabla ya existe
            tablas = inspector.get_table_names()
            if 'radiologo' in tablas:
                print("OK - La tabla radiologo ya existe")
                return

            # Crear la tabla
            from app import Radiologo
            db.create_all()
            print("OK - Tabla radiologo creada exitosamente")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
