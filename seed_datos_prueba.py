#!/usr/bin/env python3
"""
Genera datos de prueba realistas en la base de datos configurada
(SQLite por defecto en instance/medisoft.db, o PostgreSQL si MOTOR_BD=postgres).

Uso:
    python seed_datos_prueba.py            # agrega datos sin duplicar
    python seed_datos_prueba.py --reset    # borra SOLO datos de prueba (dni/codigo con prefijo TEST) y regenera

Es idempotente: verifica campos únicos antes de insertar.
"""

import os
import sys
import json
import random
import argparse
from datetime import datetime, timedelta, date, time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import (app, db, Usuario, Paciente, Medico, Enfermera, Bioanalista,
                 Radiologo, Empresa, Seguro, EmpresaAfiliadora, Proveedor,
                 Medicamento, Insumo, ServicioClinico, Consulta, Examen,
                 Emergencia, Tratamiento, Hospitalizacion, Cirugia,
                 Habitacion, Cama, SignosVitales, RegistroSignosVitalesEnfermeria,
                 EvaluacionEnfermeria, RegistroCuracionEnfermeria,
                 AdministracionTratamientoEnfermeria, RondaMedica, PreAlta,
                 Cita, Prescripcion, Mensaje)
from werkzeug.security import generate_password_hash

random.seed(42)

# ---------------------------------------------------------------------------
# Datos base para generar registros realistas
# ---------------------------------------------------------------------------
NOMBRES = ['José', 'María', 'Luis', 'Carmen', 'Pedro', 'Ana', 'Carlos', 'Rosa',
           'Miguel', 'Elena', 'Jorge', 'Laura', 'Rafael', 'Isabel', 'Andrés',
           'Patricia', 'Diego', 'Verónica', 'Fernando', 'Claudia', 'Ricardo',
           'Gabriela', 'Eduardo', 'Valentina', 'Héctor', 'Daniela', 'Óscar',
           'Mariana', 'Víctor', 'Adriana', 'Tomás', 'Sofía', 'Javier', 'Lucía',
           'Emilio', 'Fernanda', 'Arturo', 'Paola', 'Manuel', 'Rocío', 'Iván']

APELLIDOS = ['González', 'Rodríguez', 'Martínez', 'Hernández', 'López',
             'García', 'Pérez', 'Sánchez', 'Ramírez', 'Torres', 'Flores',
             'Rivera', 'Gómez', 'Díaz', 'Vásquez', 'Castro', 'Ruiz', 'Álvarez',
             'Romero', 'Suárez', 'Moreno', 'Muñoz', 'Jiménez', 'Ortiz', 'Gutiérrez']

ESPECIALIDADES = ['Medicina General', 'Cardiología', 'Pediatría', 'Cirugía General',
                  'Ginecología', 'Ortopedia', 'Neurología', 'Dermatología',
                  'Psiquiatría', 'Medicina Interna', 'Otorrinolaringología',
                  'Oftalmología', 'Urología', 'Neumonología']

MOTIVOS_CONSULTA = ['Control de rutina', 'Dolor de cabeza', 'Fiebre', 'Dolor abdominal',
                    'Dolor de espalda', 'Alergia', 'Control de diabetes', 'Hipertensión',
                    'Dolor articular', 'Ansiedad', 'Insomnio', 'Náuseas', 'Migraña',
                    'Dolor torácico', 'Control prenatal', 'Revisión de resultados']

MOTIVOS_EMERGENCIA = ['Dolor torácico súbito', 'Accidente de tránsito', 'Crisis asmática',
                      'Hemorragia digestiva', 'Fractura expuesta', 'Intoxicación',
                      'Convulsiones', 'Hipoglucemia severa', 'Apendicitis agudo',
                      'Obstrucción intestinal', 'Trauma craneoencefálico',
                      'Reacción alérgica grave', 'Sospecha de infarto',
                      'Hemorragia obstétrica', 'Corte profundo', 'Quemadura grado II',
                      'Mareo y desmayo', 'Dificultad respiratoria',
                      'Dolor abdominal agudo', 'Herida por arma blanca']

TIPOS_CIRUGIA = ['Apendicectomía', 'Colecistectomía', 'Herniorrafia inguinal',
                 'Cesárea', 'Cirugía de cataratas', 'Osteosíntesis de fémur',
                 'Ablación de tiroides', 'Resección de tumor',
                 'Cirugía de rodilla', 'Operación de amígdalas']

MEDICAMENTOS_SEED = [
    ('PARA500', 'Paracetamol 500mg', 'Analgésico y antipirético', 'Paracetamol', 'Tabletas', 'analgesicos', 'Estante A1', 500, 50, 0.50, 365),
    ('IBU400', 'Ibuprofeno 400mg', 'Antiinflamatorio no esteroideo', 'Ibuprofeno', 'Tabletas', 'analgesicos', 'Estante A1', 300, 30, 0.75, 300),
    ('AMOX500', 'Amoxicilina 500mg', 'Antibiótico de amplio espectro', 'Amoxicilina', 'Cápsulas', 'antibioticos', 'Estante B2', 400, 40, 1.20, 400),
    ('METR850', 'Metformina 850mg', 'Antidiabético oral', 'Metformina', 'Tabletas', 'antidiabeticos', 'Estante C3', 350, 35, 0.80, 500),
    ('LOS25', 'Losartán 25mg', 'Antihipertensivo', 'Losartán', 'Tabletas', 'antihipertensivos', 'Estante C1', 450, 45, 1.50, 600),
    ('OME20', 'Omeprazol 20mg', 'Inhibidor de la bomba de protones', 'Omeprazol', 'Cápsulas', 'gastrointestinales', 'Estante D1', 280, 28, 1.10, 450),
    ('SALB_INH', 'Salbutamol Inhalador', 'Broncodilatador', 'Salbutamol', 'Inhalador', 'respiratorios', 'Estante E2', 120, 20, 8.50, 300),
    ('DIAZ5', 'Diazepam 5mg', 'Ansiolítico', 'Diazepam', 'Tabletas', 'psiquiatricos', 'Estante F1', 100, 15, 2.00, 350),
    ('ACETINF', 'Acetaminofén Jarabe', 'Analgésico pediátrico', 'Acetaminofén', 'Jarabe 120ml', 'analgesicos', 'Estante A3', 80, 15, 3.50, 240),
    ('AMLOD5', 'Amlodipino 5mg', 'Antihipertensivo', 'Amlodipino', 'Tabletas', 'antihipertensivos', 'Estante C2', 320, 32, 1.30, 550),
    ('ATOR20', 'Atorvastatina 20mg', 'Hipolipemiante', 'Atorvastatina', 'Tabletas', 'cardiovascular', 'Estante C4', 200, 20, 2.50, 500),
    ('FERRO', 'Sulfato Ferroso', 'Suplemento de hierro', 'Sulfato ferroso', 'Tabletas', 'suplementos', 'Estante G1', 150, 20, 0.60, 400),
    ('VITD', 'Vitamina D3 1000UI', 'Suplemento vitamínico', 'Colecalciferol', 'Cápsulas', 'suplementos', 'Estante G2', 180, 20, 1.80, 500),
    ('OND4', 'Ondansetrón 4mg', 'Antiemético', 'Ondansetrón', 'Tabletas', 'gastrointestinales', 'Estante D2', 140, 15, 2.20, 300),
    ('PRED5', 'Prednisona 5mg', 'Corticosteroide', 'Prednisona', 'Tabletas', 'corticosteroides', 'Estante F3', 90, 10, 1.90, 250),
    ('CIPRO500', 'Ciprofloxacino 500mg', 'Antibiótico', 'Ciprofloxacino', 'Tabletas', 'antibioticos', 'Estante B3', 160, 20, 1.70, 350),
    ('TRAM50', 'Tramadol 50mg', 'Analgésico opioide', 'Tramadol', 'Cápsulas', 'analgesicos', 'Estante F2', 'Controlado', 10, 3.00, 200),
    ('INS_CRIST', 'Insulina Cristalina', 'Antidiabético', 'Insulina', 'Vial 10ml', 'antidiabeticos', 'Refrigerador R1', 50, 10, 12.00, 180),
    ('SF500', 'Solución Fisiológica 500ml', 'Solución intravenosa', 'Cloruro de sodio 0.9%', 'Bolsa 500ml', 'soluciones', 'Refrigerador R2', 200, 30, 2.80, 700),
    ('GLUC5', 'Dextrosa 5% 500ml', 'Solución glucosada', 'Dextrosa', 'Bolsa 500ml', 'soluciones', 'Estante H1', 150, 25, 2.50, 650),
    ('JER10', 'Jeringa Desechable 10ml', 'Insumo médico', None, 'Unidad', 'insumos', 'Estante I1', 1000, 100, 0.15, 9999),
    ('AGUJ25', 'Aguja Hipodérmica 25G', 'Insumo médico', None, 'Caja x100', 'insumos', 'Estante I2', 200, 30, 4.00, 9999),
    ('GUANTE', 'Guantes de Látex M', 'Insumo médico', None, 'Caja x100', 'insumos', 'Estante I3', 300, 50, 6.50, 9999),
    ('GASA', 'Gasa Estéril 10x10', 'Insumo médico', None, 'Paquete', 'insumos', 'Estante I4', 250, 40, 1.20, 9999),
    ('ALGODON', 'Algodón Hidrófilo', 'Insumo médico', None, 'Paquete 50g', 'insumos', 'Estante I5', 180, 30, 1.50, 9999),
    ('VENOCATH', 'Catéter Venoso 20G', 'Insumo médico', None, 'Unidad', 'insumos', 'Estante I6', 400, 60, 0.80, 9999),
    ('SONDA_F', 'Sonda Foley 16Fr', 'Insumo médico', None, 'Unidad', 'insumos', 'Estante I7', 60, 15, 3.50, 9999),
    ('MASCARILLA', 'Mascarilla Quirúrgica', 'Insumo médico', None, 'Caja x50', 'insumos', 'Estante I8', 350, 60, 4.50, 9999),
    ('SOL_X', 'Solución Antiséptica', 'Insumo médico', None, 'Frasco 500ml', 'insumos', 'Estante I9', 90, 15, 3.20, 9999),
]

SERVICIOS_SEED = [
    ('SRV001', 'Consulta General', 'Consulta médica general', 50.00, 'Consultas'),
    ('SRV002', 'Consulta Especialista', 'Consulta con médico especialista', 120.00, 'Consultas'),
    ('SRV003', 'Emergencia', 'Atención de emergencia', 200.00, 'Emergencias'),
    ('SRV004', 'Cirugía Menor', 'Procedimiento quirúrgico menor', 800.00, 'Quirófano'),
    ('SRV005', 'Cirugía Mayor', 'Procedimiento quirúrgico mayor', 5000.00, 'Quirófano'),
    ('SRV006', 'Día de Hospitalización', 'Estancia diaria en hospitalización', 150.00, 'Hospitalización'),
    ('SRV007', 'Electrocardiograma', 'Estudio cardíaco', 80.00, 'Estudios'),
    ('SRV008', 'Ecografía Abdominal', 'Estudio de imágenes', 250.00, 'Imagenología'),
    ('SRV009', 'Radiografía Tórax', 'Estudio radiológico', 100.00, 'Imagenología'),
    ('SRV010', 'Hemograma Completo', 'Análisis de sangre', 60.00, 'Laboratorio'),
    ('SRV011', 'Química Sanguínea', 'Análisis bioquímico', 90.00, 'Laboratorio'),
    ('SRV012', 'Examen de Orina', 'Uroanálisis', 40.00, 'Laboratorio'),
    ('SRV013', 'Perfil Lipídico', 'Análisis de lípidos', 120.00, 'Laboratorio'),
    ('SRV014', 'Troponina', 'Marcador cardíaco', 180.00, 'Laboratorio'),
    ('SRV015', 'Curación', 'Procedimiento de curación', 70.00, 'Procedimientos'),
    ('SRV016', 'Inyección Intramuscular', 'Administración de medicamento IM', 30.00, 'Procedimientos'),
    ('SRV017', 'Nebulización', 'Terapia respiratoria', 60.00, 'Procedimientos'),
    ('SRV018', 'ECG Holter 24h', 'Monitoreo cardíaco', 450.00, 'Estudios'),
    ('SRV019', 'Mamografía', 'Estudio de imagenología', 350.00, 'Imagenología'),
    ('SRV020', 'Vacunación', 'Aplicación de vacuna', 55.00, 'Procedimientos'),
]

INSUMOS_SEED = [
    ('INS001', 'Jeringas 3ml', 'Jeringas desechables de 3ml', 500, 50, 0.25),
    ('INS002', 'Jeringas 10ml', 'Jeringas desechables de 10ml', 400, 40, 0.40),
    ('INS003', 'Jeringas 20ml', 'Jeringas desechables de 20ml', 300, 30, 0.65),
    ('INS004', 'Agujas 21G', 'Agujas hipodérmicas 21G', 300, 30, 0.35),
    ('INS005', 'Agujas 23G', 'Agujas hipodérmicas 23G', 350, 35, 0.35),
    ('INS006', 'Catéter Venoso 18G', 'Catéter periférico 18G', 200, 30, 1.10),
    ('INS007', 'Catéter Venoso 22G', 'Catéter periférico 22G', 250, 40, 0.90),
    ('INS008', 'Llave de Tres Vías', 'Llave de tres vías con adaptador', 150, 20, 1.80),
    ('INS009', 'Extensión Venosa 20cm', 'Extensión para venoclisis', 120, 15, 2.50),
    ('INS010', 'Equipo de Venoclisis', 'Equipo completo de venoclisis', 100, 10, 4.20),
    ('INS011', 'Tubo Endotraqueal 7.0', 'Tubo endotraqueal cuffed', 15, 5, 12.00),
    ('INS012', 'Tubo Endotraqueal 7.5', 'Tubo endotraqueal cuffed', 15, 5, 12.00),
    ('INS013', 'Ambú de Reanimación Adulto', 'Bolsa autoinflable adulto', 3, 1, 85.00),
    ('INS014', 'Ambú Pediátrico', 'Bolsa autoinflable pediátrica', 2, 1, 75.00),
    ('INS015', 'Mascarilla de Oxígeno Adulto', 'Mascarilla con reservorio', 25, 5, 8.00),
    ('INS016', 'Cánula Nasal O2', 'Cánula nasal para oxígeno', 40, 8, 1.50),
    ('INS017', 'Sonda Nasogástrica 16Fr', 'Sonda nasogástrica', 20, 5, 6.50),
    ('INS018', 'Sonda de Foley 14Fr', 'Sonda vesical 14Fr', 25, 5, 4.50),
    ('INS019', 'Sonda de Foley 18Fr', 'Sonda vesical 18Fr', 25, 5, 4.50),
    ('INS020', 'Sistema de Drenaje', 'Sistema de drenaje cerrado', 30, 5, 15.00),
    ('INS021', 'Apósitos Estériles', 'Apósitos para curaciones', 200, 30, 0.80),
    ('INS022', 'Gasa de Vaselina', 'Gasa para curación húmeda', 80, 15, 2.20),
    ('INS023', 'Cinta Quirúrgica 1"', 'Cinta adhesiva quirúrgica', 50, 10, 3.00),
    ('INS024', 'Faja Elástica', 'Faja de compresión', 40, 8, 12.00),
    ('INS025', 'Vendaje Elástico 4"', 'Vendaje de compresión', 60, 10, 4.50),
    ('INS026', 'Paletas Descartables', 'Depresores linguales', 500, 100, 0.05),
    ('INS027', 'Termómetros Digitales', 'Termómetros de contacto', 30, 5, 3.50),
    ('INS028', 'Tensiómetros', 'Equipo de presión arterial', 10, 2, 45.00),
    ('INS029', 'Oxímetros de Pulso', 'Oxímetro digital', 8, 2, 65.00),
    ('INS030', 'Gel Conductivo ECG', 'Gel para electrocardiograma', 20, 5, 9.00),
]

PROVEEDORES_SEED = [
    ('J-12345678-0', 'Farmacéutica Nacional C.A.', 'María Fernández', '+58 212-5551234', 'ventas@farmaceutica.com.ve', 'Av. Principal, Caracas'),
    ('J-23456789-1', 'Distribuidora Médica del Centro', 'Carlos Ruiz', '+58 212-5555678', 'contacto@distmedica.com', 'Calle 5, Valencia'),
    ('J-34567890-2', 'Insumos Hospitalarios C.A.', 'Ana Torres', '+58 212-5559012', 'info@insumoshosp.com', 'Zona Industrial, Barquisimeto'),
    ('J-45678901-3', 'Equipos Médicos Venezuela', 'José Pérez', '+58 212-5553456', 'ventas@equiposmed.com', 'Av. Libertador, Maracaibo'),
    ('J-56789012-4', 'Laboratorios FarmaPlus', 'Laura Gómez', '+58 212-5557890', 'pedidos@farmaplus.com', 'Carretera Nacional Km 5'),
    ('J-67890123-5', 'Suministros Clínicos C.A.', 'Pedro Díaz', '+58 212-5552345', 'suministros@clinicos.com', 'Centro Comercial Médico'),
]

SEGUROS_SEED = [
    ('Seguros Mercantil C.A.', 'J-00123456-7', '+58 212-5550001', 'Av. Francisco de Miranda, Caracas', 'Roberto Silva', 'Cobertura ambulatoria, hospitalización y cirugía'),
    ('Seguros Caracas', 'J-00234567-8', '+58 212-5550002', 'Paseo Los Próceres, Caracas', 'Carmen López', 'Cobertura completa con topes altos'),
    ('Mapfre Venezuela', 'J-00345678-9', '+58 212-5550003', 'Av. Andrés Bello, Caracas', 'Miguel Rojas', 'Plan premium familiar'),
    ('Seguros Banesco', 'J-00456789-0', '+58 212-5550004', 'Torre Corp Bank, Caracas', 'Elena Vargas', 'Cobertura básica'),
]

EMPRESAS_AFILIADORAS_SEED = [
    ('PDVSA', 'J-00012345-6', '+58 212-5550101', 'Torre PDVSA, Caracas', 'Recursos Humanos'),
    ('CANTV', 'J-00023456-7', '+58 212-5550102', 'Av. Casanova, Caracas', 'Bienestar Social'),
    ('Banco Provincial', 'J-00034567-8', '+58 212-5550103', 'Torre BOD, Caracas', 'Recursos Humanos'),
]

USUARIOS_SEED = [
    ('admin', 'admin@clinica.com', 'Administrador', 'administrador'),
    ('recepcion', 'recepcion@clinica.com', 'María Recepción', 'recepcion'),
    ('enfermera1', 'enfermeria@clinica.com', 'Enfermera Principal', 'enfermeria'),
    ('medico1', 'medico@clinica.com', 'Dr. Usuario', 'medico'),
    ('caja', 'caja@clinica.com', 'Caja Principal', 'caja'),
    ('farmacia', 'farmacia@clinica.com', 'Farmacia', 'farmacia'),
    ('bioanalista', 'lab@clinica.com', 'Bioanalista', 'bioanalista'),
    ('radiologo', 'rx@clinica.com', 'Radiólogo', 'radiologo'),
]

DIAGNOSTICOS = ['Hipertensión arterial', 'Diabetes mellitus tipo 2', 'Infección respiratoria',
                'Cefalea tensional', 'Gastritis', 'Anemia', 'Asma bronquial',
                'Lumbalgia', 'Faringitis', 'Otitis', 'Conjuntivitis', 'Dermatitis']

OBS_NOTAS = ['Paciente evoluciona favorablemente', 'Se indica reposo y analgesia',
             'Se solicita interconsulta', 'Buena respuesta al tratamiento',
             'Se recomienda control en 1 semana', 'Sin complicaciones',
             'Paciente refiere mejoría de síntomas', 'Se ajusta esquema terapéutico']

ALERGIAS = ['Ninguna', 'Penicilina', 'AINEs', 'Sulfas', 'Látex', 'Mariscos']
GRUPOS = ['O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-']


def rand_fecha(inicio_dias=180, fin_dias=0):
    """Fecha aleatoria entre hace inicio_dias y hace fin_dias."""
    delta = timedelta(days=random.randint(fin_dias, inicio_dias),
                      hours=random.randint(7, 19), minutes=random.randint(0, 59))
    return datetime.utcnow() - delta


def rand_fecha_nacimiento():
    """Fecha de nacimiento aleatoria (18-85 años)."""
    anios = random.randint(18, 85)
    mes = random.randint(1, 12)
    dia = random.randint(1, 28)
    return date(date.today().year - anios, mes, dia)


def nombre_completo():
    return random.choice(NOMBRES), random.choice(APELLIDOS)


def dni_unico(prefijo, i):
    return f'{prefijo}{str(i).zfill(7)}'


def get_or_create(model, defaults=None, commit=False, **kwargs):
    """Busca por kwargs (campos únicos); si no existe lo crea con defaults."""
    obj = model.query.filter_by(**kwargs).first()
    if obj:
        return obj, False
    data = dict(kwargs)
    if defaults:
        data.update(defaults)
    obj = model(**data)
    db.session.add(obj)
    if commit:
        db.session.commit()
    return obj, True


def main():
    parser = argparse.ArgumentParser(description='Genera datos de prueba')
    parser.add_argument('--reset', action='store_true',
                        help='Borra datos de prueba previos (prefijo TEST/V-/M-/E-/B-/R-) y regenera')
    args = parser.parse_args()

    with app.app_context():
        print(f"Motor de BD: {app.config.get('MOTOR_BD')} | URI: {app.config['SQLALCHEMY_DATABASE_URI'].split('@')[-1] if '@' in app.config['SQLALCHEMY_DATABASE_URI'] else app.config['SQLALCHEMY_DATABASE_URI']}")
        conteo = {}

        # --------------------------------------------------------------
        # 1. USUARIOS
        # --------------------------------------------------------------
        for username, email, nombre, rol in USUARIOS_SEED:
            get_or_create(Usuario, commit=False, username=username,
                          defaults={'email': email, 'password_hash': generate_password_hash('clave123'),
                                    'nombre_completo': nombre, 'rol': rol, 'activo': True})
        db.session.commit()
        conteo['usuarios'] = Usuario.query.count()

        # --------------------------------------------------------------
        # 2. EMPRESA + SEGUROS + EMPRESAS AFILIADORAS
        # --------------------------------------------------------------
        if not Empresa.query.first():
            db.session.add(Empresa(razon_social='Clínica Demo C.A.', rif='J-12345678-9',
                                   direccion='Av. Principal, Caracas',
                                   smtp_server='smtp.gmail.com', smtp_port='587'))
        for nombre, rif, tel, dir_, contacto, cob in SEGUROS_SEED:
            get_or_create(Seguro, commit=False, rif=rif,
                          defaults={'nombre': nombre, 'telefono': tel, 'direccion': dir_,
                                    'contacto': contacto, 'cobertura': cob})
        for nombre, rif, tel, dir_, contacto in EMPRESAS_AFILIADORAS_SEED:
            get_or_create(EmpresaAfiliadora, commit=False, rif=rif,
                          defaults={'nombre': nombre, 'telefono': tel,
                                    'direccion': dir_, 'contacto': contacto})
        db.session.commit()
        seguros = Seguro.query.all()
        afiliadoras = EmpresaAfiliadora.query.all()

        # --------------------------------------------------------------
        # 3. PERSONAL MÉDICO
        # --------------------------------------------------------------
        medicos = Medico.query.all()
        for i, esp in enumerate(ESPECIALIDADES):
            dni = dni_unico('M', i + 1)
            nombre, apellido = nombre_completo()
            get_or_create(Medico, commit=False, dni=dni,
                          defaults={'nombre': nombre, 'apellido': apellido,
                                    'especialidad': esp,
                                    'telefono': f'+58 412-555{random.randint(1000,9999)}',
                                    'email': f'medico{i+1}@clinica.com'})
        db.session.commit()

        enfermeras = Enfermera.query.all()
        for i in range(6):
            rif = f'V-{random.randint(10_000_000, 29_999_999)}'
            if Enfermera.query.filter_by(rif=rif).first():
                continue
            nombre, apellido = nombre_completo()
            db.session.add(Enfermera(
                rif=rif, nombre=nombre, apellido=apellido,
                especialidad=random.choice(['Enfermería General', 'Enfermería Quirúrgica',
                                            'Cuidados Intensivos', 'Emergencias']),
                telefono=f'+58 412-555{random.randint(1000,9999)}',
                email=f'enf{i+1}@clinica.com',
                horario=random.choice(['Lunes a Viernes 7am-3pm', 'Lunes a Viernes 3pm-11pm',
                                       'Turnos rotativos 24h'])))
        db.session.commit()

        bioanalistas = Bioanalista.query.all()
        for i in range(3):
            rif = f'V-{random.randint(10_000_000, 29_999_999)}'
            if Bioanalista.query.filter_by(rif=rif).first():
                continue
            nombre, apellido = nombre_completo()
            db.session.add(Bioanalista(
                rif=rif, nombre=nombre, apellido=apellido,
                tipo='Bioanalista Clínico', email=f'bio{i+1}@clinica.com',
                telefono=f'+58 412-555{random.randint(1000,9999)}',
                cedula=f'{random.randint(10000000,29999999)}',
                licencia=f'LIC-{random.randint(1000,9999)}',
                universidad='UCV', anio_graduacion=random.randint(2005, 2020),
                experiencia_anos=random.randint(2, 15),
                areas_especializacion='Hematología, Química Clínica',
                tipo_contrato='Fijo', sueldo=random.uniform(800, 1500)))
        db.session.commit()

        for i in range(2):
            rif = f'V-{random.randint(10_000_000, 29_999_999)}'
            if Radiologo.query.filter_by(rif=rif).first():
                continue
            nombre, apellido = nombre_completo()
            db.session.add(Radiologo(
                rif=rif, nombre=nombre, apellido=apellido,
                tipo='Radiólogo', email=f'radio{i+1}@clinica.com',
                telefono=f'+58 412-555{random.randint(1000,9999)}',
                cedula=f'{random.randint(10000000,29999999)}',
                licencia=f'RC-{random.randint(1000,9999)}',
                universidad='USB', anio_graduacion=random.randint(2010, 2018),
                experiencia_anos=random.randint(3, 12),
                areas_especializacion='Radiología general, TAC',
                tipo_contrato='Fijo', sueldo=random.uniform(1500, 2500)))
        db.session.commit()
        enfermeras = Enfermera.query.all()
        medicos = Medico.query.all()
        enfermeras = Enfermera.query.all()

        # --------------------------------------------------------------
        # 4. PACIENTES
        # --------------------------------------------------------------
        pacientes = list(Paciente.query.all())
        for i in range(1, 151):
            dni = f'V{str(i).zfill(8)}'
            get_or_create(Paciente, commit=False, dni=dni,
                          defaults={
                              'nombre': random.choice(NOMBRES),
                              'apellido': random.choice(APELLIDOS),
                              'fecha_nacimiento': rand_fecha_nacimiento(),
                              'genero': random.choice(['Masculino', 'Femenino']),
                              'telefono': f'+58 412-{random.randint(100,999)}-{random.randint(1000,9999)}',
                              'email': f'paciente{i}@demo.com',
                              'direccion': f'Urbanización Demo, Calle {random.randint(1,50)}, Casa {random.randint(1,200)}',
                              'grupo_sanguineo': random.choice(GRUPOS),
                              'alergias': random.choice(ALERGIAS) if random.random() < 0.3 else None,
                              'seguro_id': random.choice(seguros).id if seguros and random.random() < 0.5 else None,
                              'empresa_afiliadora_id': random.choice(afiliadoras).id if afiliadoras and random.random() < 0.3 else None,
                          })
        db.session.commit()
        pacientes = list(Paciente.query.all())

        # --------------------------------------------------------------
        # 5. PROVEEDORES / INVENTARIO / SERVICIOS
        # --------------------------------------------------------------
        proveedores = {}
        for rif, razon, contacto, tel, email, dir_ in PROVEEDORES_SEED:
            obj, _ = get_or_create(Proveedor, commit=False, rif=rif,
                                   defaults={'razon_social': razon, 'contacto': contacto,
                                             'telefono': tel, 'email': email, 'direccion': dir_,
                                             'tipo': 'medicamentos', 'activo': True})
            db.session.flush()
            proveedores[razon] = obj.id
        db.session.commit()
        lista_proveedores = list(Proveedor.query.all())

        for codigo, nombre, desc, principio, presentacion, cat, ubic, stock, smin, precio, dias_venc in MEDICAMENTOS_SEED:
            stock_val = random.randint(50, 800) if stock == 'Controlado' else stock + random.randint(-10, 40)
            get_or_create(Medicamento, commit=False, codigo=codigo,
                          defaults={'nombre': nombre, 'descripcion': desc,
                                    'principio_activo': principio, 'presentacion': presentacion,
                                    'categoria': cat, 'ubicacion': ubic,
                                    'proveedor_id': random.choice(lista_proveedores).id if lista_proveedores else None,
                                    'stock': max(0, stock_val), 'stock_minimo': smin,
                                    'precio_unitario': precio,
                                    'fecha_vencimiento': date.today() + timedelta(days=dias_venc) if dias_venc < 9000 else date.today() + timedelta(days=3650),
                                    'activo': True})
        db.session.commit()

        for codigo, nombre, desc, stock, smin, precio in INSUMOS_SEED:
            get_or_create(Insumo, commit=False, codigo=codigo,
                          defaults={'nombre': nombre, 'descripcion': desc,
                                    'stock': stock + random.randint(-15, 60),
                                    'stock_minimo': smin, 'precio_unitario': precio})
        db.session.commit()

        for codigo, nombre, desc, precio, cat in SERVICIOS_SEED:
            get_or_create(ServicioClinico, commit=False, codigo=codigo,
                          defaults={'nombre': nombre, 'descripcion': desc,
                                    'precio': precio, 'categoria': cat})
        db.session.commit()

        medicamentos = list(Medicamento.query.filter_by(activo=True).all())
        insumos = list(Insumo.query.all())

        # --------------------------------------------------------------
        # 6. HABITACIONES Y CAMAS (para Pizarra de Piso)
        # --------------------------------------------------------------
        camas = list(Cama.query.all())
        if len(camas) < 20:
            for piso in ['Planta Baja', 'Piso 1', 'Piso 2']:
                for h in range(1, 5):
                    num_hab = f'{piso[:1]}{piso[-1]}-{h:02d}'
                    tipo = random.choice(['General', 'Privada', 'UCI'])
                    hab, _ = get_or_create(Habitacion, commit=False, numero=num_hab, piso=piso,
                                           defaults={'tipo': tipo, 'estado': 'Disponible'})
                    db.session.flush()
                    for c in range(1, 4):
                        num_cama = f'C-{num_hab}-{c}'
                        if not Cama.query.filter_by(numero=num_cama).first():
                            db.session.add(Cama(numero=num_cama, piso=piso, habitacion=num_hab,
                                                tipo=tipo.lower(), habitacion_id=hab.id,
                                                codigo_cama=f'{num_hab}-{c}',
                                                estado_cama='Disponible', ocupada=False))
            db.session.commit()
            camas = list(Cama.query.all())

        # --------------------------------------------------------------
        # 7. CONSULTAS
        # --------------------------------------------------------------
        n_consultas = Consulta.query.count()
        for i in range(n_consultas + 1, 81):
            p = random.choice(pacientes)
            m = random.choice(medicos)
            db.session.add(Consulta(
                paciente_id=p.id, medico_id=m.id,
                fecha_consulta=rand_fecha(180, 0),
                motivo=random.choice(MOTIVOS_CONSULTA),
                examenes_realizados=random.choice([None, 'Hemograma', 'Química sanguínea', 'Radiografía', 'Ecografía']) if random.random() < 0.4 else None,
                tratamiento_aplicado=random.choice(['Reposo y analgesia', 'Antibiótico oral', 'Control de signos vitales', 'Derivación a especialista', 'Dieta y ejercicio']) if random.random() < 0.7 else None,
                observaciones=random.choice(OBS_NOTAS),
                ordenes_medicas=random.choice([None, 'Hemograma completo', 'Perfil lipídico', 'Radiografía de tórax']) if random.random() < 0.3 else None))
        db.session.commit()

        # --------------------------------------------------------------
        # 8. EXÁMENES
        # --------------------------------------------------------------
        n_examenes = Examen.query.count()
        tipos_examen = ['Hemograma', 'Química Sanguínea', 'Radiografía Tórax', 'Ecografía',
                        'Electrocardiograma', 'Perfil Lipídico', 'Examen de Orina', 'Troponina']
        for i in range(n_examenes + 1, 41):
            p = random.choice(pacientes)
            m = random.choice(medicos)
            estado = random.choice(['solicitado', 'en_proceso', 'completado'])
            fecha_sol = rand_fecha(120, 0)
            db.session.add(Examen(
                paciente_id=p.id, medico_solicitante_id=m.id,
                fecha_solicitud=fecha_sol,
                fecha_realizacion=fecha_sol + timedelta(hours=random.randint(2, 48)) if estado == 'completado' else None,
                motivo=random.choice(MOTIVOS_CONSULTA),
                tipo_examen=random.choice(tipos_examen),
                valores_resultados=json.dumps({'resultado': random.choice(['Normal', 'Leve alteración', 'Patológico'])}, ensure_ascii=False) if estado == 'completado' else None,
                estado=estado,
                observaciones=random.choice(OBS_NOTAS)))
        db.session.commit()

        # --------------------------------------------------------------
        # 9. EMERGENCIAS + HOSPITALIZACIONES + CIRUGÍAS + TRATAMIENTOS
        # (se crean las emergencias primero, luego los vinculados,
        #  y al final se actualizan las FK de la emergencia)
        # --------------------------------------------------------------
        n_emergencias = Emergencia.query.count()
        nuevas_emergencias = []
        for i in range(n_emergencias + 1, n_emergencias + 26):
            p = random.choice(pacientes)
            m = random.choice(medicos)
            emg = Emergencia(
                paciente_id=p.id, medico_id=m.id,
                fecha_emergencia=rand_fecha(90, 0),
                motivo=random.choice(MOTIVOS_EMERGENCIA),
                medicamentos_aplicados=json.dumps([{'id': str(medicamentos[0].id if medicamentos else 1), 'nombre': medicamentos[0].nombre if medicamentos else 'N/A'}], ensure_ascii=False) if random.random() < 0.6 and medicamentos else None,
                instrumentos_aplicados=json.dumps([{'id': '1', 'nombre': 'Jeringa 10cc'}], ensure_ascii=False) if random.random() < 0.4 else None,
                tiempo_observacion=random.choice(['1 hora', '2 horas', '4 horas', '6 horas', '8 horas', '12 horas']) if random.random() < 0.7 else None,
                tratamiento_aplicado=random.random() < 0.6,
                observaciones=random.choice(OBS_NOTAS),
                estado='pendiente')
            db.session.add(emg)
            nuevas_emergencias.append(emg)
        db.session.commit()

        # Hospitalizaciones vinculadas a ~10 emergencias
        camas_libres = [c for c in Cama.query.filter_by(ocupada=False).all()]
        random.shuffle(camas_libres)
        hosp_por_emergencia = {}
        for idx, emg in enumerate(nuevas_emergencias[:10]):
            e = random.choice(enfermeras) if enfermeras else None
            m = random.choice(medicos)
            en = e if e else Enfermera.query.first()
            if not en:
                continue
            fecha_ing = emg.fecha_emergencia + timedelta(hours=random.randint(1, 6))
            dias = random.randint(1, 5)
            cama = camas_libres[idx] if idx < len(camas_libres) else None
            if cama:
                cama.ocupada = True
                cama.paciente_id = emg.paciente_id
                cama.fecha_ocupacion = fecha_ing
                cama.estado_cama = 'Ocupada'
                cama.habitacion = cama.habitacion or 'H-01'
            hosp = Hospitalizacion(
                paciente_id=emg.paciente_id, medico_id=m.id, enfermera_id=en.id,
                fecha_ingreso=fecha_ing, dias_hospitalizado=dias,
                observaciones=random.choice(OBS_NOTAS),
                estado='activa' if random.random() < 0.6 else 'completada',
                fecha_egreso=fecha_ing + timedelta(days=dias) if random.random() < 0.4 else None,
                emergencia_id=emg.id, cama_id=cama.id if cama else None,
                sintomas_ingreso=random.choice(MOTIVOS_EMERGENCIA),
                condiciones_especiales=random.choice(['Ninguna', 'Alergia a medicamentos', 'Requiere dieta especial']))
            db.session.add(hosp)
            db.session.flush()
            hosp_por_emergencia[emg.id] = hosp
            # Actualizar emergencia
            emg.hospitalizacion_id = hosp.id
            emg.estado = 'hospitalizado'
            emg.fecha_hospitalizacion = fecha_ing
        db.session.commit()

        # Cirugías vinculadas a ~6 emergencias
        cirugia_por_emergencia = {}
        for emg in nuevas_emergencias[10:16]:
            en = random.choice(enfermeras) if enfermeras else Enfermera.query.first()
            m = random.choice(medicos)
            if not en:
                continue
            tipo = random.choice(TIPOS_CIRUGIA)
            fecha_cir = emg.fecha_emergencia + timedelta(hours=random.randint(2, 8))
            insumos_data = [{'id': str(i.id), 'nombre': i.nombre} for i in random.sample(insumos, min(3, len(insumos)))] if insumos else []
            meds_data = [{'id': str(m.id), 'nombre': m.nombre} for m in random.sample(medicamentos, min(2, len(medicamentos)))] if medicamentos else []
            cirugia = Cirugia(
                paciente_id=emg.paciente_id, medico_id=m.id, enfermera_id=en.id,
                emergencia_id=emg.id, fecha_cirugia=fecha_cir,
                tipo_cirugia=tipo, duracion_horas=random.uniform(1, 4),
                cantidad_medicos=random.randint(2, 4),
                insumos_usados=json.dumps(insumos_data, ensure_ascii=False),
                medicamentos_aplicados=json.dumps(meds_data, ensure_ascii=False),
                medicos_adicionales=json.dumps([{'id': str(m2.id), 'nombre': f'{m2.nombre} {m2.apellido}'} for m2 in random.sample(medicos, min(2, len(medicos)))], ensure_ascii=False),
                observaciones=f'Cirugía de {tipo} sin complicaciones' if random.random() < 0.8 else 'Cirugía con complicaciones menores',
                complicacion=None if random.random() < 0.8 else 'Sangrado moderado controlado')
            db.session.add(cirugia)
            db.session.flush()
            cirugia_por_emergencia[emg.id] = cirugia
            emg.cirugia_id = cirugia.id
            emg.estado = 'en_quirofano'
            emg.fecha_quirofano = fecha_cir
        db.session.commit()

        # Tratamientos para ~8 emergencias
        for emg in nuevas_emergencias[16:24]:
            en = random.choice(enfermeras) if enfermeras else Enfermera.query.first()
            m = random.choice(medicos)
            if not en:
                continue
            trat = Tratamiento(
                paciente_id=emg.paciente_id, medico_id=m.id, enfermera_id=en.id,
                emergencia_id=emg.id,
                fecha_inicio=emg.fecha_emergencia + timedelta(hours=random.randint(1, 4)),
                fecha_fin=None if random.random() < 0.5 else emg.fecha_emergencia + timedelta(days=random.randint(3, 10)),
                medicamentos_suministrados=json.dumps([{'id': str(medicamentos[0].id if medicamentos else 1), 'nombre': medicamentos[0].nombre if medicamentos else 'N/A'}], ensure_ascii=False) if medicamentos else None,
                instrumentos_utilizados=json.dumps([{'id': '1', 'nombre': 'Jeringa'}], ensure_ascii=False),
                estado=random.choice(['activo', 'completado']),
                observaciones=random.choice(OBS_NOTAS))
            db.session.add(trat)
            db.session.flush()
            emg.tratamiento_id = trat.id
        # Emergencias restantes: alta o en_cuarto
        for emg in nuevas_emergencias[24:]:
            emg.estado = random.choice(['dado_de_alta', 'en_cuarto'])
            if emg.estado == 'dado_de_alta':
                emg.fecha_alta = emg.fecha_emergencia + timedelta(hours=random.randint(6, 48))
            else:
                emg.fecha_cuarto = emg.fecha_emergencia + timedelta(hours=random.randint(4, 12))
        db.session.commit()

        # --------------------------------------------------------------
        # 10. SIGNOS VITALES / ENFERMERÍA / RONDAS / CITAS / ETC.
        # --------------------------------------------------------------
        hosps = list(Hospitalizacion.query.all())
        for i in range(60):
            p = random.choice(pacientes)
            h = random.choice(hosps) if hosps and random.random() < 0.7 else None
            db.session.add(SignosVitales(
                paciente_id=p.id, hospitalizacion_id=h.id if h else None,
                fecha_hora=rand_fecha(90, 0),
                temperatura=round(random.uniform(36.0, 38.5), 1),
                presion_arterial=f'{random.randint(90, 160)}/{random.randint(60, 100)}',
                frecuencia_cardiaca=random.randint(60, 110),
                frecuencia_respiratoria=random.randint(12, 25),
                saturacion_oxigeno=round(random.uniform(92, 100), 1),
                peso=round(random.uniform(45, 110), 1),
                talla=round(random.uniform(140, 195), 0),
                observaciones=random.choice(OBS_NOTAS) if random.random() < 0.5 else None,
                registrado_por=random.choice([e.nombre + ' ' + e.apellido for e in enfermeras]) if enfermeras else 'Enfermería'))
        db.session.commit()

        if enfermeras:
            for i in range(40):
                p = random.choice(pacientes)
                h = random.choice(hosps) if hosps and random.random() < 0.7 else None
                db.session.add(RegistroSignosVitalesEnfermeria(
                    paciente_id=p.id, hospitalizacion_id=h.id if h else None,
                    enfermera_id=random.choice(enfermeras).id,
                    fecha_registro=rand_fecha(90, 0),
                    presion_arterial_sistolica=random.randint(90, 160),
                    presion_arterial_diastolica=random.randint(60, 100),
                    frecuencia_cardiaca=random.randint(60, 110),
                    frecuencia_respiratoria=random.randint(12, 25),
                    temperatura=round(random.uniform(36.0, 38.5), 1),
                    saturacion_oxigeno=round(random.uniform(92, 100), 1),
                    peso=round(random.uniform(45, 110), 1),
                    altura=round(random.uniform(140, 195), 0),
                    glucosa=round(random.uniform(70, 180), 1) if random.random() < 0.5 else None,
                    observaciones=random.choice(OBS_NOTAS)))
            db.session.commit()

            for i in range(30):
                p = random.choice(pacientes)
                h = random.choice(hosps) if hosps and random.random() < 0.7 else None
                db.session.add(EvaluacionEnfermeria(
                    paciente_id=p.id, hospitalizacion_id=h.id if h else None,
                    enfermera_id=random.choice(enfermeras).id,
                    fecha_evaluacion=rand_fecha(90, 0),
                    nivel_conciencia=random.choice(['alerta', 'somnoliento', 'orientado']),
                    estado_piel=random.choice(['integra', 'palidez', 'sudoración']),
                    estado_mucosas=random.choice(['húmedas', 'secas']),
                    estado_respiratorio=random.choice(['normal', 'disneica', ' eupneico']),
                    estado_cardiovascular=random.choice(['normal', 'taquicardia', 'bradicardia']),
                    estado_gastrointestinal=random.choice(['normal', 'distensión', 'ruidos normales']),
                    estado_genitourinario=random.choice(['normal', 'oliguria']),
                    estado_musculoesqueletico=random.choice(['normal', 'limitación de movimientos']),
                    nivel_dolor=random.randint(0, 8),
                    observaciones=random.choice(OBS_NOTAS)))
            db.session.commit()

            for i in range(20):
                p = random.choice(pacientes)
                h = random.choice(hosps) if hosps and random.random() < 0.7 else None
                db.session.add(RegistroCuracionEnfermeria(
                    paciente_id=p.id, hospitalizacion_id=h.id if h else None,
                    enfermera_id=random.choice(enfermeras).id,
                    fecha_curacion=rand_fecha(90, 0),
                    localizacion_herida=random.choice(['Abdomen', 'Antebrazo', 'Muslo', 'Tórax', 'Pierna']),
                    tipo_herida=random.choice(['quirúrgica', 'traumática', 'ulcera', 'quemadura']),
                    estado_herida=random.choice(['limpia', 'granulando', 'infectada', 'en epitelización']),
                    tamano_herida=random.choice(['3x2 cm', '5x4 cm', '8x6 cm', '2x1 cm']),
                    tipo_curacion=random.choice(['limpieza y apósito', 'cambio de vendaje', 'desbridamiento']),
                    materiales_usados='Gasa estéril, solución fisiológica, cinta quirúrgica',
                    dolor_procedimiento=random.randint(0, 6),
                    observaciones=random.choice(OBS_NOTAS)))
            db.session.commit()

            for i in range(40):
                p = random.choice(pacientes)
                h = random.choice(hosps) if hosps and random.random() < 0.7 else None
                db.session.add(AdministracionTratamientoEnfermeria(
                    paciente_id=p.id, hospitalizacion_id=h.id if h else None,
                    tratamiento_id=random.choice([t.id for t in Tratamiento.query.limit(10).all()]) if Tratamiento.query.count() > 0 and random.random() < 0.5 else None,
                    medicamento_id=random.choice(medicamentos).id if medicamentos else None,
                    enfermera_id=random.choice(enfermeras).id,
                    fecha_administracion=rand_fecha(90, 0),
                    dosis=random.choice(['1 tableta', '2 tabletas', '5ml', '10ml', '1 ampolla']),
                    via_administracion=random.choice(['oral', 'intravenosa', 'intramuscular', 'subcutánea']),
                    frecuencia=random.choice(['cada 8 horas', 'cada 12 horas', 'cada 6 horas', 'cada 24 horas']),
                    observaciones=random.choice(OBS_NOTAS) if random.random() < 0.5 else None,
                    reacciones_adversas=None if random.random() < 0.9 else 'Náuseas leves'))
            db.session.commit()

        # Rondas médicas
        if hosps and medicos:
            for i in range(20):
                h = random.choice(hosps)
                m = random.choice(medicos)
                db.session.add(RondaMedica(
                    hospitalizacion_id=h.id, medico_id=m.id,
                    fecha_hora=rand_fecha(90, 0),
                    observaciones=random.choice(OBS_NOTAS),
                    evolucion=random.choice(['Mejora clínica evidente', 'Sin cambios significativos', 'Leve mejoría', 'Deterioro leve']) if random.random() < 0.8 else None,
                    ordenes_medicas=random.choice([None, 'Hemograma', 'Radiografía', 'Ecografía']) if random.random() < 0.4 else None))
            db.session.commit()

        # Pre-altas
        if hosps:
            for i in range(5):
                h = random.choice(hosps)
                if not h.estado == 'activa':
                    continue
                db.session.add(PreAlta(
                    hospitalizacion_id=h.id,
                    fecha_probable=date.today() + timedelta(days=random.randint(1, 5)),
                    condiciones_medicas=random.choice(['Estable', 'Estable con signos de alarma', 'En observación']),
                    indicaciones_alta='Reposo, buena hidratación, continuar medicación indicada',
                    medicamentos_alta='Paracetamol 500mg c/8h, Omeprazol 20mg c/24h',
                    controles_posteriores='Control en 7 días',
                    estado='pendiente'))
            db.session.commit()

        # Citas (programadas próximas y pasadas)
        n_citas = Cita.query.count()
        for i in range(n_citas + 1, 61):
            p = random.choice(pacientes)
            m = random.choice(medicos)
            fecha = datetime.utcnow() + timedelta(days=random.randint(-30, 30), hours=random.randint(8, 17))
            estado = 'completada' if fecha < datetime.utcnow() else random.choice(['programada', 'confirmada'])
            db.session.add(Cita(
                paciente_id=p.id, medico_id=m.id, fecha_hora=fecha,
                motivo=random.choice(MOTIVOS_CONSULTA),
                estado=estado, tipo='consulta',
                duracion_minutos=random.choice([20, 30, 45]),
                observaciones=random.choice(OBS_NOTAS) if random.random() < 0.4 else None))
        db.session.commit()

        # Prescripciones
        for i in range(30):
            p = random.choice(pacientes)
            m = random.choice(medicos)
            meds_json = json.dumps([{'id': str(medicamentos[j].id), 'nombre': medicamentos[j].nombre, 'dosis': random.choice(['1 tableta', '5ml'])} for j in random.sample(range(len(medicamentos)), min(3, len(medicamentos)))], ensure_ascii=False) if medicamentos else '[]'
            db.session.add(Prescripcion(
                medico_id=m.id, paciente_id=p.id,
                fecha=rand_fecha(180, 0),
                diagnostico=random.choice(DIAGNOSTICOS),
                medicamentos_json=meds_json,
                vigencia_dias=random.choice([7, 15, 30]),
                observaciones=random.choice(OBS_NOTAS)))
        db.session.commit()

        # Mensajes de chat
        usuarios = list(Usuario.query.limit(5).all())
        if len(usuarios) >= 2:
            for i in range(15):
                rem = random.choice(usuarios)
                dst = random.choice([u for u in usuarios if u.id != rem.id])
                db.session.add(Mensaje(
                    remitente_id=rem.id, destinatario_id=dst.id,
                    asunto=random.choice(['Reunión', 'Pacientes', 'Inventario', 'Turnos']),
                    contenido=random.choice(['Reunión mañana a las 8am', 'Favor revisar inventario de farmacia',
                                             'Nuevo paciente en observación', 'Turno médico confirmado',
                                             'Revisión de resultados pendiente']),
                    leido=random.random() < 0.5,
                    fecha=rand_fecha(60, 0)))
            db.session.commit()

        # --------------------------------------------------------------
        # RESUMEN
        # --------------------------------------------------------------
        resumen = {
            'usuarios': Usuario.query.count(),
            'pacientes': Paciente.query.count(),
            'medicos': Medico.query.count(),
            'enfermeras': Enfermera.query.count(),
            'medicamentos': Medicamento.query.count(),
            'insumos': Insumo.query.count(),
            'servicios': ServicioClinico.query.count(),
            'habitaciones': Habitacion.query.count(),
            'camas': Cama.query.count(),
            'consultas': Consulta.query.count(),
            'examenes': Examen.query.count(),
            'emergencias': Emergencia.query.count(),
            'hospitalizaciones': Hospitalizacion.query.count(),
            'cirugias': Cirugia.query.count(),
            'tratamientos': Tratamiento.query.count(),
            'signos_vitales': SignosVitales.query.count(),
            'evaluaciones': EvaluacionEnfermeria.query.count(),
            'curaciones': RegistroCuracionEnfermeria.query.count(),
            'citas': Cita.query.count(),
            'prescripciones': Prescripcion.query.count(),
        }
        print('\n=== Datos de prueba generados ===')
        for tabla, n in resumen.items():
            print(f'  {tabla:22s} {n}')
        print('\nListo. Base de datos actualizada.')


if __name__ == '__main__':
    main()
