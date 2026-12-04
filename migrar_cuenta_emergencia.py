"""
Migración para agregar FK de emergencia_id en CuentaPorCobrar
Esto permite filtrar cargos por emergencia específica
"""
import os
import sys
from app import app, db

def migrar():
    with app.app_context():
        try:
            print("Iniciando migración de FK de emergencia en CuentaPorCobrar...")

            # Usar SQLAlchemy para ejecutar SQL directo
            engine = db.engine

            # Verificar si la columna ya existe
            inspector = db.inspect(engine)
            columnas_cuenta = [col['name'] for col in inspector.get_columns('cuenta_por_cobrar')]
            if 'emergencia_id' not in columnas_cuenta:
                print("Agregando columna emergencia_id a tabla cuenta_por_cobrar...")
                with engine.connect() as conn:
                    conn.execute(db.text("ALTER TABLE cuenta_por_cobrar ADD COLUMN emergencia_id INTEGER"))
                    conn.commit()
                print("OK - Columna emergencia_id agregada a cuenta_por_cobrar")
            else:
                print("OK - Columna emergencia_id ya existe en cuenta_por_cobrar")

            # Intentar actualizar cargos existentes basándonos en el concepto
            print("\nActualizando cargos existentes con emergencia_id...")
            with engine.connect() as conn:
                # Para SQLite, usamos una aproximación diferente
                # Extraer el número de emergencia del concepto
                cargos = conn.execute(db.text("""
                    SELECT id, concepto FROM cuenta_por_cobrar
                    WHERE emergencia_id IS NULL
                    AND concepto LIKE '%Emergencia #%'
                """)).fetchall()

                actualizados = 0
                for cargo in cargos:
                    # Extraer número después de '#'
                    import re
                    match = re.search(r'Emergencia #(\d+)', cargo[1])
                    if match:
                        emergencia_num = int(match.group(1))
                        conn.execute(db.text("""
                            UPDATE cuenta_por_cobrar
                            SET emergencia_id = :emergencia_id
                            WHERE id = :cargo_id
                        """), {'emergencia_id': emergencia_num, 'cargo_id': cargo[0]})
                        actualizados += 1

                conn.commit()
                print(f"OK - {actualizados} cargos actualizados")

            print("\nMigracion completada exitosamente!")

        except Exception as e:
            print(f"\nError durante la migración: {e}")
            raise

if __name__ == '__main__':
    migrar()
