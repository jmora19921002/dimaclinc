"""
Migración para agregar campos de síntomas y condiciones especiales a hospitalización
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de campos de hospitalización...")

            engine = db.engine
            inspector = db.inspect(engine)

            # Verificar y agregar columnas
            columnas_hospitalizacion = [col['name'] for col in inspector.get_columns('hospitalizacion')]

            if 'sintomas_ingreso' not in columnas_hospitalizacion:
                print("Agregando columna sintomas_ingreso a tabla hospitalizacion...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE hospitalizacion ADD COLUMN sintomas_ingreso TEXT"))
                    conn.commit()
                print("OK - Columna sintomas_ingreso agregada")
            else:
                print("OK - Columna sintomas_ingreso ya existe")

            if 'condiciones_especiales' not in columnas_hospitalizacion:
                print("Agregando columna condiciones_especiales a tabla hospitalizacion...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE hospitalizacion ADD COLUMN condiciones_especiales TEXT"))
                    conn.commit()
                print("OK - Columna condiciones_especiales agregada")
            else:
                print("OK - Columna condiciones_especiales ya existe")

            print("\nMigracion completada exitosamente!")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
