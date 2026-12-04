# Esquema de Funciones del Sistema - HistClin v1.3

## 📋 Resumen General
Sistema de gestión médica integrado para clínicas, que incluye gestión de pacientes, consultas, hospitalizaciones, laboratorio, imagenología, farmacia, facturación y más.

---

## 🏥 Módulos Principales

### 1. Gestión de Pacientes
**Funcionalidades:**
- Registro de nuevos pacientes
- Gestión de información personal (DNI, nombre, apellido, fecha nacimiento, género, contacto)
- Historial médico completo
- Registro de seguros médicos
- Afiliación a empresas
- Documentación y archivos adjuntos

**Flujo:**
Registro → Edición → Consulta → Historial → Eliminación

---

### 2. Consultas Médicas
**Funcionalidades:**
- Programación de consultas
- Registro de diagnósticos
- Prescripción de medicamentos
- Generación de recetas
- Seguimiento de tratamientos
- Envío de órdenes de exámenes

**Integraciones:**
- Pacientes
- Médicos
- Farmacia (recetas)
- Laboratorio (órdenes)
- Imagenología (órdenes)

---

### 3. Hospitalizaciones
**Funcionalidades:**
- Admisión de pacientes
- Asignación de camas
- Gestión de médicos tratantes
- Asignación de enfermeras
- Control de días hospitalizados
- Evolución médica
- Suministro de medicamentos
- Alta médica

**Flujo de Hospitalización:**
Emergencia → Hospitalización → Quirófano → Cuarto → Alta

**Integraciones:**
- Emergencias
- Camas
- Médicos
- Enfermeras
- Medicamentos
- Insumos
- Laboratorio (órdenes desde hospitalización)
- Imagenología (órdenes desde hospitalización)

---

### 4. Emergencias
**Funcionalidades:**
- Triage de pacientes
- Registro de urgencias
- Asignación de prioridad
- Vinculación con hospitalizaciones
- Vinculación con cirugías
- Gestión de estados (hospitalizado, en_quirofano, en_cuarto, dado_de_alta)

**Integraciones:**
- Pacientes
- Hospitalizaciones
- Cirugías
- Médicos

---

### 5. Cirugías
**Funcionalidades:**
- Programación de cirugías
- Asignación de médico cirujano
- Asignación de enfermera
- Registro de medicamentos aplicados
- Registro de insumos utilizados
- Control de duración
- Manejo de complicaciones
- Vinculación con hospitalización post-operatoria

**Integraciones:**
- Pacientes
- Médicos
- Enfermeras
- Medicamentos
- Insumos
- Camas (post-operatorio)
- Hospitalizaciones

---

### 6. Laboratorio
**Funcionalidades:**
- Registro de bioanalistas
- Catálogo de tipos de exámenes
- Generación de órdenes de laboratorio
- Carga de resultados de análisis
- Validación de resultados
- Generación de PDFs de resultados
- Envío de resultados por correo
- Facturación de exámenes
- Rangos de referencia
- Marcación de valores anormales

**Flujo de Laboratorio:**
Solicitud → Toma de muestra → Análisis → Carga resultados → Validación → Envío a historia médica → Facturación

**Integraciones:**
- Pacientes
- Médicos solicitantes
- Bioanalistas
- Tipos de examen
- Historial médico
- Facturación

**Estados de Orden:**
- `solicitado`: Orden creada
- `en_proceso`: Muestra tomada y análisis en curso
- `completado`: Resultados cargados
- `validado`: Validado y enviado a historia médica

---

### 7. Imagenología
**Funcionalidades:**
- Registro de técnicos
- Registro de radiólogos
- Catálogo de tipos de estudios
- Generación de órdenes de imagenología
- Programación de estudios
- Carga de informes radiológicos
- Adjuntar archivos (imágenes, videos)
- Validación de informes
- Generación de PDFs de informes
- Envío de informes por correo
- Facturación de estudios

**Flujo de Imagenología:**
Solicitud → Programación → Realización → Informe radiológico → Validación → Envío a historia médica → Facturación

**Integraciones:**
- Pacientes
- Médicos solicitantes
- Técnicos
- Radiólogos
- Tipos de examen
- Historial médico
- Facturación

**Estados de Orden:**
- `solicitado`: Orden creada
- `en_proceso`: Estudio en curso
- `completado`: Informe cargado
- `validado`: Validado y enviado a historia médica

---

### 8. Farmacia
**Funcionalidades:**
- Inventario de medicamentos
- Control de stock
- Prescripción de medicamentos
- Dispensación
- Gestión de presentaciones
- Control de vencimientos

**Integraciones:**
- Consultas (recetas)
- Hospitalizaciones (suministro)
- Cirugías (medicamentos aplicados)

---

### 9. Insumos Médicos
**Funcionalidades:**
- Catálogo de insumos
- Control de inventario
- Registro de uso
- Gestión de categorías

**Integraciones:**
- Cirugías (insumos utilizados)
- Hospitalizaciones

---

### 10. Gestión de Camas
**Funcionalidades:**
- Registro de camas
- Asignación por piso
- Control de ocupación
- Tipos de cama (general, UCI, quirófano)
- Liberación automática al dar de alta

**Integraciones:**
- Hospitalizaciones
- Cirugías (post-operatorio)

---

### 11. Personal Médico
**Funcionalidades:**
- Registro de médicos
- Especialidades médicas
- Gestión de horarios
- Registro de licencias

**Integraciones:**
- Consultas
- Hospitalizaciones
- Cirugías
- Laboratorio (solicitudes)
- Imagenología (solicitudes)

---

### 12. Enfermería
**Funcionalidades:**
- Registro de enfermeras
- Asignación a hospitalizaciones
- Asignación a cirugías
- Gestión de turnos

**Integraciones:**
- Hospitalizaciones
- Cirugías

---

### 13. Bioanalistas
**Funcionalidades:**
- Registro de bioanalistas
- Información profesional (licencia, universidad, especialidad)
- Experiencia laboral
- Asignación a órdenes de laboratorio

**Integraciones:**
- Laboratorio

---

### 14. Técnicos y Radiólogos
**Funcionalidades:**
- Registro de técnicos de imagenología
- Registro de radiólogos
- Información profesional
- Asignación a estudios

**Integraciones:**
- Imagenología

---

### 15. Facturación
**Funcionalidades:**
- Generación de facturas
- Cálculo de subtotal, IVA y total
- Gestión de descuentos
- Registro de métodos de pago
- Control de fechas de vencimiento
- Generación de PDFs de facturas
- Cuentas por cobrar

**Integraciones:**
- Pacientes
- Médicos
- Servicios clínicos
- Laboratorio (facturación de exámenes)
- Imagenología (facturación de estudios)
- Cirugías
- Hospitalizaciones
- Descuentos

---

### 16. Servicios Clínicos
**Funcionalidades:**
- Catálogo de servicios
- Precios
- Categorías
- Asignación a facturas

**Integraciones:**
- Facturación
- Cuentas por cobrar

---

### 17. Seguros Médicos
**Funcionalidades:**
- Registro de aseguradoras
- Planes de cobertura
- Vinculación con pacientes
- Procesamiento de seguros

**Integraciones:**
- Pacientes
- Facturación

---

### 18. Empresas Afiliadoras
**Funcionalidades:**
- Registro de empresas
- Vinculación con pacientes
- Procesamiento corporativo

**Integraciones:**
- Pacientes
- Facturación

---

### 19. Descuentos
**Funcionalidades:**
- Configuración de descuentos
- Tipos (porcentaje, monto directo)
- Aplicación a facturas
- Control de fechas

**Integraciones:**
- Facturación

---

### 20. Cuentas por Cobrar
**Funcionalidades:**
- Registro de deudas
- Vinculación con facturas
- Control de pagos
- Gestión de estados

**Integraciones:**
- Pacientes
- Facturas
- Servicios

---

### 21. Gestión de Usuarios
**Funcionalidades:**
- Registro de usuarios del sistema
- Roles y permisos
- Autenticación
- Control de acceso

**Roles del Sistema:**
- Administrador
- Médico
- Enfermera
- Recepcionista
- Bioanalista
- Técnico de imagenología
- Farmacéutico

---

### 22. Historial Médico
**Funcionalidades:**
- Registro centralizado de historias clínicas
- Síntomas
- Diagnósticos
- Tratamientos
- Observaciones
- Integración con consultas
- Integración con laboratorio
- Integración con imagenología

**Integraciones:**
- Pacientes
- Médicos
- Consultas
- Laboratorio (resultados validados)
- Imagenología (informes validados)

---

### 23. Auditoría y Logs
**Funcionalidades:**
- Registro de acciones del sistema
- Control de cambios
- Auditoría de accesos
- Logs de errores

---

## 🔄 Flujos de Trabajo Integrados

### Flujo de Atención al Paciente

1. **Recepción y Registro**
   - Registro de paciente nuevo o búsqueda de existente
   - Triage en caso de emergencia

2. **Consulta Médica**
   - Programación de consulta
   - Diagnóstico
   - Prescripción de medicamentos
   - Órdenes de laboratorio/imagenología si es necesario

3. **Hospitalización (si es necesario)**
   - Admisión desde emergencia o consulta
   - Asignación de cama
   - Gestión de evolución
   - Órdenes de laboratorio/imagenología desde hospitalización
   - Cirugía si es necesario
   - Alta médica

4. **Exámenes de Laboratorio**
   - Generación de orden
   - Toma de muestra
   - Análisis
   - Carga de resultados
   - Validación
   - Envío a historia médica
   - Facturación

5. **Estudios de Imagenología**
   - Generación de orden
   - Programación
   - Realización
   - Informe radiológico
   - Validación
   - Envío a historia médica
   - Facturación

6. **Facturación**
   - Generación de factura
   - Cálculo de totales
   - Aplicación de descuentos
   - Registro de pago
   - Generación de PDF

---

### Flujo de Cirugía

1. **Programación desde Emergencia/Consulta**
2. **Paso a Quirófano**
3. **Realización de cirugía**
   - Aplicación de medicamentos
   - Uso de insumos
4. **Paso a Cuarto de Recuperación**
5. **Hospitalización Post-operatoria**
6. **Alta**

---

## 📊 Reportes y Estadísticas

### Por Módulo
- Pacientes: Total, activos, por seguro
- Consultas: Por médico, por especialidad, por fecha
- Hospitalizaciones: Ocupación, promedio días, por médico
- Laboratorio: Órdenes por estado, por tipo de examen
- Imagenología: Estudios por estado, por tipo
- Facturación: Ingresos, pendientes, por período
- Cirugías: Realizadas, por tipo, por médico

---

## 🔒 Seguridad y Control de Acceso

### Roles y Permisos
- **Administrador**: Acceso total
- **Médico**: Consultas, pacientes, historial, órdenes
- **Enfermera**: Hospitalizaciones, medicamentos
- **Bioanalista**: Laboratorio completo
- **Técnico**: Imagenología completa
- **Recepcionista**: Pacientes, facturación, citas

### Auditoría
- Registro de todas las acciones críticas
- Logs de accesos
- Control de modificaciones

---

## 🎯 Características Especiales

### Laboratorio e Imagenología
- **Tipos de Examen Predefinidos**: Catálogo con rangos de referencia
- **Integración con Hospitalización**: Generación de órdenes desde hospitalización
- **Validación y Envío a Historia**: Automático al validar
- **Generación de PDFs**: Reportes profesionales con reportlab
- **Envío por Correo**: Notificación de resultados/informes
- **Facturación Directa**: Desde la orden completada

### Gestión de Hospitalizaciones
- **Flujo Completo**: Emergencia → Hospitalización → Quirófano → Cuarto → Alta
- **Control de Camas**: Asignación automática y liberación
- **Evolución Médica**: Registro continuo
- **Suministro de Medicamentos**: Integrado con farmacia

### Facturación
- **Integración con Todos los Servicios**: Laboratorio, imagenología, cirugías, hospitalizaciones
- **Cálculo Automático**: Subtotal, IVA, descuentos
- **PDFs Profesionales**: Generación con reportlab
- **Control de Cuentas**: Cuentas por cobrar

---

## 📱 Integraciones del Sistema

### Modulo Central: Pacientes
Todos los módulos se integran con el módulo de pacientes para mantener la información centralizada.

### Modulo Central: Historial Médico
Consultas, laboratorio e imagenología envían información al historial médico del paciente.

### Modulo Central: Facturación
Todos los servicios generables se integran con el módulo de facturación para control de ingresos.

---

## 🚀 Funcionalidades Futuras Sugeridas

1. **Telemedicina**: Consultas virtuales
2. **Citas Online**: Agendamiento por pacientes
3. **App Móvil**: Acceso para pacientes
4. **Integración con Sistemas de Salud**: Conexión con redes de seguros
5. **Análisis de Datos**: Dashboard de estadísticas en tiempo real
6. **Gestión de Inventario Avanzada**: Alertas de stock bajo
7. **Firma Digital**: Firmas de médicos en recetas y órdenes
8. **Notificaciones**: SMS y push notifications
9. **Integración con Equipos Médicos**: Importación directa de resultados
10. **Facturación Electrónica**: Integración con sistemas fiscales

---

## 📞 Soporte y Mantenimiento

### Documentación Disponible
- Documentación de Laboratorio e Imagenología
- Guía de instalación
- Manual de usuario

### Archivos de Configuración
- `config.py`: Configuración de base de datos y Flask
- `requirements.txt`: Dependencias del sistema
- `migracion_*.py`: Scripts de migración de base de datos

---

## 🎓 Capacitación Requerida

### Por Rol
- **Administrador**: Gestión general del sistema
- **Médico**: Consultas, historial, órdenes
- **Enfermera**: Hospitalizaciones, medicamentos
- **Bioanalista**: Laboratorio completo
- **Técnico**: Imagenología completa
- **Recepcionista**: Pacientes, facturación, citas

---

*Generado automáticamente para HistClin v1.3*
*Fecha: 23/08/2026*
