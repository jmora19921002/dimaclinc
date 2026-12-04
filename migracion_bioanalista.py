import sqlite3

# Conectar a la base de datos correcta
conn = sqlite3.connect('instance/medisoft.db')
cursor = conn.cursor()

print("Iniciando migracion para ampliar tabla bioanalista...")

# Verificar si existe la tabla bioanalista
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='bioanalista'")
tabla_existe = cursor.fetchone()

if tabla_existe:
    print("Tabla bioanalista existe, agregando nuevos campos...")
    
    # Agregar nuevos campos uno por uno
    campos_nuevos = [
        ("activo", "BOOLEAN DEFAULT 1"),
        ("cedula", "VARCHAR(20)"),
        ("fecha_nacimiento", "DATE"),
        ("genero", "VARCHAR(10)"),
        ("telefono_secundario", "VARCHAR(20)"),
        ("licencia", "VARCHAR(50)"),
        ("universidad", "VARCHAR(100)"),
        ("anio_graduacion", "INTEGER"),
        ("experiencia_anos", "INTEGER"),
        ("horario", "VARCHAR(200)"),
        ("areas_especializacion", "TEXT"),
        ("certificaciones", "TEXT"),
        ("fecha_contratacion", "DATE"),
        ("tipo_contrato", "VARCHAR(50)"),
        ("turno", "VARCHAR(50)"),
        ("sueldo", "FLOAT"),
        ("observaciones", "TEXT")
    ]
    
    for campo, tipo in campos_nuevos:
        try:
            cursor.execute(f"ALTER TABLE bioanalista ADD COLUMN {campo} {tipo}")
            print(f"Campo '{campo}' agregado exitosamente")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e):
                print(f"Campo '{campo}' ya existe, omitiendo")
            else:
                print(f"Error agregando campo '{campo}': {e}")
    
    conn.commit()
    print("Migracion completada exitosamente")
else:
    print("La tabla bioanalista no existe. Se creara cuando se registre el primer bioanalista.")

conn.close()