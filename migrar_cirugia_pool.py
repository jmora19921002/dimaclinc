"""
Migración para agregar campos de pool de médicos y enfermeras en Cirugía
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de campos de pool en Cirugía...")

            engine = db.engine
            inspector = db.inspect(engine)

            # Verificar y agregar columnas
            columnas_cirugia = [col['name'] for col in inspector.get_columns('cirugia')]

            if 'medicos_adicionales' not in columnas_cirugia:
                print("Agregando columna medicos_adicionales a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN medicos_adicionales TEXT"))
                    conn.commit()
                print("OK - Columna medicos_adicionales agregada")
            else:
                print("OK - Columna medicos_adicionales ya existe")

            if 'enfermeras_adicionales' not in columnas_cirugia:
                print("Agregando columna enfermeras_adicionales a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN enfermeras_adicionales TEXT"))
                    conn.commit()
                print("OK - Columna enfermeras_adicionales agregada")
            else:
                print("OK - Columna enfermeras_adicionales ya existe")

            print("\nMigracion completada exitosamente!")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
