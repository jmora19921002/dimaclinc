import sqlite3

# Conectar a la base de datos correcta (instance/medisoft.db)
conn = sqlite3.connect('instance/medisoft.db')
cursor = conn.cursor()

print("Iniciando migracion corregida...")

# 0. Verificar si existe la tabla tipo_examen, si no, crearla
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='tipo_examen'")
tabla_existe = cursor.fetchone()

if not tabla_existe:
    print("La tabla tipo_examen no existe. Creandola...")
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
    print("Tabla tipo_examen creada")
else:
    print("La tabla tipo_examen ya existe")

# 1. Modificar tabla tipo_examen para agregar campos nuevos
try:
    cursor.execute("ALTER TABLE tipo_examen ADD COLUMN servicio VARCHAR(20) DEFAULT 'laboratorio'")
    print("Campo 'servicio' agregado a tipo_examen")
except sqlite3.OperationalError as e:
    if "duplicate column name" in str(e):
        print("Campo 'servicio' ya existe en tipo_examen")
    else:
        print(f"Error agregando servicio: {e}")

try:
    cursor.execute("ALTER TABLE tipo_examen ADD COLUMN rangos_referencia TEXT")
    print("Campo 'rangos_referencia' agregado a tipo_examen")
except sqlite3.OperationalError as e:
    if "duplicate column name" in str(e):
        print("Campo 'rangos_referencia' ya existe en tipo_examen")
    else:
        print(f"Error agregando rangos_referencia: {e}")

try:
    cursor.execute("ALTER TABLE tipo_examen ADD COLUMN parametros TEXT")
    print("Campo 'parametros' agregado a tipo_examen")
except sqlite3.OperationalError as e:
    if "duplicate column name" in str(e):
        print("Campo 'parametros' ya existe en tipo_examen")
    else:
        print(f"Error agregando parametros: {e}")

# 2. Crear tabla ordenes_medicas
cursor.execute("""
CREATE TABLE IF NOT EXISTS ordenes_medicas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    medico_solicitante_id INTEGER NOT NULL,
    fecha_solicitud DATETIME DEFAULT CURRENT_TIMESTAMP,
    prioridad VARCHAR(20) DEFAULT 'normal',
    origen_paciente VARCHAR(20) DEFAULT 'interno',
    motivo TEXT NOT NULL,
    observaciones TEXT,
    estado VARCHAR(20) DEFAULT 'solicitado',
    servicio_origen VARCHAR(50),
    servicio_origen_id INTEGER,
    orden_medica_externa VARCHAR(200),
    fecha_validacion DATETIME,
    validado_por_id INTEGER,
    tipo_servicio VARCHAR(20),
    FOREIGN KEY (paciente_id) REFERENCES paciente(id),
    FOREIGN KEY (medico_solicitante_id) REFERENCES medico(id),
    FOREIGN KEY (validado_por_id) REFERENCES usuario(id)
)
""")
print("Tabla ordenes_medicas creada")

# 3. Crear tabla ordenes_laboratorio
cursor.execute("""
CREATE TABLE IF NOT EXISTS ordenes_laboratorio (
    id INTEGER PRIMARY KEY,
    tipo_examen_id INTEGER NOT NULL,
    bioanalista_id INTEGER,
    fecha_toma_muestra DATETIME,
    tipo_muestra VARCHAR(50),
    FOREIGN KEY (id) REFERENCES ordenes_medicas(id),
    FOREIGN KEY (tipo_examen_id) REFERENCES tipo_examen(id),
    FOREIGN KEY (bioanalista_id) REFERENCES bioanalista(id)
)
""")
print("Tabla ordenes_laboratorio creada")

# 4. Crear tabla ordenes_imagenologia
cursor.execute("""
CREATE TABLE IF NOT EXISTS ordenes_imagenologia (
    id INTEGER PRIMARY KEY,
    tipo_examen_id INTEGER NOT NULL,
    tecnico_id INTEGER,
    fecha_estudio DATETIME,
    area_cuerpo VARCHAR(100),
    contraste BOOLEAN DEFAULT 0,
    FOREIGN KEY (id) REFERENCES ordenes_medicas(id),
    FOREIGN KEY (tipo_examen_id) REFERENCES tipo_examen(id),
    FOREIGN KEY (tecnico_id) REFERENCES enfermera(id)
)
""")
print("Tabla ordenes_imagenologia creada")

# 5. Crear tabla resultado_laboratorio
cursor.execute("""
CREATE TABLE IF NOT EXISTS resultado_laboratorio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_laboratorio_id INTEGER NOT NULL,
    parametro VARCHAR(100) NOT NULL,
    valor VARCHAR(100) NOT NULL,
    unidad VARCHAR(20),
    rango_referencia VARCHAR(100),
    valor_normal VARCHAR(100),
    observaciones TEXT,
    anormal BOOLEAN DEFAULT 0,
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (orden_laboratorio_id) REFERENCES ordenes_laboratorio(id)
)
""")
print("Tabla resultado_laboratorio creada")

# 6. Crear tabla resultado_imagenologia
cursor.execute("""
CREATE TABLE IF NOT EXISTS resultado_imagenologia (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_imagenologia_id INTEGER NOT NULL,
    informe_radiologico TEXT NOT NULL,
    hallazgos TEXT,
    conclusion TEXT,
    tecnica_utilizada VARCHAR(100),
    radiologo_id INTEGER,
    fecha_informe DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (orden_imagenologia_id) REFERENCES ordenes_imagenologia(id),
    FOREIGN KEY (radiologo_id) REFERENCES medico(id)
)
""")
print("Tabla resultado_imagenologia creada")

# 7. Crear tabla adjunto_examen
cursor.execute("""
CREATE TABLE IF NOT EXISTS adjunto_examen (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    orden_imagenologia_id INTEGER NOT NULL,
    nombre_archivo VARCHAR(200) NOT NULL,
    ruta_archivo VARCHAR(500) NOT NULL,
    tipo_archivo VARCHAR(50),
    tamano_bytes INTEGER,
    descripcion TEXT,
    fecha_subida DATETIME DEFAULT CURRENT_TIMESTAMP,
    subido_por_id INTEGER,
    FOREIGN KEY (orden_imagenologia_id) REFERENCES ordenes_imagenologia(id),
    FOREIGN KEY (subido_por_id) REFERENCES usuario(id)
)
""")
print("Tabla adjunto_examen creada")

# 8. Insertar tipos de examen de laboratorio
tipos_laboratorio = [
    ('HEMO', 'Hemograma Completo', 'Analisis completo de sangre', 'Hematologia', 'laboratorio', 150.00, '1 hora', 'Ayuno 8 horas', '{"hemoglobina": {"min": 12, "max": 16, "unidad": "g/dL", "valor_normal": "13-15"}, "hematocrito": {"min": 37, "max": 47, "unidad": "%", "valor_normal": "40-45"}, "leucocitos": {"min": 4000, "max": 11000, "unidad": "mm³", "valor_normal": "5000-10000"}, "plaquetas": {"min": 150000, "max": 400000, "unidad": "mm³", "valor_normal": "200000-350000"}}', '["hemoglobina", "hematocrito", "leucocitos", "plaquetas"]'),
    ('GLUC', 'Glucosa en Sangre', 'Nivel de glucosa en sangre', 'Bioquimica', 'laboratorio', 80.00, '30 minutos', 'Ayuno 8 horas', '{"glucosa": {"min": 70, "max": 100, "unidad": "mg/dL", "valor_normal": "80-95"}}', '["glucosa"]'),
    ('UREA', 'Urea en Sangre', 'Nivel de urea en sangre', 'Bioquimica', 'laboratorio', 60.00, '30 minutos', 'Sin preparacion especial', '{"urea": {"min": 10, "max": 50, "unidad": "mg/dL", "valor_normal": "15-40"}}', '["urea"]'),
    ('CREA', 'Creatinina', 'Nivel de creatinina en sangre', 'Bioquimica', 'laboratorio', 70.00, '30 minutos', 'Sin preparacion especial', '{"creatinina": {"min": 0.5, "max": 1.2, "unidad": "mg/dL", "valor_normal": "0.7-1.0"}}', '["creatinina"]')
]

for tipo in tipos_laboratorio:
    try:
        cursor.execute("""
        INSERT INTO tipo_examen (codigo, nombre, descripcion, categoria, servicio, precio, tiempo_estimado, preparacion_requerida, rangos_referencia, parametros, activo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, tipo)
        print(f"Tipo de examen {tipo[0]} insertado")
    except sqlite3.IntegrityError:
        print(f"Tipo de examen {tipo[0]} ya existe, omitiendo")

# 9. Insertar tipos de examen de imagenologia
tipos_imagenologia = [
    ('RX_TORAX', 'Radiografia de Torax', 'Estudio radiologico del torax', 'Radiologia', 'imagenologia', 250.00, '15 minutos', 'Sin preparacion especial', None, None),
    ('RX_ABDOMEN', 'Radiografia de Abdomen', 'Estudio radiologico del abdomen', 'Radiologia', 'imagenologia', 250.00, '15 minutos', 'Ayuno 4 horas', None, None),
    ('TC_CRANEO', 'Tomografia de Craneo', 'Estudio tomografico del craneo', 'Tomografia', 'imagenologia', 800.00, '30 minutos', 'Sin preparacion especial', None, None),
    ('ECO_ABDOMINAL', 'Ecografia Abdominal', 'Estudio ecografico del abdomen', 'Ecografia', 'imagenologia', 400.00, '20 minutos', 'Ayuno 6 horas', None, None),
    ('RMN_COLUMNA', 'Resonancia de Columna', 'Estudio de resonancia magnetica de columna', 'Resonancia', 'imagenologia', 1200.00, '45 minutos', 'Sin preparacion especial', None, None)
]

for tipo in tipos_imagenologia:
    try:
        cursor.execute("""
        INSERT INTO tipo_examen (codigo, nombre, descripcion, categoria, servicio, precio, tiempo_estimado, preparacion_requerida, rangos_referencia, parametros, activo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, tipo)
        print(f"Tipo de examen {tipo[0]} insertado")
    except sqlite3.IntegrityError:
        print(f"Tipo de examen {tipo[0]} ya existe, omitiendo")

conn.commit()
conn.close()

print("\nMigracion completada exitosamente!")
print("Ahora puedes reiniciar la aplicacion Flask.")