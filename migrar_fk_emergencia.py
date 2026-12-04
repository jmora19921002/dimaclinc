"""
Migración para agregar FKs de emergencia_id en Cirugía y Tratamiento
Esto permite rastrear desde qué emergencia vino cada procedimiento
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de FKs de emergencia...")

            # Usar SQLAlchemy para ejecutar SQL directo
            engine = db.engine

            # Verificar si las columnas ya existen en cirugia
            inspector = db.inspect(engine)
            columnas_cirugia = [col['name'] for col in inspector.get_columns('cirugia')]
            if 'emergencia_id' not in columnas_cirugia:
                print("Agregando columna emergencia_id a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN emergencia_id INTEGER"))
                    conn.commit()
                print("OK - Columna emergencia_id agregada a cirugia")
            else:
                print("OK - Columna emergencia_id ya existe en cirugia")

            # Verificar si las columnas ya existen en tratamiento
            columnas_tratamiento = [col['name'] for col in inspector.get_columns('tratamiento')]
            if 'emergencia_id' not in columnas_tratamiento:
                print("Agregando columna emergencia_id a tabla tratamiento...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE tratamiento ADD COLUMN emergencia_id INTEGER"))
                    conn.commit()
                print("OK - Columna emergencia_id agregada a tratamiento")
            else:
                print("OK - Columna emergencia_id ya existe en tratamiento")

            # Actualizar cirugías que ya tienen emergencia asociada
            print("\nActualizando cirugías existentes con emergencia_id...")
            with engine.connect() as conn:
                result = conn.execute(db.text("""
                    UPDATE cirugia
                    SET emergencia_id = (
                        SELECT e.id FROM emergencia e
                        WHERE e.cirugia_id = cirugia.id
                    )
                    WHERE emergencia_id IS NULL
                """))
                conn.commit()
                cirugias_actualizadas = result.rowcount
                print(f"OK - {cirugias_actualizadas} cirugías actualizadas")

            # Actualizar tratamientos que ya tienen emergencia asociada
            print("\nActualizando tratamientos existentes con emergencia_id...")
            with engine.connect() as conn:
                result = conn.execute(db.text("""
                    UPDATE tratamiento
                    SET emergencia_id = (
                        SELECT e.id FROM emergencia e
                        WHERE e.tratamiento_id = tratamiento.id
                    )
                    WHERE emergencia_id IS NULL
                """))
                conn.commit()
                tratamientos_actualizados = result.rowcount
                print(f"OK - {tratamientos_actualizados} tratamientos actualizados")

            print("\nMigracion completada exitosamente!")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
