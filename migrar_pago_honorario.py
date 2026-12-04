"""
Migración para crear la tabla de pagos de honorarios
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de tabla de pagos de honorarios...")

            engine = db.engine
            inspector = db.inspect(engine)

            # Verificar si la tabla ya existe
            tablas = inspector.get_table_names()
            if 'pago_honorario' in tablas:
                print("OK - La tabla pago_honorario ya existe")
                return

            # Crear la tabla
            from app import PagoHonorario
            db.create_all()
            print("OK - Tabla pago_honorario creada exitosamente")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
