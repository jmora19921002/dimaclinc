-- ============================================================================
-- MÓDULO FISCAL — PostgreSQL 18
-- Tasa de cambio BCV · Multipago + IGTF · Series de facturación ·
-- Facturación electrónica.
--
-- NOTAS DE INTEGRACIÓN:
--   * SQLAlchemy (routes/fiscal.py) crea estas mismas tablas vía create_all,
--     por lo que este DDL sirve para despliegue manual / comparación.
--   * El sistema de facturación usa la tabla `factura` (singular). Columnas
--     nuevas se agregan a `factura` de forma idempotente.
-- ============================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. TASA DE CAMBIO (Referencia BCV)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tasas_cambio (
    id               SERIAL PRIMARY KEY,
    fecha            DATE NOT NULL,
    moneda_origen    VARCHAR(10) NOT NULL DEFAULT 'USD',
    moneda_destino   VARCHAR(10) NOT NULL DEFAULT 'VES',
    tasa             NUMERIC(18,4) NOT NULL CHECK (tasa > 0),
    es_actual        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    registrado_por_id INTEGER REFERENCES usuario(id),
    CONSTRAINT uq_tasas_fecha_par UNIQUE (fecha, moneda_origen, moneda_destino),
    CONSTRAINT uq_pares_codigos CHECK (moneda_origen <> moneda_destino)
);
CREATE INDEX IF NOT EXISTS ix_tasas_busqueda
    ON tasas_cambio (moneda_origen, moneda_destino, fecha DESC);

-- Tasa vigente del día (helper de consulta)
CREATE OR REPLACE VIEW v_tasa_vigente AS
SELECT tc.id, tc.fecha, tc.moneda_origen, tc.moneda_destino, tc.tasa
FROM tasas_cambio tc
WHERE tc.fecha = (
    SELECT MAX(t2.fecha)
    FROM tasas_cambio t2
    WHERE t2.moneda_origen = tc.moneda_origen
      AND t2.moneda_destino = tc.moneda_destino
);

-- ---------------------------------------------------------------------------
-- 2. MULTIPAGO DE FACTURAS + IGTF (3% MICSUT sobre divisas en efectivo)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS factura_pagos (
    id                  SERIAL PRIMARY KEY,
    factura_id          INTEGER NOT NULL REFERENCES factura(id) ON DELETE CASCADE,
    metodo_pago         VARCHAR(50) NOT NULL,
    moneda              VARCHAR(10) NOT NULL DEFAULT 'USD',
    monto_moneda        NUMERIC(18,2) NOT NULL CHECK (monto_moneda > 0),
    tasa_cambio         NUMERIC(18,4),
    monto_equivalente_ves NUMERIC(18,2) NOT NULL DEFAULT 0,
    monto_equivalente_usd NUMERIC(18,2) NOT NULL DEFAULT 0,
    aplica_igtf         BOOLEAN NOT NULL DEFAULT FALSE,
    monto_igtf_moneda   NUMERIC(18,2) NOT NULL DEFAULT 0,
    monto_igtf_usd      NUMERIC(18,2) NOT NULL DEFAULT 0,
    referencia          VARCHAR(100),
    banco_origen        VARCHAR(100),
    caja_id             INTEGER REFERENCES cajas(id),
    cuenta_bancaria_id  INTEGER REFERENCES cuentas_bancarias(id),
    registrado_por_id   INTEGER REFERENCES usuario(id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_igtf_coherente CHECK (NOT aplica_igtf OR monto_igtf_moneda > 0)
);
CREATE INDEX IF NOT EXISTS ix_pagos_factura ON factura_pagos (factura_id);
CREATE INDEX IF NOT EXISTS ix_pagos_igtf ON factura_pagos (aplica_igtf)
    WHERE aplica_igtf = TRUE;

-- ---------------------------------------------------------------------------
-- 3. SERIES DE FACTURACIÓN (consecutivos por usuario)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS series_facturacion (
    id                 SERIAL PRIMARY KEY,
    prefijo_serie      VARCHAR(20) NOT NULL UNIQUE,
    numero_actual      INTEGER NOT NULL DEFAULT 1 CHECK (numero_actual >= 1),
    usuario_asignado_id INTEGER REFERENCES usuario(id),
    activo             BOOLEAN NOT NULL DEFAULT TRUE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- Una serie activa por usuario asignado
CREATE UNIQUE INDEX IF NOT EXISTS uq_serie_activa_usuario
    ON series_facturacion (usuario_asignado_id)
    WHERE activo = TRUE AND usuario_asignado_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 4. CONFIGURACIÓN FISCAL (IGTF + facturación electrónica)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS configuracion_fiscal (
    id                                SERIAL PRIMARY KEY,
    tasa_igtf                         NUMERIC(6,4) NOT NULL DEFAULT 0.0300,
    metodos_igtf                      VARCHAR(255) NOT NULL DEFAULT 'Efectivo USD',
    habilitar_facturacion_electronica BOOLEAN NOT NULL DEFAULT FALSE,
    proveedor_facturacion_electronica VARCHAR(100),
    token_api_facturacion             TEXT,
    url_endpoint_facturacion          VARCHAR(255),
    ambiente_facturacion              VARCHAR(20) NOT NULL DEFAULT 'sandbox'
    CONSTRAINT ck_ambiente CHECK (ambiente_facturacion IN ('sandbox', 'production')),
    created_at                        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------------
-- 5. COLUMNAS FISCALES EN `factura` (idempotentes)
-- ---------------------------------------------------------------------------
ALTER TABLE factura ADD COLUMN IF NOT EXISTS numero_control VARCHAR(30);
ALTER TABLE factura ADD COLUMN IF NOT EXISTS moneda VARCHAR(10) DEFAULT 'USD';
ALTER TABLE factura ADD COLUMN IF NOT EXISTS igtf_total NUMERIC(18,2) DEFAULT 0;
ALTER TABLE factura ADD COLUMN IF NOT EXISTS tasa_cambio_aplicada NUMERIC(18,4);
ALTER TABLE factura ADD COLUMN IF NOT EXISTS fe_estado VARCHAR(20);
ALTER TABLE factura ADD COLUMN IF NOT EXISTS fe_enviada_at TIMESTAMP;
ALTER TABLE factura ADD COLUMN IF NOT EXISTS fe_referencia VARCHAR(100);
ALTER TABLE factura ADD COLUMN IF NOT EXISTS fe_payload TEXT;

COMMIT;
