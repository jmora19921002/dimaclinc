import sqlite3
import os

# Verificar qué bases de datos existen
print("Verificando bases de datos existentes:")
for archivo in os.listdir('.'):
    if archivo.endswith('.db'):
        print(f"- {archivo}")

print("\n--- Verificando medisoft.db ---")
# Conectar a la base de datos correcta
conn = sqlite3.connect('medisoft.db')
cursor = conn.cursor()

# Obtener todas las tablas
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tablas = cursor.fetchall()

print("Tablas existentes en medisoft.db:")
for tabla in tablas:
    print(f"- {tabla[0]}")

# Verificar específicamente si existen las tablas necesarias
tablas_necesarias = ['ordenes_medicas', 'ordenes_laboratorio', 'ordenes_imagenologia', 'tipo_examen']
print("\nVerificacion de tablas necesarias:")
for tabla in tablas_necesarias:
    existe = any(t[0] == tabla for t in tablas)
    print(f"- {tabla}: {'EXISTS' if existe else 'NOT FOUND'}")

conn.close()

print("\n--- Verificando histclin.db ---")
# También verificar histclin.db
conn2 = sqlite3.connect('histclin.db')
cursor2 = conn2.cursor()

cursor2.execute("SELECT name FROM sqlite_master WHERE type='table'")
tablas2 = cursor2.fetchall()

print("Tablas existentes en histclin.db:")
for tabla in tablas2:
    print(f"- {tabla[0]}")

conn2.close()