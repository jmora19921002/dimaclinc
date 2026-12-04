-- ============================================================================
-- DDL MySQL 8 - Módulo FINANCIERO + HABITACIONES/CAMAS (Dima Clinic)
-- Motor contable automático, Bancos y Caja (Venezuela), Cuentas por Pagar,
-- Habitaciones y Camas. InnoDB / utf8mb4. Ejecutar tras crear la BD principal.
-- ============================================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------------------------------------------------------
-- 1) BANCOS Y CUENTAS BANCARIAS
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS banco (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  codigo VARCHAR(10) NOT NULL,
  nombre VARCHAR(120) NOT NULL,
  activo TINYINT(1) NOT NULL DEFAULT 1,
  fecha_registro DATETIME NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_banco_codigo (codigo),
  UNIQUE KEY uq_banco_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS cuenta_bancaria (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  banco_id BIGINT UNSIGNED NOT NULL,
  numero_cuenta VARCHAR(25) NOT NULL,               -- formato venezolano: 20 dígitos
  tipo_cuenta VARCHAR(20) NOT NULL DEFAULT 'Corriente', -- Corriente / Ahorro
  titular VARCHAR(150) NULL,
  rif VARCHAR(20) NULL,
  moneda VARCHAR(5) NOT NULL DEFAULT 'Bs',          -- Bs / USD
  saldo_actual DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  activo TINYINT(1) NOT NULL DEFAULT 1,
  fecha_registro DATETIME NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_ctaban_numero (numero_cuenta),
  KEY idx_ctaban_banco (banco_id),
  CONSTRAINT fk_ctaban_banco FOREIGN KEY (banco_id)
    REFERENCES banco (id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO banco (codigo, nombre, activo) VALUES
  ('0000', 'Banco Universal Otros', 1),
  ('0105', 'Banco Mercantil', 1),
  ('0114', 'Banco Provincial (BBVA)', 1),
  ('0134', 'Banesco', 1),
  ('0138', 'Banco Plaza', 1),
  ('0151', 'BFC Banco Fondo Comun', 1),
  ('0172', 'Bancamiga', 1),
  ('0175', 'Banco Bicentenario', 1),
  ('0191', 'Banco Nacional de Credito (BNC)', 1);

-- ----------------------------------------------------------------------------
-- 2) CAJAS INTERNAS
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS caja (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre VARCHAR(120) NOT NULL,
  moneda VARCHAR(5) NOT NULL DEFAULT 'Bs',          -- Bs / USD
  saldo_actual DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  activo TINYINT(1) NOT NULL DEFAULT 1,
  fecha_registro DATETIME NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_caja_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO caja (nombre, moneda, saldo_actual) VALUES
  ('Caja Principal', 'Bs', 0),
  ('Caja Divisas', 'USD', 0);

-- ----------------------------------------------------------------------------
-- 3) MOVIMIENTOS BANCARIOS Y DE CAJA
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transacciones_bancarias (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  tipo VARCHAR(10) NOT NULL,                        -- Ingreso / Egreso
  origen VARCHAR(20) NOT NULL DEFAULT 'Transferencia', -- Pago Móvil/Punto de Venta/Transferencia/Efectivo/Divisas/Interno
  referencia VARCHAR(120) NULL,
  concepto VARCHAR(220) NULL,
  monto DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  cuenta_bancaria_id BIGINT UNSIGNED NOT NULL,
  factura_id BIGINT UNSIGNED NULL,                  -- -> factura.id (existente)
  compra_id BIGINT UNSIGNED NULL,                   -- -> registro_compra.id (existente)
  fecha DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  registrado_por_id BIGINT UNSIGNED NULL,           -- -> usuario.id (existente)
  PRIMARY KEY (id),
  KEY idx_movban_cuenta (cuenta_bancaria_id, fecha),
  KEY idx_movban_factura (factura_id),
  CONSTRAINT fk_movban_cuenta FOREIGN KEY (cuenta_bancaria_id)
    REFERENCES cuenta_bancaria (id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS movimientos_caja (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  tipo VARCHAR(10) NOT NULL,                        -- Ingreso / Egreso
  origen VARCHAR(20) NOT NULL DEFAULT 'Efectivo',
  referencia VARCHAR(120) NULL,
  concepto VARCHAR(220) NULL,
  monto DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  caja_id BIGINT UNSIGNED NOT NULL,
  cuenta_bancaria_id BIGINT UNSIGNED NULL,          -- para transferencias internas
  factura_id BIGINT UNSIGNED NULL,                  -- -> factura.id (existente)
  compra_id BIGINT UNSIGNED NULL,                   -- -> registro_compra.id (existente)
  fecha DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  registrado_por_id BIGINT UNSIGNED NULL,           -- -> usuario.id (existente)
  PRIMARY KEY (id),
  KEY idx_movcaja_caja (caja_id, fecha),
  CONSTRAINT fk_movcaja_caja FOREIGN KEY (caja_id)
    REFERENCES caja (id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4) ARQUEO DE CAJA
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS arqueo_caja (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  caja_id BIGINT UNSIGNED NOT NULL,
  fecha_arqueo DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  monto_sistema DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  monto_contado DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  diferencia DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  observaciones TEXT NULL,
  responsable_id BIGINT UNSIGNED NULL,              -- -> usuario.id (existente)
  PRIMARY KEY (id),
  KEY idx_arqueo_caja (caja_id, fecha_arqueo),
  CONSTRAINT fk_arqueo_caja FOREIGN KEY (caja_id)
    REFERENCES caja (id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5) CUENTAS POR PAGAR (PROVEEDORES)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cuentas_por_pagar (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  proveedor_id BIGINT UNSIGNED NULL,                -- -> proveedor.id (existente)
  compra_id BIGINT UNSIGNED NULL,                   -- -> registro_compra.id (existente)
  documento VARCHAR(60) NULL,                       -- RC-2026-0001
  concepto VARCHAR(220) NOT NULL,
  monto_total DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  monto_pendiente DECIMAL(16,2) NOT NULL DEFAULT 0.00,
  fecha DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  fecha_vencimiento DATE NULL,
  estado VARCHAR(15) NOT NULL DEFAULT 'pendiente',  -- pendiente / parcial / pagada
  pagado_por_id BIGINT UNSIGNED NULL,               -- -> usuario.id (existente)
  PRIMARY KEY (id),
  KEY idx_cxp_estado (estado, fecha),
  KEY idx_cxp_compra (compra_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6) HABITACIONES DEL MODULO DE GESTION DE CAMAS
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS habitaciones (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  numero VARCHAR(20) NOT NULL,
  piso VARCHAR(20) NULL,
  tipo VARCHAR(20) NOT NULL DEFAULT 'General',      -- General / Privada / UCI / Emergencia
  estado VARCHAR(20) NOT NULL DEFAULT 'Disponible', -- Disponible/Ocupada/Mantenimiento/Limpieza
  observaciones TEXT NULL,
  fecha_registro DATETIME NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_habitacion_numero_piso (numero, piso)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 7) ALTER DE CAMA (tabla legacy del sistema: 'cama')
-- ----------------------------------------------------------------------------
-- MySQL 8 no permite IF NOT EXISTS en ADD COLUMN; verificar antes de ejecutar:
--   SHOW COLUMNS FROM cama LIKE 'habitacion_id';
ALTER TABLE cama
  ADD COLUMN habitacion_id BIGINT UNSIGNED NULL,
  ADD COLUMN codigo_cama VARCHAR(20) NULL,
  ADD COLUMN estado_cama VARCHAR(20) NULL,
  ADD CONSTRAINT fk_cama_habitacion FOREIGN KEY (habitacion_id)
    REFERENCES habitaciones (id) ON DELETE SET NULL ON UPDATE CASCADE,
  ADD KEY idx_cama_habitacion (habitacion_id),
  ADD KEY idx_cama_estado (estado_cama);

-- Vincular camas legacy por (piso, habitacion) si existe la columna 'habitacion':
--   UPDATE cama c JOIN habitaciones h
--     ON h.numero = c.habitacion AND h.piso = c.piso
--   SET c.habitacion_id = h.id WHERE c.habitacion_id IS NULL;

SET FOREIGN_KEY_CHECKS = 1;
