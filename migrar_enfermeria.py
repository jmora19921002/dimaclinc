"""
Migración para crear las tablas del módulo de Enfermería
- RegistroSignosVitales
- EvaluacionEnfermeria
- RegistroCuracion
- AdministracionTratamiento
"""

import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), 'dimasoft.db')

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Tabla registro_signos_vitales_enfermeria
cursor.execute('''
CREATE TABLE IF NOT EXISTS registro_signos_vitales_enfermeria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    hospitalizacion_id INTEGER,
    enfermera_id INTEGER NOT NULL,
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
    presion_arterial_sistolica REAL,
    presion_arterial_diastolica REAL,
    frecuencia_cardiaca INTEGER,
    frecuencia_respiratoria INTEGER,
    temperatura REAL,
    saturacion_oxigeno REAL,
    peso REAL,
    altura REAL,
    glucosa REAL,
    observaciones TEXT,
    FOREIGN KEY (paciente_id) REFERENCES paciente(id),
    FOREIGN KEY (hospitalizacion_id) REFERENCES hospitalizacion(id),
    FOREIGN KEY (enfermera_id) REFERENCES enfermera(id)
)
''')

# Tabla evaluacion_enfermeria
cursor.execute('''
CREATE TABLE IF NOT EXISTS evaluacion_enfermeria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    hospitalizacion_id INTEGER,
    enfermera_id INTEGER NOT NULL,
    fecha_evaluacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    nivel_conciencia VARCHAR(50),
    estado_piel TEXT,
    estado_mucosas TEXT,
    estado_respiratorio TEXT,
    estado_cardiovascular TEXT,
    estado_gastrointestinal TEXT,
    estado_genitourinario TEXT,
    estado_musculoesqueletico TEXT,
    nivel_dolor INTEGER,
    observaciones TEXT,
    FOREIGN KEY (paciente_id) REFERENCES paciente(id),
    FOREIGN KEY (hospitalizacion_id) REFERENCES hospitalizacion(id),
    FOREIGN KEY (enfermera_id) REFERENCES enfermera(id)
)
''')

# Tabla registro_curacion_enfermeria
cursor.execute('''
CREATE TABLE IF NOT EXISTS registro_curacion_enfermeria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    hospitalizacion_id INTEGER,
    enfermera_id INTEGER NOT NULL,
    fecha_curacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    localizacion_herida VARCHAR(200),
    tipo_herida VARCHAR(100),
    estado_herida VARCHAR(100),
    tamano_herida VARCHAR(100),
    tipo_curacion VARCHAR(100),
    materiales_usados TEXT,
    dolor_procedimiento INTEGER,
    observaciones TEXT,
    FOREIGN KEY (paciente_id) REFERENCES paciente(id),
    FOREIGN KEY (hospitalizacion_id) REFERENCES hospitalizacion(id),
    FOREIGN KEY (enfermera_id) REFERENCES enfermera(id)
)
''')

# Tabla administracion_tratamiento_enfermeria
cursor.execute('''
CREATE TABLE IF NOT EXISTS administracion_tratamiento_enfermeria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    hospitalizacion_id INTEGER,
    tratamiento_id INTEGER,
    medicamento_id INTEGER,
    enfermera_id INTEGER NOT NULL,
    fecha_administracion DATETIME DEFAULT CURRENT_TIMESTAMP,
    dosis VARCHAR(50),
    via_administracion VARCHAR(50),
    frecuencia VARCHAR(50),
    observaciones TEXT,
    reacciones_adversas TEXT,
    FOREIGN KEY (paciente_id) REFERENCES paciente(id),
    FOREIGN KEY (hospitalizacion_id) REFERENCES hospitalizacion(id),
    FOREIGN KEY (tratamiento_id) REFERENCES tratamiento(id),
    FOREIGN KEY (medicamento_id) REFERENCES medicamento(id),
    FOREIGN KEY (enfermera_id) REFERENCES enfermera(id)
)
''')

conn.commit()
conn.close()

print("Migracion de Enfermeria completada exitosamente")
print("Tablas creadas:")
print("- registro_signos_vitales_enfermeria")
print("- evaluacion_enfermeria")
print("- registro_curacion_enfermeria")
print("- administracion_tratamiento_enfermeria")
