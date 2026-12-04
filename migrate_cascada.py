"""
Script para migrar el flujo en cascada: Emergencia -> Hospitalizacion -> Quirofano -> Cuarto -> Factura
Ejecutar: python migrate_cascada.py
"""

from app import app, db
from sqlalchemy import inspect, text


def migrate():
    with app.app_context():
        inspector = inspect(db.engine)

        # --- 1. Columna estado en emergencia ---
        cols_emergencia = [c['name'] for c in inspector.get_columns('emergencia')]
        for col in ['estado', 'fecha_hospitalizacion', 'fecha_quirofano', 'fecha_cuarto', 'fecha_alta']:
            if col not in cols_emergencia:
                tipo = "VARCHAR(20)" if col == 'estado' else "DATETIME"
                db.session.execute(text(f"ALTER TABLE emergencia ADD COLUMN {col} {tipo}"))
                print(f"  ✓ Columna 'emergencia.{col}' creada")
            else:
                print(f"  - Columna 'emergencia.{col}' ya existe")

        # --- 2. Columnas estado, fecha_egreso, emergencia_id, cama_id en hospitalizacion ---
        cols_hosp = [c['name'] for c in inspector.get_columns('hospitalizacion')]
        for col, tipo in [('estado', "VARCHAR(20) DEFAULT 'activa'"),
                          ('fecha_egreso', "DATETIME"),
                          ('emergencia_id', "INTEGER"),
                          ('cama_id', "INTEGER")]:
            if col not in cols_hosp:
                db.session.execute(text(f"ALTER TABLE hospitalizacion ADD COLUMN {col} {tipo}"))
                print(f"  ✓ Columna 'hospitalizacion.{col}' creada")
            else:
                print(f"  - Columna 'hospitalizacion.{col}' ya existe")

        db.session.commit()

        # --- 3. Servicios clínicos por defecto para la cascada ---
        from app import ServicioClinico
        servicios_default = [
            ('EME', 'Atención de Emergencia', 'emergencia', 50.0),
            ('HOS', 'Hospitalización (por día)', 'hospitalizacion', 80.0),
            ('CIR', 'Cirugía', 'cirugia', 500.0),
            ('CUA', 'Recuperación en Cuarto (por día)', 'cuarto', 40.0),
        ]
        for codigo, nombre, categoria, precio in servicios_default:
            if not ServicioClinico.query.filter_by(codigo=codigo).first():
                db.session.add(ServicioClinico(
                    codigo=codigo, nombre=nombre, categoria=categoria, precio=precio,
                    descripcion=f'Servicio automático del flujo en cascada ({categoria})'
                ))
                print(f"  ✓ Servicio '{nombre}' creado (${precio})")

        db.session.commit()

        # --- 4. Actualizar emergencias existentes sin estado ---
        db.session.execute(text("UPDATE emergencia SET estado = 'pendiente' WHERE estado IS NULL"))
        db.session.execute(text("UPDATE hospitalizacion SET estado = 'activa' WHERE estado IS NULL"))
        db.session.commit()

        # --- 5. Corregir esquema de cuenta_por_cobrar (columna huérfana 'monto' NOT NULL) ---
        cols_cpc = [c['name'] for c in inspector.get_columns('cuenta_por_cobrar')]
        if 'monto' in cols_cpc:
            print("  ! Columna obsoleta 'monto' detectada en cuenta_por_cobrar. Recreando tabla...")
            db.session.execute(text("ALTER TABLE cuenta_por_cobrar RENAME TO cuenta_por_cobrar_old"))
            db.session.execute(text("""
                CREATE TABLE cuenta_por_cobrar (
                    id INTEGER NOT NULL PRIMARY KEY,
                    factura_id INTEGER,
                    paciente_id INTEGER NOT NULL,
                    concepto VARCHAR(200) NOT NULL,
                    monto_total FLOAT,
                    monto_pendiente FLOAT,
                    fecha DATETIME,
                    fecha_vencimiento DATE,
                    estado VARCHAR(20),
                    FOREIGN KEY(factura_id) REFERENCES factura (id),
                    FOREIGN KEY(paciente_id) REFERENCES paciente (id)
                )
            """))
            db.session.execute(text("""
                INSERT INTO cuenta_por_cobrar (id, factura_id, paciente_id, concepto, monto_total, monto_pendiente, fecha, fecha_vencimiento, estado)
                SELECT id, factura_id, paciente_id, concepto, monto_total, monto_pendiente, fecha, fecha_vencimiento, estado
                FROM cuenta_por_cobrar_old
            """))
            db.session.execute(text("DROP TABLE cuenta_por_cobrar_old"))
            db.session.commit()
            print("  ✓ Tabla cuenta_por_cobrar corregida (columna 'monto' eliminada)")

        # --- 6. Corregir esquema de factura (columnas huérfanas 'concepto'/'monto'/'fecha' NOT NULL) ---
        cols_fac = [c['name'] for c in inspector.get_columns('factura')]
        if 'concepto' in cols_fac or 'monto' in cols_fac:
            print("  ! Columnas obsoletas detectadas en factura. Recreando tabla...")
            db.session.execute(text("ALTER TABLE factura RENAME TO factura_old"))
            db.session.execute(text("""
                CREATE TABLE factura (
                    id INTEGER NOT NULL PRIMARY KEY,
                    numero_factura VARCHAR(20) NOT NULL UNIQUE,
                    paciente_id INTEGER NOT NULL,
                    medico_id INTEGER,
                    fecha_emision DATETIME DEFAULT CURRENT_TIMESTAMP,
                    fecha_vencimiento DATE,
                    subtotal FLOAT DEFAULT 0.0,
                    descuento FLOAT DEFAULT 0.0,
                    impuesto FLOAT DEFAULT 16.0,
                    total FLOAT DEFAULT 0.0,
                    monto_pagado FLOAT DEFAULT 0.0,
                    metodo_pago VARCHAR(50) DEFAULT 'efectivo',
                    estado VARCHAR(20) DEFAULT 'emitida',
                    observaciones TEXT,
                    creado_por_id INTEGER,
                    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(paciente_id) REFERENCES paciente (id),
                    FOREIGN KEY(medico_id) REFERENCES medico (id),
                    FOREIGN KEY(creado_por_id) REFERENCES usuario (id)
                )
            """))
            db.session.execute(text("""
                INSERT INTO factura (id, numero_factura, paciente_id, medico_id, fecha_emision, fecha_vencimiento, subtotal, descuento, impuesto, total, monto_pagado, metodo_pago, estado, observaciones, creado_por_id, fecha_registro)
                SELECT id, numero_factura, paciente_id, medico_id, fecha_emision, fecha_vencimiento, subtotal, descuento, impuesto, total, monto_pagado, metodo_pago, estado, observaciones, creado_por_id, fecha_registro
                FROM factura_old
            """))
            db.session.execute(text("DROP TABLE factura_old"))
            db.session.commit()
            print("  ✓ Tabla factura corregida (columnas 'concepto'/'monto'/'fecha' eliminadas)")

        # --- 7. Tabla seguro (afiliación de pacientes) ---
        if not inspector.has_table('seguro'):
            db.session.execute(text("""
                CREATE TABLE seguro (
                    id INTEGER NOT NULL PRIMARY KEY,
                    nombre VARCHAR(150) NOT NULL,
                    rif VARCHAR(20) UNIQUE,
                    telefono VARCHAR(20),
                    direccion TEXT,
                    contacto VARCHAR(100),
                    cobertura TEXT,
                    fecha_registro DATETIME
                )
            """))
            db.session.commit()
            print("  ✓ Tabla 'seguro' creada")
        else:
            print("  - Tabla 'seguro' ya existe")

        # --- 8. Tabla empresa_afiliadora (afiliación de pacientes) ---
        if not inspector.has_table('empresa_afiliadora'):
            db.session.execute(text("""
                CREATE TABLE empresa_afiliadora (
                    id INTEGER NOT NULL PRIMARY KEY,
                    nombre VARCHAR(150) NOT NULL,
                    rif VARCHAR(20) UNIQUE,
                    telefono VARCHAR(20),
                    direccion TEXT,
                    contacto VARCHAR(100),
                    fecha_registro DATETIME
                )
            """))
            db.session.commit()
            print("  ✓ Tabla 'empresa_afiliadora' creada")
        else:
            print("  - Tabla 'empresa_afiliadora' ya existe")

        # --- 9. Columnas de afiliación en paciente ---
        cols_pac = [c['name'] for c in inspector.get_columns('paciente')]
        for col in ['seguro_id', 'empresa_afiliadora_id']:
            if col not in cols_pac:
                db.session.execute(text(f"ALTER TABLE paciente ADD COLUMN {col} INTEGER"))
                print(f"  ✓ Columna 'paciente.{col}' creada")
            else:
                print(f"  - Columna 'paciente.{col}' ya existe")
        db.session.commit()

        # --- 10. Recrear honorario_medico con tipo (porcentaje | monto_directo) ---
        cols_hon = [c['name'] for c in inspector.get_columns('honorario_medico')]
        if 'precio' in cols_hon and 'tipo' not in cols_hon:
            print("  ! Esquema viejo en honorario_medico (precio por servicio). Recreando tabla...")
            db.session.execute(text("ALTER TABLE honorario_medico RENAME TO honorario_medico_old"))
            db.session.execute(text("""
                CREATE TABLE honorario_medico (
                    id INTEGER NOT NULL PRIMARY KEY,
                    medico_id INTEGER NOT NULL,
                    servicio VARCHAR(150) NOT NULL,
                    tipo VARCHAR(20) NOT NULL DEFAULT 'monto_directo',
                    valor FLOAT NOT NULL,
                    descripcion TEXT,
                    activo BOOLEAN DEFAULT 1,
                    fecha_registro DATETIME,
                    FOREIGN KEY(medico_id) REFERENCES medico (id)
                )
            """))
            db.session.execute(text("""
                INSERT INTO honorario_medico (id, medico_id, servicio, tipo, valor, descripcion, activo, fecha_registro)
                SELECT id, medico_id, servicio, 'monto_directo', precio, descripcion, 1, fecha_registro
                FROM honorario_medico_old
            """))
            db.session.execute(text("DROP TABLE honorario_medico_old"))
            db.session.commit()
            print("  ✓ Tabla honorario_medico recreada (tipo/valor)")
        else:
            print("  - Tabla honorario_medico con esquema nuevo")

        print("\n✓ Migración cascada completada exitosamente")


if __name__ == '__main__':
    migrate()