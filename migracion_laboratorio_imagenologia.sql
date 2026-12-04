-- Migración para Laboratorio e Imagenología
-- Ejecutar este script para crear las nuevas tablas y modificar las existentes

-- 1. Modificar tabla TipoExamen para agregar campos de servicio y rangos de referencia
ALTER TABLE tipo_examen ADD COLUMN servicio VARCHAR(20) DEFAULT 'laboratorio';
ALTER TABLE tipo_examen ADD COLUMN rangos_referencia TEXT;
ALTER TABLE tipo_examen ADD COLUMN parametros TEXT;

-- 2. Crear tabla base de órdenes médicas
CREATE TABLE ordenes_medicas (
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
);

-- 3. Crear tabla de órdenes de laboratorio
CREATE TABLE ordenes_laboratorio (
    id INTEGER PRIMARY KEY,
    tipo_examen_id INTEGER NOT NULL,
    bioanalista_id INTEGER,
    fecha_toma_muestra DATETIME,
    tipo_muestra VARCHAR(50),
    FOREIGN KEY (id) REFERENCES ordenes_medicas(id),
    FOREIGN KEY (tipo_examen_id) REFERENCES tipo_examen(id),
    FOREIGN KEY (bioanalista_id) REFERENCES bioanalista(id)
);

-- 4. Crear tabla de órdenes de imagenología
CREATE TABLE ordenes_imagenologia (
    id INTEGER PRIMARY KEY,
    tipo_examen_id INTEGER NOT NULL,
    tecnico_id INTEGER,
    fecha_estudio DATETIME,
    area_cuerpo VARCHAR(100),
    contraste BOOLEAN DEFAULT 0,
    FOREIGN KEY (id) REFERENCES ordenes_medicas(id),
    FOREIGN KEY (tipo_examen_id) REFERENCES tipo_examen(id),
    FOREIGN KEY (tecnico_id) REFERENCES enfermera(id)
);

-- 5. Crear tabla de resultados de laboratorio
CREATE TABLE resultado_laboratorio (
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
);

-- 6. Crear tabla de resultados de imagenología
CREATE TABLE resultado_imagenologia (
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
);

-- 7. Crear tabla de adjuntos de examen
CREATE TABLE adjunto_examen (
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
);

-- 8. Crear directorio para uploads de imagenología
-- (Este paso debe ejecutarse manualmente en el sistema de archivos)
-- mkdir -p static/uploads/imagenologia

-- 9. Insertar tipos de examen de ejemplo para laboratorio
INSERT INTO tipo_examen (codigo, nombre, descripcion, categoria, servicio, precio, tiempo_estimado, preparacion_requerida, rangos_referencia, parametros, activo) VALUES
('HEMO', 'Hemograma Completo', 'Análisis completo de sangre', 'Hematología', 'laboratorio', 150.00, '1 hora', 'Ayuno 8 horas', '{"hemoglobina": {"min": 12, "max": 16, "unidad": "g/dL", "valor_normal": "13-15"}, "hematocrito": {"min": 37, "max": 47, "unidad": "%", "valor_normal": "40-45"}, "leucocitos": {"min": 4000, "max": 11000, "unidad": "mm³", "valor_normal": "5000-10000"}, "plaquetas": {"min": 150000, "max": 400000, "unidad": "mm³", "valor_normal": "200000-350000"}}', '["hemoglobina", "hematocrito", "leucocitos", "plaquetas"]', 1),
('GLUC', 'Glucosa en Sangre', 'Nivel de glucosa en sangre', 'Bioquímica', 'laboratorio', 80.00, '30 minutos', 'Ayuno 8 horas', '{"glucosa": {"min": 70, "max": 100, "unidad": "mg/dL", "valor_normal": "80-95"}}', '["glucosa"]', 1),
('UREA', 'Urea en Sangre', 'Nivel de urea en sangre', 'Bioquímica', 'laboratorio', 60.00, '30 minutos', 'Sin preparación especial', '{"urea": {"min": 10, "max": 50, "unidad": "mg/dL", "valor_normal": "15-40"}}', '["urea"]', 1),
('CREA', 'Creatinina', 'Nivel de creatinina en sangre', 'Bioquímica', 'laboratorio', 70.00, '30 minutos', 'Sin preparación especial', '{"creatinina": {"min": 0.5, "max": 1.2, "unidad": "mg/dL", "valor_normal": "0.7-1.0"}}', '["creatinina"]', 1);

-- 10. Insertar tipos de examen de ejemplo para imagenología
INSERT INTO tipo_examen (codigo, nombre, descripcion, categoria, servicio, precio, tiempo_estimado, preparacion_requerida, rangos_referencia, parametros, activo) VALUES
('RX_TORAX', 'Radiografía de Tórax', 'Estudio radiológico del tórax', 'Radiología', 'imagenologia', 250.00, '15 minutos', 'Sin preparación especial', NULL, NULL, 1),
('RX_ABDOMEN', 'Radiografía de Abdomen', 'Estudio radiológico del abdomen', 'Radiología', 'imagenologia', 250.00, '15 minutos', 'Ayuno 4 horas', NULL, NULL, 1),
('TC_CRANEO', 'Tomografía de Cráneo', 'Estudio tomográfico del cráneo', 'Tomografía', 'imagenologia', 800.00, '30 minutos', 'Sin preparación especial', NULL, NULL, 1),
('ECO_ABDOMINAL', 'Ecografía Abdominal', 'Estudio ecográfico del abdomen', 'Ecografía', 'imagenologia', 400.00, '20 minutos', 'Ayuno 6 horas', NULL, NULL, 1),
('RMN_COLUMNA', 'Resonancia de Columna', 'Estudio de resonancia magnética de columna', 'Resonancia', 'imagenologia', 1200.00, '45 minutos', 'Sin preparación especial', NULL, NULL, 1);

-- Nota: Si ya existen registros en tipo_examen, actualizar los existentes con el servicio predeterminado
UPDATE tipo_examen SET servicio = 'laboratorio' WHERE servicio IS NULL;