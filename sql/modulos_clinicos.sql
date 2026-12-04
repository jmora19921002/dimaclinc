-- ============================================================================
-- DIMA CLINIC - Módulos Clínicos (Flask + MySQL 8)
--   1. Triaje y Admisión
--   2. Carnetización y Código QR de Pacientes
--   3. Pizarra Digital de Piso (Estación de Enfermería)
--
-- NOTA IMPORTANTE: el esquema existente del sistema usa nomenclatura singular
-- (paciente, cama, hospitalizacion, enfermera, medicamento, tratamiento) y las
-- tablas nuevas del blueprint (admisiones, triaje, balance_hidrico) respetan
-- los nombres plurales indicados en la especificación. Este script es
-- idempotente y puede ejecutarse sobre la base ya migrada.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1) CARNETIZACIÓN: columnas nuevas en la tabla de pacientes
--    (tabla existente -> `paciente`)
-- ----------------------------------------------------------------------------
ALTER TABLE paciente
    ADD COLUMN uuid_token     VARCHAR(64) NULL COMMENT 'Token publico para carnet QR y portal del paciente',
    ADD COLUMN grupo_sanguineo VARCHAR(10)  NULL COMMENT 'Grupo sanguineo y RH (A+, O-, ...)',
    ADD COLUMN alergias        TEXT        NULL COMMENT 'Alergias activas para alerta en carnet';

-- Token serializado para pacientes existentes (unico)
UPDATE paciente SET uuid_token = REPLACE(UUID(), '-', '') WHERE uuid_token IS NULL;

ALTER TABLE paciente
    MODIFY COLUMN uuid_token VARCHAR(64) NULL,
    ADD UNIQUE INDEX uq_paciente_uuid_token (uuid_token);

ALTER TABLE paciente
    ADD INDEX idx_paciente_grupo_sanguineo (grupo_sanguineo);

-- ----------------------------------------------------------------------------
-- 2) PIZARRA: columna de habitacion en camas (agrupacion por piso / habitacion)
-- ----------------------------------------------------------------------------
ALTER TABLE cama
    ADD COLUMN habitacion VARCHAR(30) NULL COMMENT 'Habitacion fisica (ej: 101, UCI-3)';

UPDATE cama SET habitacion = CONCAT('Hab. ', numero) WHERE habitacion IS NULL;

ALTER TABLE cama
    ADD INDEX idx_cama_piso (piso),
    ADD INDEX idx_cama_ocupada (ocupada);

-- ----------------------------------------------------------------------------
-- 3) ADMISIONES (Módulo 1 - Triaje y Admisión)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admisiones (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    paciente_id         INT NOT NULL,
    tipo_atencion       ENUM('Emergencia', 'Consulta', 'Ambulatorio') NOT NULL DEFAULT 'Consulta',
    motivo_consulta     TEXT,
    remitente           ENUM('Particular', 'Seguro', 'Empresa')       NOT NULL DEFAULT 'Particular',
    acompanante_nombre  VARCHAR(150),
    acompanante_telefono VARCHAR(30),
    estado              ENUM('En Espera', 'En Triaje', 'Atendido', 'Hospitalizado') NOT NULL DEFAULT 'En Espera',
    fecha_ingreso       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_atencion      DATETIME NULL COMMENT 'Momento en que fue atendida...',
    registrado_por      VARCHAR(100) NULL COMMENT 'Usuario del sistema que registro la admision',
    CONSTRAINT fk_admisiones_paciente
        FOREIGN KEY (paciente_id) REFERENCES paciente (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_admisiones_estado (estado),
    INDEX idx_admisiones_fecha (fecha_ingreso),
    INDEX idx_admisiones_paciente (paciente_id),
    INDEX idx_admisiones_tipo (tipo_atencion)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4) TRIAJE (Módulo 1 - signos vitales y clasificacion de Manchester)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS triaje (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    admision_id         INT UNSIGNED NOT NULL,
    enfermero_id        INT NULL COMMENT 'FK a enfermera.id (personal registrado)',
    presion_arterial    VARCHAR(20)   NULL COMMENT 'Formato sistolica/diastolica ej: 120/80',
    frecuencia_cardiaca INT           NULL COMMENT 'lpm',
    temperatura         DECIMAL(4, 1) NULL COMMENT 'grados C',
    saturacion_oxigeno  DECIMAL(4, 1) NULL COMMENT '% SpO2',
    glucemia            DECIMAL(6, 1) NULL COMMENT 'mg/dL',
    escala_dolor        TINYINT       NULL COMMENT 'Escala 0-10',
    puntaje             TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Puntaje NEWS2-lite calculado',
    nivel_urgencia      ENUM('Rojo', 'Naranja', 'Amarillo', 'Verde', 'Azul') NOT NULL DEFAULT 'Verde',
    observaciones       TEXT,
    fecha_registro      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_triaje_admision
        FOREIGN KEY (admision_id) REFERENCES admisiones (id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_triaje_enfermero
        FOREIGN KEY (enfermero_id) REFERENCES enfermera (id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_triaje_nivel (nivel_urgencia),
    INDEX idx_triaje_fecha (fecha_registro)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5) BALANCE HÍDRICO (Módulo 3 - Pizarra Digital de Piso)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS balance_hidrico (
    id                 INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    hospitalizacion_id INT NOT NULL,
    enfermera_id       INT NULL,
    tipo               ENUM('Ingreso', 'Egreso') NOT NULL,
    descripcion        VARCHAR(200),
    cantidad_ml        DECIMAL(8, 1) NOT NULL,
    fecha_registro     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_balance_hospitalizacion
        FOREIGN KEY (hospitalizacion_id) REFERENCES hospitalizacion (id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_balance_enfermera
        FOREIGN KEY (enfermera_id) REFERENCES enfermera (id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_balance_hosp (hospitalizacion_id, fecha_registro),
    INDEX idx_balance_tipo (tipo)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6) Consultas optimizadas de la Pizarra (vista de apoyo opcional)
--    Estado actual de cada cama con paciente, hospitalizacion activa y
--    ultimo registro de signos vitales.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_pizarra_camas AS
SELECT
    c.id            AS cama_id,
    c.numero        AS cama,
    c.piso,
    c.habitacion,
    c.tipo          AS tipo_cama,
    c.ocupada,
    p.id            AS paciente_id,
    p.dni,
    p.uuid_token,
    p.nombre,
    p.apellido,
    p.grupo_sanguineo,
    p.alergias,
    h.id            AS hospitalizacion_id,
    h.fecha_ingreso,
    DATEDIFF(CURDATE(), DATE(h.fecha_ingreso)) AS dias_estancia,
    h.medico_id,
    m.nombre        AS medico_nombre,
    m.apellido      AS medico_apellido,
    sv.fecha_hora   AS ultimo_signo_fecha,
    sv.temperatura,
    sv.presion_arterial,
    sv.frecuencia_cardiaca,
    sv.frecuencia_respiratoria,
    sv.saturacion_oxigeno
FROM cama c
LEFT JOIN hospitalizacion h ON h.cama_id = c.id AND h.estado = 'activa'
LEFT JOIN paciente p ON p.id = h.paciente_id
LEFT JOIN medico m ON m.id = h.medico_id
LEFT JOIN signos_vitales sv ON sv.id = (
        SELECT s2.id
        FROM signos_vitales s2
        WHERE s2.hospitalizacion_id = h.id
        ORDER BY s2.fecha_hora DESC
        LIMIT 1
);
