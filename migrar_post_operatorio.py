"""
Migración para agregar campos de post-operatorio a cirugía
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de campos de post-operatorio a cirugía...")

            engine = db.engine
            inspector = db.inspect(engine)

            # Verificar y agregar columnas
            columnas_cirugia = [col['name'] for col in inspector.get_columns('cirugia')]

            if 'estado_post_operatorio' not in columnas_cirugia:
                print("Agregando columna estado_post_operatorio a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN estado_post_operatorio VARCHAR(50)"))
                    conn.commit()
                print("OK - Columna estado_post_operatorio agregada")
            else:
                print("OK - Columna estado_post_operatorio ya existe")

            if 'insumos_quirofano' not in columnas_cirugia:
                print("Agregando columna insumos_quirofano a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN insumos_quirofano TEXT"))
                    conn.commit()
                print("OK - Columna insumos_quirofano agregada")
            else:
                print("OK - Columna insumos_quirofano ya existe")

            if 'tratamientos_inmediatos' not in columnas_cirugia:
                print("Agregando columna tratamientos_inmediatos a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN tratamientos_inmediatos TEXT"))
                    conn.commit()
                print("OK - Columna tratamientos_inmediatos agregada")
            else:
                print("OK - Columna tratamientos_inmediatos ya existe")

            if 'observaciones_egreso' not in columnas_cirugia:
                print("Agregando columna observaciones_egreso a tabla cirugia...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cirugia ADD COLUMN observaciones_egreso TEXT"))
                    conn.commit()
                print("OK - Columna observaciones_egreso agregada")
            else:
                print("OK - Columna observaciones_egreso ya existe")

            print("\nMigracion completada exitosamente!")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
