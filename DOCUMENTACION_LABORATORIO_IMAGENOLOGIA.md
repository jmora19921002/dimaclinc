# Documentación de Implementación - Laboratorio e Imagenología

## 📋 Resumen de Implementación

Se ha implementado completamente el sistema de Laboratorio e Imagenología para HisClin, siguiendo los requerimientos especificados por el usuario.

---

## 🗂️ Estructura de Datos Implementada

### Modelos Especializados Creados

1. **OrdenMedica** (Modelo base)
   - Campos: paciente_id, medico_solicitante_id, fecha_solicitud, prioridad, origen_paciente, motivo, observaciones, estado, servicio_origen, servicio_origen_id, orden_medica_externa, fecha_validacion, validado_por_id
   - Estados: solicitado, en_proceso, completado, validado
   - Origen paciente: interno, externo

2. **OrdenLaboratorio** (Hereda de OrdenMedica)
   - Campos adicionales: tipo_examen_id, bioanalista_id, fecha_toma_muestra, tipo_muestra
   - Relaciones: TipoExamen, Bioanalista, ResultadoLaboratorio

3. **OrdenImagenologia** (Hereda de OrdenMedica)
   - Campos adicionales: tipo_examen_id, tecnico_id, fecha_estudio, area_cuerpo, contraste
   - Relaciones: TipoExamen, Enfermera (técnico), ResultadoImagenologia, AdjuntoExamen

4. **ResultadoLaboratorio**
   - Campos: orden_laboratorio_id, parametro, valor, unidad, rango_referencia, valor_normal, observaciones, anormal, fecha_registro
   - Detecta automáticamente valores anormales según rangos de referencia

5. **ResultadoImagenologia**
   - Campos: orden_imagenologia_id, informe_radiologico, hallazgos, conclusion, tecnica_utilizada, radiologo_id, fecha_informe

6. **AdjuntoExamen**
   - Campos: orden_imagenologia_id, nombre_archivo, ruta_archivo, tipo_archivo, tamano_bytes, descripcion, fecha_subida, subido_por_id
   - Soporta: imágenes, PDFs, DICOM

### Ampliación de TipoExamen

- **Campos agregados:** servicio (laboratorio/imagenologia), rangos_referencia (JSON), parametros (JSON)
- **Rangos de referencia:** Estructura JSON con min, max, unidad, valor_normal por parámetro
- **Tipos de examen predefinidos:** 4 de laboratorio y 5 de imagenología en la migración

---

## 🎨 Pantallas Implementadas

### Laboratorio

1. **`/laboratorio`** - Cola de trabajo
   - Filtros: estado, origen paciente, prioridad
   - Tabla con información completa de órdenes
   - Acciones: ver detalle, cargar resultados, validar
   - Indicadores visuales de prioridad y estado

2. **`/laboratorio/nueva_orden`** - Crear orden
   - Toggle paciente interno/externo
   - Búsqueda/creación de paciente externo
   - Selección de tipo de examen con preparación
   - Selección de prioridad y médico solicitante

3. **`/laboratorio/cargar_resultados/<id>`** - Cargar resultados
   - Selección de bioanalista responsable
   - Formulario dinámico de parámetros según tipo de examen
   - Comparación automática con rangos de referencia
   - Indicadores visuales de valores anormales

### Imagenología

1. **`/imagenologia`** - Cola de estudios
   - Filtros: estado, origen paciente, prioridad
   - Tabla con información completa de órdenes
   - Acciones: ver detalle, cargar informe, validar
   - Indicadores de contraste y área del cuerpo

2. **`/imagenologia/nueva_orden`** - Crear orden
   - Toggle paciente interno/externo
   - Selección de tipo de estudio con preparación
   - Selección de área del cuerpo
   - Opción de contraste

3. **`/imagenologia/cargar_informe/<id>`** - Cargar informe
   - Selección de técnico responsable
   - Formulario de informe radiológico completo
   - Campos: informe, hallazgos, conclusión, técnica
   - Upload de archivos adjuntos (imágenes, PDFs, DICOM)
   - Gestión de archivos adjuntos existentes

### Hospitalización

1. **`/hospitalizaciones/<id>/orden_laboratorio`** - Generar orden desde hospitalización
   - Contexto del paciente hospitalizado
   - Selección de tipo de examen
   - Prioridad y motivo

2. **`/hospitalizaciones/<id>/orden_imagenologia`** - Generar orden desde hospitalización
   - Contexto del paciente hospitalizado
   - Selección de tipo de estudio
   - Área del cuerpo y contraste

3. **Botones agregados en hospitalizaciones/index.html**
   - Botón "Laboratorio" para generar órdenes de laboratorio
   - Botón "Imagenología" para generar órdenes de imagenología

---

## 🔧 Configuración Requerida

### 1. Ejecutar Migración de Base de Datos

```bash
# En el directorio del proyecto
sqlite3 histclin.db < migracion_laboratorio_imagenologia.sql
```

**La migración incluye:**
- Modificación de tabla `tipo_examen` (agregar servicio, rangos_referencia, parametros)
- Creación de tablas: `ordenes_medicas`, `ordenes_laboratorio`, `ordenes_imagenologia`
- Creación de tablas: `resultado_laboratorio`, `resultado_imagenologia`, `adjunto_examen`
- Inserción de 9 tipos de examen de ejemplo (4 laboratorio, 5 imagenología)

### 2. Verificar Directorios de Uploads

Los directorios ya han sido creados:
- `static/uploads/`
- `static/uploads/imagenologia/`

### 3. Actualizar Menú de Navegación

El menú en `base.html` ya ha sido actualizado con las nuevas rutas:
- Laboratorio: `/laboratorio`
- Imagenología: `/imagenologia`

---

## 🔄 Flujos de Trabajo Implementados

### Flujo de Laboratorio

1. **Solicitud de Orden**
   - Paciente interno: Desde consulta/hospitalización
   - Paciente externo: Registro rápido + orden física externa

2. **Cola de Trabajo**
   - Filtros por estado, origen, prioridad
   - Visualización de información completa

3. **Carga de Resultados**
   - Selección de bioanalista
   - Ingreso de valores por parámetro
   - Comparación automática con rangos de referencia
   - Detección de valores anormales

4. **Validación**
   - Marca como validado
   - Agrega automáticamente a `HistorialMedico` del paciente
   - Registro de usuario y fecha de validación

### Flujo de Imagenología

1. **Solicitud de Orden**
   - Paciente interno: Desde consulta/hospitalización
   - Paciente externo: Registro rápido + orden física externa
   - Selección de área del cuerpo y contraste

2. **Cola de Trabajo**
   - Filtros por estado, origen, prioridad
   - Visualización de información completa

3. **Carga de Informe**
   - Selección de técnico
   - Formulario completo de informe radiológico
   - Upload de archivos adjuntos
   - Asignación de radiólogo

4. **Validación**
   - Marca como validado
   - Agrega automáticamente a `HistorialMedico` del paciente
   - Registro de usuario y fecha de validación

---

## 📊 Tipos de Examen Predefinidos

### Laboratorio (4 tipos)

1. **HEMO - Hemograma Completo**
   - Categoría: Hematología
   - Precio: 150.00
   - Tiempo: 1 hora
   - Preparación: Ayuno 8 horas
   - Parámetros: hemoglobina, hematocrito, leucocitos, plaquetas

2. **GLUC - Glucosa en Sangre**
   - Categoría: Bioquímica
   - Precio: 80.00
   - Tiempo: 30 minutos
   - Preparación: Ayuno 8 horas
   - Parámetros: glucosa

3. **UREA - Urea en Sangre**
   - Categoría: Bioquímica
   - Precio: 60.00
   - Tiempo: 30 minutos
   - Preparación: Sin preparación especial
   - Parámetros: urea

4. **CREA - Creatinina**
   - Categoría: Bioquímica
   - Precio: 70.00
   - Tiempo: 30 minutos
   - Preparación: Sin preparación especial
   - Parámetros: creatinina

### Imagenología (5 tipos)

1. **RX_TORAX - Radiografía de Tórax**
   - Categoría: Radiología
   - Precio: 250.00
   - Tiempo: 15 minutos
   - Preparación: Sin preparación especial

2. **RX_ABDOMEN - Radiografía de Abdomen**
   - Categoría: Radiología
   - Precio: 250.00
   - Tiempo: 15 minutos
   - Preparación: Ayuno 4 horas

3. **TC_CRANEO - Tomografía de Cráneo**
   - Categoría: Tomografía
   - Precio: 800.00
   - Tiempo: 30 minutos
   - Preparación: Sin preparación especial

4. **ECO_ABDOMINAL - Ecografía Abdominal**
   - Categoría: Ecografía
   - Precio: 400.00
   - Tiempo: 20 minutos
   - Preparación: Ayuno 6 horas

5. **RMN_COLUMNA - Resonancia de Columna**
   - Categoría: Resonancia
   - Precio: 1200.00
   - Tiempo: 45 minutos
   - Preparación: Sin preparación especial

---

## 🎯 Características Especiales

### Detección Automática de Valores Anormales

El sistema compara automáticamente los valores ingresados con los rangos de referencia:

```python
if valor_num < rango['min'] or valor_num > rango['max']:
    resultado.anormal = True
```

### Gestión de Pacientes Externos

- Búsqueda automática por DNI
- Creación de paciente si no existe
- Referencia a orden médica física externa
- Integración completa con sistema de pacientes

### Integración con Historia Médica

Al validar una orden, se crea automáticamente un registro en `HistorialMedico`:

```python
historial = HistorialMedico(
    paciente_id=orden.paciente_id,
    medico_id=orden.medico_solicitante_id,
    tipo_registro='resultado_laboratorio' o 'resultado_imagenologia',
    descripcion=f'Resultados de {tipo}: {nombre}',
    datos_clinicos=json.dumps({...})
)
```

### Gestión de Archivos Adjuntos

- Upload de imágenes, PDFs, DICOM
- Almacenamiento en `static/uploads/imagenologia/`
- Metadatos: nombre, tipo, tamaño, descripción
- Visualización y eliminación desde la interfaz

---

## 🚀 Próximos Pasos Recomendados

1. **Ejecutar la migración SQL** para crear las tablas en la base de datos
2. **Probar los flujos completos** con datos de prueba
3. **Configurar tipos de examen adicionales** según necesidades específicas
4. **Personalizar rangos de referencia** según estándares de la institución
5. **Implementar integración con consultas médicas** (similar a hospitalización)
6. **Agregar reportes y estadísticas** de laboratorio e imagenología
7. **Implementar impresión de resultados** en formato PDF

---

## 📁 Archivos Modificados/Creados

### Backend (`app.py`)
- Modelos: OrdenMedica, OrdenLaboratorio, OrdenImagenologia, ResultadoLaboratorio, ResultadoImagenologia, AdjuntoExamen
- Ampliación: TipoExamen (servicio, rangos_referencia, parametros)
- Rutas: 9 nuevas rutas para laboratorio e imagenología
- Integración: 2 rutas para hospitalización

### Frontend (Templates)
- **Laboratorio:** `templates/laboratorio/index.html`, `nueva_orden.html`, `cargar_resultados.html`
- **Imagenología:** `templates/imagenologia/index.html`, `nueva_orden.html`, `cargar_informe.html`
- **Hospitalización:** `templates/hospitalizaciones/orden_laboratorio.html`, `orden_imagenologia.html`
- **Base:** `templates/base.html` (actualización de menú)

### Base de Datos
- **Migración:** `migracion_laboratorio_imagenologia.sql`
- **Directorios:** `static/uploads/imagenologia/`

---

## ⚠️ Notas Importantes

1. **Polimorfismo SQLAlchemy:** Los modelos usan herencia polimórfica, lo que permite consultas unificadas sobre `OrdenMedica` y obtener instancias específicas.

2. **JSON Fields:** Los campos `rangos_referencia` y `parametros` almacenan datos en formato JSON para flexibilidad.

3. **Rutas existentes:** Se mantuvieron las rutas existentes de `examenes` para compatibilidad con el sistema anterior.

4. **Validación:** La validación de órdenes crea automáticamente registros en `HistorialMedico` para integración con el sistema de historias clínicas.

5. **Archivos adjuntos:** Los archivos se almacenan en el sistema de archivos local, no en la base de datos.

---

## 📞 Soporte

Para cualquier problema o pregunta sobre la implementación, revisar:
- El archivo de migración SQL para estructura de base de datos
- Los templates HTML para lógica de interfaz
- Las rutas en app.py para lógica de negocio

La implementación está completa y lista para ser probada después de ejecutar la migración de base de datos.