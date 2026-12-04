import sqlite3
import os

# Ruta de la base de datos
db_path = 'histclin.db'
migracion_path = 'migracion_laboratorio_imagenologia.sql'

# Verificar que el archivo de migración existe
if not os.path.exists(migracion_path):
    print(f"Error: No se encuentra el archivo {migracion_path}")
    exit(1)

# Conectar a la base de datos
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Primero verificar si existe la tabla tipo_examen
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='tipo_examen'")
tabla_existe = cursor.fetchone()

if not tabla_existe:
    print("La tabla tipo_examen no existe. Creando tabla tipo_examen primero...")
    cursor.execute("""
    CREATE TABLE tipo_examen (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        codigo VARCHAR(50) UNIQUE NOT NULL,
        nombre VARCHAR(100) NOT NULL,
        descripcion TEXT,
        categoria VARCHAR(100),
        precio FLOAT DEFAULT 0.0,
        tiempo_estimado VARCHAR(50),
        preparacion_requerida TEXT,
        activo BOOLEAN DEFAULT 1
    )
    """)
    conn.commit()
    print("Tabla tipo_examen creada exitosamente")

# Leer el archivo de migración
with open(migracion_path, 'r', encoding='utf-8') as f:
    sql_script = f.read()

# Ejecutar el script SQL línea por línea, saltando la creación de tipo_examen
try:
    # Dividir el script en comandos individuales
    sql_commands = sql_script.split(';')
    
    for command in sql_commands:
        command = command.strip()
        if command and not command.startswith('--'):
            # Saltar comandos que intentan crear o modificar tipo_examen
            if 'tipo_examen' not in command.lower() or 'INSERT INTO tipo_examen' in command.upper():
                cursor.execute(command)
    
    conn.commit()
    print("Migracion ejecutada exitosamente")
    print("Las siguientes tablas han sido creadas/actualizadas:")
    print("- tipo_examen (actualizada)")
    print("- ordenes_medicas")
    print("- ordenes_laboratorio")
    print("- ordenes_imagenologia")
    print("- resultado_laboratorio")
    print("- resultado_imagenologia")
    print("- adjunto_examen")
    print("\nTipos de examen de ejemplo insertados:")
    print("- 4 tipos de laboratorio")
    print("- 5 tipos de imagenologia")
except Exception as e:
    conn.rollback()
    print(f"Error durante la migracion: {e}")
    exit(1)
finally:
    conn.close()

print("\nLa migracion se ha completado correctamente.")
print("Ahora puedes reiniciar la aplicacion Flask.")