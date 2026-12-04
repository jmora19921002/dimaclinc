# Diccionario de Datos — Dima Clinic (histclin v1.3)

Generado automáticamente a partir de los modelos SQLAlchemy
(app.py, routes/clinico.py, routes/financiero.py, routes/habitaciones.py).

Convención: las BD existentes pueden tener columnas extra añadidas por ALTER en
runtime (asegurar_esquema_*). Los tipos son los genéricos de SQLAlchemy; el DDL
equivalente para MySQL 8 está en sql/modulos_clinicos.sql y sql/bancos_habitaciones.sql.

| # | Tabla | Campos | | |
|---|-------|--------|---|---|

## acceso_directo

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `usuario_id` | INTEGER | NOT NULL | usuario.id |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `url` | VARCHAR(200) | NOT NULL | — |
| `icono` | VARCHAR(50) | default: 'fas fa-link' | — |
| `orden` | INTEGER | — | — |

## adjunto_examen

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `orden_imagenologia_id` | INTEGER | NOT NULL | ordenes_imagenologia.id |
| `nombre_archivo` | VARCHAR(200) | NOT NULL | — |
| `ruta_archivo` | VARCHAR(500) | NOT NULL | — |
| `tipo_archivo` | VARCHAR(50) | — | — |
| `tamano_bytes` | INTEGER | — | — |
| `descripcion` | TEXT | — | — |
| `fecha_subida` | DATETIME | default: generado en Python | — |
| `subido_por_id` | INTEGER | — | usuario.id |

## administracion_tratamiento_enfermeria

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `hospitalizacion_id` | INTEGER | — | hospitalizacion.id |
| `tratamiento_id` | INTEGER | — | tratamiento.id |
| `medicamento_id` | INTEGER | — | medicamento.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `fecha_administracion` | DATETIME | default: generado en Python | — |
| `dosis` | VARCHAR(50) | — | — |
| `via_administracion` | VARCHAR(50) | — | — |
| `frecuencia` | VARCHAR(50) | — | — |
| `observaciones` | TEXT | — | — |
| `reacciones_adversas` | TEXT | — | — |

## admisiones

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `tipo_atencion` | VARCHAR(11) | NOT NULL, default: 'Consulta' | — |
| `motivo_consulta` | TEXT | — | — |
| `remitente` | VARCHAR(10) | NOT NULL, default: 'Particular' | — |
| `acompanante_nombre` | VARCHAR(150) | — | — |
| `acompanante_telefono` | VARCHAR(30) | — | — |
| `estado` | VARCHAR(13) | NOT NULL, default: 'En Espera' | — |
| `fecha_ingreso` | DATETIME | NOT NULL, default: generado en Python | — |
| `fecha_atencion` | DATETIME | — | — |
| `registrado_por` | VARCHAR(100) | — | — |

## ajuste_inventario

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `tipo` | VARCHAR(30) | NOT NULL | — |
| `medicamento_id` | INTEGER | — | medicamento.id |
| `insumo_id` | INTEGER | — | insumo.id |
| `almacen_id` | INTEGER | — | almacen.id |
| `cantidad` | FLOAT | NOT NULL | — |
| `cantidad_anterior` | FLOAT | — | — |
| `cantidad_nueva` | FLOAT | — | — |
| `costo_unitario` | FLOAT | — | — |
| `motivo` | VARCHAR(200) | — | — |
| `referencia` | VARCHAR(100) | — | — |
| `observaciones` | TEXT | — | — |
| `fecha_ajuste` | DATETIME | default: generado en Python | — |
| `registrado_por_id` | INTEGER | — | usuario.id |

## alerta

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `tipo` | VARCHAR(50) | NOT NULL | — |
| `titulo` | VARCHAR(200) | NOT NULL | — |
| `contenido` | TEXT | NOT NULL | — |
| `fecha_creacion` | DATETIME | default: generado en Python | — |
| `usuario_creador_id` | INTEGER | — | usuario.id |
| `activa` | BOOLEAN | — | — |

## almacen

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `ubicacion` | VARCHAR(200) | — | — |
| `responsable` | VARCHAR(100) | — | — |
| `activo` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## analisis_bioanalista

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `bioanalista_id` | INTEGER | NOT NULL | bioanalista.id |
| `examen_id` | INTEGER | NOT NULL | examen.id |
| `fecha_analisis` | DATETIME | default: generado en Python | — |
| `resultados` | TEXT | — | — |
| `observaciones` | TEXT | — | — |

## arqueo_caja

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `caja_id` | INTEGER | NOT NULL | cajas.id |
| `fecha_arqueo` | DATETIME | NOT NULL, default: generado en Python | — |
| `monto_sistema` | FLOAT | NOT NULL | — |
| `monto_contado` | FLOAT | NOT NULL | — |
| `diferencia` | FLOAT | NOT NULL | — |
| `observaciones` | TEXT | — | — |
| `responsable_id` | INTEGER | — | usuario.id |

## asiento_contable

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `fecha` | DATETIME | default: generado en Python | — |
| `descripcion` | VARCHAR(300) | NOT NULL | — |
| `tipo` | VARCHAR(20) | default: 'ingreso' | — |
| `referencia` | VARCHAR(100) | — | — |
| `referencia_id` | INTEGER | — | — |
| `total_debe` | FLOAT | — | — |
| `total_haber` | FLOAT | — | — |
| `estado` | VARCHAR(20) | default: 'borrador' | — |
| `creado_por_id` | INTEGER | — | usuario.id |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## balance_hidrico

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `hospitalizacion_id` | INTEGER | NOT NULL | hospitalizacion.id |
| `enfermera_id` | INTEGER | — | enfermera.id |
| `tipo` | VARCHAR(7) | NOT NULL | — |
| `descripcion` | VARCHAR(200) | — | — |
| `cantidad_ml` | FLOAT | NOT NULL | — |
| `fecha_registro` | DATETIME | NOT NULL, default: generado en Python | — |

## bancos

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `codigo` | VARCHAR(10) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL, UNIQUE | — |
| `activo` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## bioanalista

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `rif` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `apellido` | VARCHAR(100) | NOT NULL | — |
| `tipo` | VARCHAR(50) | — | — |
| `direccion` | TEXT | — | — |
| `email` | VARCHAR(120) | NOT NULL, UNIQUE | — |
| `telefono` | VARCHAR(20) | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `activo` | BOOLEAN | — | — |
| `cedula` | VARCHAR(20) | — | — |
| `fecha_nacimiento` | DATE | — | — |
| `genero` | VARCHAR(10) | — | — |
| `telefono_secundario` | VARCHAR(20) | — | — |
| `licencia` | VARCHAR(50) | — | — |
| `universidad` | VARCHAR(100) | — | — |
| `anio_graduacion` | INTEGER | — | — |
| `experiencia_anos` | INTEGER | — | — |
| `horario` | VARCHAR(200) | — | — |
| `areas_especializacion` | TEXT | — | — |
| `certificaciones` | TEXT | — | — |
| `fecha_contratacion` | DATE | — | — |
| `tipo_contrato` | VARCHAR(50) | — | — |
| `turno` | VARCHAR(50) | — | — |
| `sueldo` | FLOAT | — | — |
| `observaciones` | TEXT | — | — |

## cajas

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `nombre` | VARCHAR(100) | NOT NULL, UNIQUE | — |
| `moneda` | VARCHAR(5) | NOT NULL, default: 'Bs' | — |
| `saldo_actual` | FLOAT | — | — |
| `activo` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## cama

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `piso` | VARCHAR(20) | — | — |
| `habitacion` | VARCHAR(30) | — | — |
| `tipo` | VARCHAR(50) | — | — |
| `ocupada` | BOOLEAN | — | — |
| `paciente_id` | INTEGER | — | paciente.id |
| `fecha_ocupacion` | DATETIME | — | — |
| `observaciones` | TEXT | — | — |
| `habitacion_id` | INTEGER | — | habitaciones.id |
| `codigo_cama` | VARCHAR(20) | — | — |
| `estado_cama` | VARCHAR(20) | — | — |

## cirugia

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `emergencia_id` | INTEGER | — | emergencia.id |
| `fecha_cirugia` | DATETIME | default: generado en Python | — |
| `tipo_cirugia` | VARCHAR(100) | NOT NULL | — |
| `duracion_horas` | FLOAT | NOT NULL | — |
| `cantidad_medicos` | INTEGER | NOT NULL | — |
| `insumos_usados` | TEXT | — | — |
| `medicamentos_aplicados` | TEXT | — | — |
| `medicos_adicionales` | TEXT | — | — |
| `enfermeras_adicionales` | TEXT | — | — |
| `complicacion` | TEXT | — | — |
| `observaciones` | TEXT | — | — |
| `estado_post_operatorio` | VARCHAR(50) | — | — |
| `insumos_quirofano` | TEXT | — | — |
| `tratamientos_inmediatos` | TEXT | — | — |
| `observaciones_egreso` | TEXT | — | — |

## cita

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `fecha_hora` | DATETIME | NOT NULL | — |
| `motivo` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'programada' | — |
| `tipo` | VARCHAR(50) | default: 'consulta' | — |
| `duracion_minutos` | INTEGER | — | — |
| `observaciones` | TEXT | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## comunicado

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `titulo` | VARCHAR(200) | NOT NULL | — |
| `contenido` | TEXT | NOT NULL | — |
| `fecha_publicacion` | DATETIME | default: generado en Python | — |
| `fecha_expiracion` | DATETIME | — | — |
| `autor_id` | INTEGER | NOT NULL | usuario.id |
| `activo` | BOOLEAN | — | — |

## configuracion_alerta

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `tipo_alerta` | VARCHAR(50) | NOT NULL | — |
| `parametros_json` | TEXT | — | — |
| `activa` | BOOLEAN | — | — |
| `fecha_modificacion` | DATETIME | default: generado en Python | — |

## consulta

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `fecha_consulta` | DATETIME | default: generado en Python | — |
| `motivo` | TEXT | NOT NULL | — |
| `examenes_realizados` | TEXT | — | — |
| `tratamiento_aplicado` | TEXT | — | — |
| `observaciones` | TEXT | — | — |
| `ordenes_medicas` | TEXT | — | — |

## cuenta_contable

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `codigo` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(150) | NOT NULL | — |
| `tipo` | VARCHAR(20) | NOT NULL | — |
| `categoria` | VARCHAR(100) | — | — |
| `nivel` | INTEGER | — | — |
| `cuenta_padre_id` | INTEGER | — | cuenta_contable.id |
| `descripcion` | TEXT | — | — |
| `activa` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## cuenta_por_cobrar

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `factura_id` | INTEGER | — | factura.id |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `emergencia_id` | INTEGER | — | emergencia.id |
| `concepto` | VARCHAR(200) | NOT NULL | — |
| `monto_total` | FLOAT | NOT NULL | — |
| `monto_pendiente` | FLOAT | NOT NULL | — |
| `fecha` | DATETIME | default: generado en Python | — |
| `fecha_vencimiento` | DATE | — | — |
| `estado` | VARCHAR(20) | default: 'pendiente' | — |

## cuentas_bancarias

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `banco_id` | INTEGER | NOT NULL | bancos.id |
| `numero_cuenta` | VARCHAR(25) | NOT NULL, UNIQUE | — |
| `tipo_cuenta` | VARCHAR(15) | NOT NULL, default: 'Corriente' | — |
| `titular` | VARCHAR(100) | — | — |
| `rif` | VARCHAR(20) | — | — |
| `moneda` | VARCHAR(5) | NOT NULL, default: 'Bs' | — |
| `saldo_actual` | FLOAT | — | — |
| `activo` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## cuentas_por_pagar

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `proveedor_id` | INTEGER | — | proveedor.id |
| `compra_id` | INTEGER | — | registro_compra.id |
| `documento` | VARCHAR(50) | — | — |
| `concepto` | VARCHAR(200) | NOT NULL | — |
| `monto_total` | FLOAT | NOT NULL | — |
| `monto_pendiente` | FLOAT | NOT NULL | — |
| `fecha` | DATETIME | NOT NULL, default: generado en Python | — |
| `fecha_vencimiento` | DATE | — | — |
| `estado` | VARCHAR(15) | NOT NULL, default: 'pendiente' | — |
| `pagado_por_id` | INTEGER | — | usuario.id |

## despacho_medicamento

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero_despacho` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | — | medico.id |
| `medicamento_id` | INTEGER | NOT NULL | medicamento.id |
| `cantidad` | INTEGER | NOT NULL | — |
| `precio_unitario` | FLOAT | — | — |
| `total` | FLOAT | — | — |
| `indicaciones` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'despachado' | — |
| `despachado_por_id` | INTEGER | — | usuario.id |
| `fecha` | DATETIME | default: generado en Python | — |

## emergencia

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `fecha_emergencia` | DATETIME | default: generado en Python | — |
| `motivo` | TEXT | NOT NULL | — |
| `medicamentos_aplicados` | TEXT | — | — |
| `instrumentos_aplicados` | TEXT | — | — |
| `tiempo_observacion` | VARCHAR(50) | — | — |
| `tratamiento_aplicado` | BOOLEAN | — | — |
| `observaciones` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'pendiente' | — |
| `fecha_hospitalizacion` | DATETIME | — | — |
| `fecha_quirofano` | DATETIME | — | — |
| `fecha_cuarto` | DATETIME | — | — |
| `fecha_alta` | DATETIME | — | — |
| `tratamiento_id` | INTEGER | — | tratamiento.id |
| `cirugia_id` | INTEGER | — | cirugia.id |
| `hospitalizacion_id` | INTEGER | — | hospitalizacion.id |

## empresa

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `razon_social` | VARCHAR(200) | NOT NULL | — |
| `rif` | VARCHAR(20) | NOT NULL | — |
| `direccion` | TEXT | NOT NULL | — |
| `logo` | VARCHAR(200) | — | — |
| `correo_emisor` | VARCHAR(120) | — | — |
| `correo_password` | VARCHAR(120) | — | — |
| `smtp_server` | VARCHAR(120) | — | — |
| `smtp_port` | VARCHAR(10) | — | — |

## empresa_afiliadora

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `nombre` | VARCHAR(150) | NOT NULL | — |
| `rif` | VARCHAR(20) | UNIQUE | — |
| `telefono` | VARCHAR(20) | — | — |
| `direccion` | TEXT | — | — |
| `contacto` | VARCHAR(100) | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## enfermera

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `rif` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `apellido` | VARCHAR(100) | NOT NULL | — |
| `especialidad` | VARCHAR(100) | — | — |
| `telefono` | VARCHAR(20) | — | — |
| `email` | VARCHAR(120) | — | — |
| `horario` | VARCHAR(200) | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## evaluacion_enfermeria

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `hospitalizacion_id` | INTEGER | — | hospitalizacion.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `fecha_evaluacion` | DATETIME | default: generado en Python | — |
| `nivel_conciencia` | VARCHAR(50) | — | — |
| `estado_piel` | TEXT | — | — |
| `estado_mucosas` | TEXT | — | — |
| `estado_respiratorio` | TEXT | — | — |
| `estado_cardiovascular` | TEXT | — | — |
| `estado_gastrointestinal` | TEXT | — | — |
| `estado_genitourinario` | TEXT | — | — |
| `estado_musculoesqueletico` | TEXT | — | — |
| `nivel_dolor` | INTEGER | — | — |
| `observaciones` | TEXT | — | — |

## examen

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_solicitante_id` | INTEGER | NOT NULL | medico.id |
| `fecha_solicitud` | DATETIME | default: generado en Python | — |
| `fecha_realizacion` | DATETIME | — | — |
| `motivo` | TEXT | NOT NULL | — |
| `tipo_examen` | VARCHAR(100) | NOT NULL | — |
| `valores_resultados` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'solicitado' | — |
| `observaciones` | TEXT | — | — |

## factura

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero_factura` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | — | medico.id |
| `fecha_emision` | DATETIME | default: generado en Python | — |
| `fecha_vencimiento` | DATE | — | — |
| `subtotal` | FLOAT | — | — |
| `descuento` | FLOAT | — | — |
| `impuesto` | FLOAT | — | — |
| `total` | FLOAT | — | — |
| `monto_pagado` | FLOAT | — | — |
| `metodo_pago` | VARCHAR(50) | default: 'efectivo' | — |
| `estado` | VARCHAR(20) | default: 'emitida' | — |
| `observaciones` | TEXT | — | — |
| `creado_por_id` | INTEGER | — | usuario.id |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## factura_item

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `factura_id` | INTEGER | NOT NULL | factura.id |
| `servicio_id` | INTEGER | — | servicio_clinico.id |
| `descripcion` | VARCHAR(200) | NOT NULL | — |
| `cantidad` | FLOAT | — | — |
| `precio_unitario` | FLOAT | NOT NULL | — |
| `subtotal` | FLOAT | NOT NULL | — |

## habitaciones

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL | — |
| `piso` | VARCHAR(20) | — | — |
| `tipo` | VARCHAR(20) | NOT NULL, default: 'General' | — |
| `estado` | VARCHAR(20) | NOT NULL, default: 'Disponible' | — |
| `observaciones` | TEXT | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
* ⛓ Índice único compuesto: (numero, piso)

## historial_medico

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `fecha_consulta` | DATETIME | default: generado en Python | — |
| `sintomas` | TEXT | — | — |
| `diagnostico` | TEXT | — | — |
| `tratamiento` | TEXT | — | — |
| `observaciones` | TEXT | — | — |

## honorario_medico

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `servicio` | VARCHAR(150) | NOT NULL | — |
| `tipo` | VARCHAR(20) | NOT NULL, default: 'monto_directo' | — |
| `valor` | FLOAT | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `activo` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `honorario_emergencia` | FLOAT | — | — |

## hospitalizacion

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `fecha_ingreso` | DATETIME | default: generado en Python | — |
| `dias_hospitalizado` | INTEGER | NOT NULL | — |
| `observaciones` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'activa' | — |
| `fecha_egreso` | DATETIME | — | — |
| `emergencia_id` | INTEGER | — | emergencia.id |
| `cama_id` | INTEGER | — | cama.id |
| `sintomas_ingreso` | TEXT | — | — |
| `condiciones_especiales` | TEXT | — | — |

## insumo

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `codigo` | VARCHAR(50) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `stock` | INTEGER | — | — |
| `stock_minimo` | INTEGER | — | — |
| `precio_unitario` | FLOAT | NOT NULL | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## linea_contable

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `asiento_id` | INTEGER | NOT NULL | asiento_contable.id |
| `cuenta_codigo` | VARCHAR(30) | NOT NULL | — |
| `cuenta_nombre` | VARCHAR(150) | NOT NULL | — |
| `tipo` | VARCHAR(10) | NOT NULL | — |
| `monto` | FLOAT | NOT NULL | — |
| `descripcion` | VARCHAR(200) | — | — |

## log_auditoria

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `usuario_id` | INTEGER | — | usuario.id |
| `accion` | VARCHAR(100) | NOT NULL | — |
| `modulo` | VARCHAR(50) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `fecha` | DATETIME | default: generado en Python | — |
| `ip_address` | VARCHAR(45) | — | — |
| `user_agent` | VARCHAR(255) | — | — |

## medicamento

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `codigo` | VARCHAR(50) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `principio_activo` | VARCHAR(100) | — | — |
| `presentacion` | VARCHAR(100) | — | — |
| `categoria` | VARCHAR(80) | — | — |
| `ubicacion` | VARCHAR(80) | — | — |
| `proveedor_id` | INTEGER | — | proveedor.id |
| `stock` | INTEGER | — | — |
| `stock_minimo` | INTEGER | — | — |
| `precio_unitario` | FLOAT | NOT NULL | — |
| `fecha_vencimiento` | DATE | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `activo` | BOOLEAN | — | — |

## medico

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `dni` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `apellido` | VARCHAR(100) | NOT NULL | — |
| `especialidad` | VARCHAR(100) | NOT NULL | — |
| `telefono` | VARCHAR(20) | — | — |
| `email` | VARCHAR(120) | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## mensaje

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `remitente_id` | INTEGER | NOT NULL | usuario.id |
| `destinatario_id` | INTEGER | NOT NULL | usuario.id |
| `asunto` | VARCHAR(200) | — | — |
| `contenido` | TEXT | NOT NULL | — |
| `leido` | BOOLEAN | — | — |
| `fecha` | DATETIME | default: generado en Python | — |

## mensaje_chat

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `remitente` | VARCHAR(100) | NOT NULL | — |
| `destinatario` | VARCHAR(100) | NOT NULL | — |
| `mensaje` | TEXT | NOT NULL | — |
| `fecha` | DATETIME | default: generado en Python | — |

## movimiento_inventario

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `medicamento_id` | INTEGER | NOT NULL | medicamento.id |
| `tipo` | VARCHAR(20) | NOT NULL | — |
| `cantidad` | INTEGER | NOT NULL | — |
| `stock_anterior` | INTEGER | — | — |
| `stock_nuevo` | INTEGER | — | — |
| `motivo` | VARCHAR(200) | — | — |
| `referencia` | VARCHAR(100) | — | — |
| `usuario_id` | INTEGER | — | usuario.id |
| `fecha` | DATETIME | default: generado en Python | — |

## movimientos_caja

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `tipo` | VARCHAR(10) | NOT NULL | — |
| `origen` | VARCHAR(20) | NOT NULL, default: 'Efectivo' | — |
| `referencia` | VARCHAR(100) | — | — |
| `concepto` | VARCHAR(200) | — | — |
| `monto` | FLOAT | NOT NULL | — |
| `caja_id` | INTEGER | NOT NULL | cajas.id |
| `cuenta_bancaria_id` | INTEGER | — | cuentas_bancarias.id |
| `factura_id` | INTEGER | — | factura.id |
| `compra_id` | INTEGER | — | registro_compra.id |
| `fecha` | DATETIME | NOT NULL, default: generado en Python | — |
| `registrado_por_id` | INTEGER | — | usuario.id |

## nota_ajuste

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `tipo` | VARCHAR(10) | NOT NULL | — |
| `factura_id` | INTEGER | NOT NULL | factura.id |
| `motivo` | VARCHAR(200) | NOT NULL | — |
| `monto` | FLOAT | NOT NULL | — |
| `impuesto` | FLOAT | — | — |
| `total` | FLOAT | NOT NULL | — |
| `estado` | VARCHAR(20) | default: 'emitida' | — |
| `observaciones` | TEXT | — | — |
| `fecha` | DATETIME | default: generado en Python | — |
| `creado_por_id` | INTEGER | — | usuario.id |

## nota_compartida

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `autor_id` | INTEGER | NOT NULL | usuario.id |
| `paciente_id` | INTEGER | — | paciente.id |
| `titulo` | VARCHAR(200) | NOT NULL | — |
| `contenido` | TEXT | NOT NULL | — |
| `fecha` | DATETIME | default: generado en Python | — |
| `tipo` | VARCHAR(50) | — | — |

## orden_compra

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `proveedor_id` | INTEGER | NOT NULL | proveedor.id |
| `fecha_emision` | DATETIME | default: generado en Python | — |
| `fecha_entrega_esperada` | DATE | — | — |
| `estado` | VARCHAR(20) | default: 'borrador' | — |
| `observaciones` | TEXT | — | — |
| `subtotal` | FLOAT | — | — |
| `impuesto` | FLOAT | — | — |
| `total` | FLOAT | — | — |
| `creado_por_id` | INTEGER | — | usuario.id |
| `aprobado_por_id` | INTEGER | — | usuario.id |
| `fecha_aprobacion` | DATETIME | — | — |

## orden_compra_item

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `orden_id` | INTEGER | NOT NULL | orden_compra.id |
| `medicamento_id` | INTEGER | — | medicamento.id |
| `insumo_id` | INTEGER | — | insumo.id |
| `descripcion` | VARCHAR(200) | — | — |
| `cantidad` | FLOAT | NOT NULL | — |
| `cantidad_recibida` | FLOAT | — | — |
| `precio_unitario` | FLOAT | NOT NULL | — |
| `subtotal` | FLOAT | — | — |

## ordenes_imagenologia

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | ordenes_medicas.id |
| `tipo_examen_id` | INTEGER | NOT NULL | tipo_examen.id |
| `tecnico_id` | INTEGER | — | enfermera.id |
| `fecha_estudio` | DATETIME | — | — |
| `area_cuerpo` | VARCHAR(100) | — | — |
| `contraste` | BOOLEAN | — | — |

## ordenes_laboratorio

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | ordenes_medicas.id |
| `tipo_examen_id` | INTEGER | NOT NULL | tipo_examen.id |
| `bioanalista_id` | INTEGER | — | bioanalista.id |
| `fecha_toma_muestra` | DATETIME | — | — |
| `tipo_muestra` | VARCHAR(50) | — | — |

## ordenes_medicas

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_solicitante_id` | INTEGER | NOT NULL | medico.id |
| `fecha_solicitud` | DATETIME | default: generado en Python | — |
| `prioridad` | VARCHAR(20) | default: 'normal' | — |
| `origen_paciente` | VARCHAR(20) | default: 'interno' | — |
| `motivo` | TEXT | NOT NULL | — |
| `observaciones` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'solicitado' | — |
| `servicio_origen` | VARCHAR(50) | — | — |
| `servicio_origen_id` | INTEGER | — | — |
| `orden_medica_externa` | VARCHAR(200) | — | — |
| `fecha_validacion` | DATETIME | — | — |
| `validado_por_id` | INTEGER | — | usuario.id |
| `tipo_servicio` | VARCHAR(20) | — | — |

## paciente

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `dni` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `apellido` | VARCHAR(100) | NOT NULL | — |
| `fecha_nacimiento` | DATE | NOT NULL | — |
| `genero` | VARCHAR(10) | NOT NULL | — |
| `telefono` | VARCHAR(20) | — | — |
| `email` | VARCHAR(120) | — | — |
| `direccion` | TEXT | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `uuid_token` | VARCHAR(64) | UNIQUE | — |
| `grupo_sanguineo` | VARCHAR(10) | — | — |
| `alergias` | TEXT | — | — |
| `seguro_id` | INTEGER | — | seguro.id |
| `empresa_afiliadora_id` | INTEGER | — | empresa_afiliadora.id |

## pago

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `factura_id` | INTEGER | NOT NULL | factura.id |
| `monto` | FLOAT | NOT NULL | — |
| `fecha` | DATETIME | default: generado en Python | — |
| `metodo_pago` | VARCHAR(50) | default: 'efectivo' | — |
| `referencia` | VARCHAR(100) | — | — |
| `observaciones` | TEXT | — | — |
| `registrado_por_id` | INTEGER | — | usuario.id |

## pago_honorario

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `factura_id` | INTEGER | NOT NULL | factura.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `monto_pago` | FLOAT | NOT NULL | — |
| `metodo_pago` | VARCHAR(50) | — | — |
| `observaciones` | TEXT | — | — |
| `fecha_pago` | DATETIME | default: generado en Python | — |

## permiso

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `nombre` | VARCHAR(50) | NOT NULL, UNIQUE | — |
| `descripcion` | VARCHAR(200) | — | — |
| `modulo` | VARCHAR(50) | NOT NULL | — |
| `accion` | VARCHAR(50) | NOT NULL | — |

## permiso_usuario

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `usuario_id` | INTEGER | NOT NULL | usuario.id |
| `permiso_id` | INTEGER | NOT NULL | permiso.id |
| `puede_crear` | BOOLEAN | — | — |
| `puede_leer` | BOOLEAN | — | — |
| `puede_actualizar` | BOOLEAN | — | — |
| `puede_eliminar` | BOOLEAN | — | — |

## plantilla_documento

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `tipo` | VARCHAR(50) | NOT NULL | — |
| `contenido_html` | TEXT | NOT NULL | — |
| `variables` | TEXT | — | — |
| `activa` | BOOLEAN | — | — |
| `fecha_creacion` | DATETIME | default: generado en Python | — |

## plantilla_prescripcion

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `medicamentos_json` | TEXT | — | — |
| `fecha_creacion` | DATETIME | default: generado en Python | — |

## pre_alta

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `hospitalizacion_id` | INTEGER | NOT NULL | hospitalizacion.id |
| `fecha_probable` | DATE | NOT NULL | — |
| `condiciones_medicas` | TEXT | — | — |
| `indicaciones_alta` | TEXT | — | — |
| `medicamentos_alta` | TEXT | — | — |
| `controles_posteriores` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'pendiente' | — |

## prescripcion

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `fecha` | DATETIME | default: generado en Python | — |
| `diagnostico` | TEXT | — | — |
| `medicamentos_json` | TEXT | — | — |
| `vigencia_dias` | INTEGER | — | — |
| `observaciones` | TEXT | — | — |

## presupuesto

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | — | medico.id |
| `titulo` | VARCHAR(200) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `tipo_financiamiento` | VARCHAR(20) | default: 'particular' | — |
| `seguro_id` | INTEGER | — | seguro.id |
| `empresa_afiliadora_id` | INTEGER | — | empresa_afiliadora.id |
| `estado` | VARCHAR(20) | default: 'borrador' | — |
| `fecha_emision` | DATETIME | default: generado en Python | — |
| `fecha_vencimiento` | DATE | — | — |
| `subtotal` | FLOAT | — | — |
| `descuento` | FLOAT | — | — |
| `impuesto` | FLOAT | — | — |
| `total` | FLOAT | — | — |
| `observaciones` | TEXT | — | — |
| `condiciones` | TEXT | — | — |
| `creado_por_id` | INTEGER | — | usuario.id |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## presupuesto_item

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `presupuesto_id` | INTEGER | NOT NULL | presupuesto.id |
| `tarifa_id` | INTEGER | — | tarifa_servicio.id |
| `descripcion` | VARCHAR(250) | NOT NULL | — |
| `cantidad` | FLOAT | — | — |
| `precio_unitario` | FLOAT | NOT NULL | — |
| `subtotal` | FLOAT | NOT NULL | — |

## proveedor

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `rif` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `razon_social` | VARCHAR(200) | NOT NULL | — |
| `contacto` | VARCHAR(100) | — | — |
| `telefono` | VARCHAR(20) | — | — |
| `email` | VARCHAR(120) | — | — |
| `direccion` | TEXT | — | — |
| `tipo` | VARCHAR(50) | — | — |
| `activo` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## radiologo

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `rif` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `apellido` | VARCHAR(100) | NOT NULL | — |
| `tipo` | VARCHAR(50) | — | — |
| `direccion` | TEXT | — | — |
| `email` | VARCHAR(120) | NOT NULL, UNIQUE | — |
| `telefono` | VARCHAR(20) | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `activo` | BOOLEAN | — | — |
| `cedula` | VARCHAR(20) | — | — |
| `fecha_nacimiento` | DATE | — | — |
| `genero` | VARCHAR(10) | — | — |
| `telefono_secundario` | VARCHAR(20) | — | — |
| `licencia` | VARCHAR(50) | — | — |
| `universidad` | VARCHAR(100) | — | — |
| `anio_graduacion` | INTEGER | — | — |
| `experiencia_anos` | INTEGER | — | — |
| `horario` | VARCHAR(200) | — | — |
| `areas_especializacion` | TEXT | — | — |
| `certificaciones` | TEXT | — | — |
| `fecha_contratacion` | DATE | — | — |
| `tipo_contrato` | VARCHAR(50) | — | — |
| `turno` | VARCHAR(50) | — | — |
| `sueldo` | FLOAT | — | — |
| `observaciones` | TEXT | — | — |

## recepcion_paciente

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `fecha_llegada` | DATETIME | default: generado en Python | — |
| `motivo` | TEXT | NOT NULL | — |
| `prioridad` | VARCHAR(20) | default: 'normal' | — |
| `estado` | VARCHAR(20) | default: 'esperando' | — |
| `medico_asignado_id` | INTEGER | — | medico.id |
| `fecha_atencion` | DATETIME | — | — |
| `observaciones` | TEXT | — | — |

## recordatorio

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `cita_id` | INTEGER | NOT NULL | cita.id |
| `fecha_envio` | DATETIME | NOT NULL | — |
| `tipo` | VARCHAR(20) | default: 'email' | — |
| `enviado` | BOOLEAN | — | — |
| `fecha_envio_real` | DATETIME | — | — |

## registro_compra

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `tipo` | VARCHAR(40) | NOT NULL | — |
| `proveedor_id` | INTEGER | — | proveedor.id |
| `orden_compra_id` | INTEGER | — | orden_compra.id |
| `concepto` | VARCHAR(200) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `monto_subtotal` | FLOAT | — | — |
| `impuesto` | FLOAT | — | — |
| `monto_total` | FLOAT | — | — |
| `metodo_pago` | VARCHAR(30) | default: 'efectivo' | — |
| `referencia_pago` | VARCHAR(100) | — | — |
| `fecha_compra` | DATE | NOT NULL | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `registrado_por_id` | INTEGER | — | usuario.id |
| `almacen_id` | INTEGER | — | almacen.id |
| `estado` | VARCHAR(20) | default: 'pendiente' | — |

## registro_compra_item

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `compra_id` | INTEGER | NOT NULL | registro_compra.id |
| `medicamento_id` | INTEGER | — | medicamento.id |
| `insumo_id` | INTEGER | — | insumo.id |
| `descripcion` | VARCHAR(200) | — | — |
| `cantidad` | FLOAT | NOT NULL | — |
| `precio_unitario` | FLOAT | NOT NULL | — |
| `subtotal` | FLOAT | — | — |

## registro_curacion_enfermeria

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `hospitalizacion_id` | INTEGER | — | hospitalizacion.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `fecha_curacion` | DATETIME | default: generado en Python | — |
| `localizacion_herida` | VARCHAR(200) | — | — |
| `tipo_herida` | VARCHAR(100) | — | — |
| `estado_herida` | VARCHAR(100) | — | — |
| `tamano_herida` | VARCHAR(100) | — | — |
| `tipo_curacion` | VARCHAR(100) | — | — |
| `materiales_usados` | TEXT | — | — |
| `dolor_procedimiento` | INTEGER | — | — |
| `observaciones` | TEXT | — | — |

## registro_signos_vitales_enfermeria

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `hospitalizacion_id` | INTEGER | — | hospitalizacion.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `presion_arterial_sistolica` | FLOAT | — | — |
| `presion_arterial_diastolica` | FLOAT | — | — |
| `frecuencia_cardiaca` | INTEGER | — | — |
| `frecuencia_respiratoria` | INTEGER | — | — |
| `temperatura` | FLOAT | — | — |
| `saturacion_oxigeno` | FLOAT | — | — |
| `peso` | FLOAT | — | — |
| `altura` | FLOAT | — | — |
| `glucosa` | FLOAT | — | — |
| `observaciones` | TEXT | — | — |

## resultado_imagenologia

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `orden_imagenologia_id` | INTEGER | NOT NULL | ordenes_imagenologia.id |
| `informe_radiologico` | TEXT | NOT NULL | — |
| `hallazgos` | TEXT | — | — |
| `conclusion` | TEXT | — | — |
| `tecnica_utilizada` | VARCHAR(100) | — | — |
| `radiologo_id` | INTEGER | — | medico.id |
| `fecha_informe` | DATETIME | default: generado en Python | — |

## resultado_laboratorio

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `orden_laboratorio_id` | INTEGER | NOT NULL | ordenes_laboratorio.id |
| `parametro` | VARCHAR(100) | NOT NULL | — |
| `valor` | VARCHAR(100) | NOT NULL | — |
| `unidad` | VARCHAR(20) | — | — |
| `rango_referencia` | VARCHAR(100) | — | — |
| `valor_normal` | VARCHAR(100) | — | — |
| `observaciones` | TEXT | — | — |
| `anormal` | BOOLEAN | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## ronda_medica

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `hospitalizacion_id` | INTEGER | NOT NULL | hospitalizacion.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `fecha_hora` | DATETIME | default: generado en Python | — |
| `observaciones` | TEXT | — | — |
| `evolucion` | TEXT | — | — |
| `ordenes_medicas` | TEXT | — | — |

## seguro

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `nombre` | VARCHAR(150) | NOT NULL | — |
| `rif` | VARCHAR(20) | UNIQUE | — |
| `telefono` | VARCHAR(20) | — | — |
| `direccion` | TEXT | — | — |
| `contacto` | VARCHAR(100) | — | — |
| `cobertura` | TEXT | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## servicio_clinico

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `codigo` | VARCHAR(50) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `precio` | FLOAT | NOT NULL | — |
| `categoria` | VARCHAR(50) | — | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## signos_vitales

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `hospitalizacion_id` | INTEGER | — | hospitalizacion.id |
| `fecha_hora` | DATETIME | default: generado en Python | — |
| `temperatura` | FLOAT | — | — |
| `presion_arterial` | VARCHAR(20) | — | — |
| `frecuencia_cardiaca` | INTEGER | — | — |
| `frecuencia_respiratoria` | INTEGER | — | — |
| `saturacion_oxigeno` | FLOAT | — | — |
| `peso` | FLOAT | — | — |
| `talla` | FLOAT | — | — |
| `observaciones` | TEXT | — | — |
| `registrado_por` | VARCHAR(100) | — | — |

## solicitud_interna

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `tipo` | VARCHAR(30) | NOT NULL | — |
| `solicitante_id` | INTEGER | NOT NULL | usuario.id |
| `departamento` | VARCHAR(100) | — | — |
| `almacen_id` | INTEGER | — | almacen.id |
| `estado` | VARCHAR(20) | default: 'borrador' | — |
| `fecha_solicitud` | DATETIME | default: generado en Python | — |
| `fecha_requerida` | DATE | — | — |
| `observaciones` | TEXT | — | — |
| `aprobado_por_id` | INTEGER | — | usuario.id |

## solicitud_interna_item

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `solicitud_id` | INTEGER | NOT NULL | solicitud_interna.id |
| `medicamento_id` | INTEGER | — | medicamento.id |
| `insumo_id` | INTEGER | — | insumo.id |
| `descripcion` | VARCHAR(200) | — | — |
| `cantidad_solicitada` | FLOAT | NOT NULL | — |
| `cantidad_aprobada` | FLOAT | — | — |
| `cantidad_despachada` | FLOAT | — | — |
| `observaciones` | VARCHAR(200) | — | — |

## tarifa_servicio

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `categoria` | VARCHAR(50) | NOT NULL | — |
| `nombre` | VARCHAR(150) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `precio_base` | FLOAT | NOT NULL | — |
| `precio_seguro` | FLOAT | — | — |
| `precio_empresa` | FLOAT | — | — |
| `unidad` | VARCHAR(30) | default: 'procedimiento' | — |
| `activo` | BOOLEAN | — | — |
| `fecha_vigencia` | DATE | — | — |
| `creado_por_id` | INTEGER | — | usuario.id |
| `fecha_registro` | DATETIME | default: generado en Python | — |

## tipo_examen

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `codigo` | VARCHAR(50) | NOT NULL, UNIQUE | — |
| `nombre` | VARCHAR(100) | NOT NULL | — |
| `descripcion` | TEXT | — | — |
| `categoria` | VARCHAR(100) | — | — |
| `servicio` | VARCHAR(20) | default: 'laboratorio' | — |
| `precio` | FLOAT | — | — |
| `tiempo_estimado` | VARCHAR(50) | — | — |
| `preparacion_requerida` | TEXT | — | — |
| `rangos_referencia` | TEXT | — | — |
| `parametros` | TEXT | — | — |
| `activo` | BOOLEAN | — | — |

## transacciones_bancarias

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `tipo` | VARCHAR(10) | NOT NULL | — |
| `origen` | VARCHAR(20) | NOT NULL, default: 'Transferencia' | — |
| `referencia` | VARCHAR(100) | — | — |
| `concepto` | VARCHAR(200) | — | — |
| `monto` | FLOAT | NOT NULL | — |
| `cuenta_bancaria_id` | INTEGER | NOT NULL | cuentas_bancarias.id |
| `factura_id` | INTEGER | — | factura.id |
| `compra_id` | INTEGER | — | registro_compra.id |
| `fecha` | DATETIME | NOT NULL, default: generado en Python | — |
| `registrado_por_id` | INTEGER | — | usuario.id |

## traslado_almacen

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `numero` | VARCHAR(20) | NOT NULL, UNIQUE | — |
| `almacen_origen_id` | INTEGER | NOT NULL | almacen.id |
| `almacen_destino_id` | INTEGER | NOT NULL | almacen.id |
| `estado` | VARCHAR(20) | default: 'pendiente' | — |
| `fecha_traslado` | DATETIME | default: generado en Python | — |
| `fecha_recepcion` | DATETIME | — | — |
| `solicitado_por_id` | INTEGER | — | usuario.id |
| `recibido_por_id` | INTEGER | — | usuario.id |
| `observaciones` | TEXT | — | — |

## traslado_almacen_item

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `traslado_id` | INTEGER | NOT NULL | traslado_almacen.id |
| `medicamento_id` | INTEGER | — | medicamento.id |
| `insumo_id` | INTEGER | — | insumo.id |
| `descripcion` | VARCHAR(200) | — | — |
| `cantidad` | FLOAT | NOT NULL | — |
| `cantidad_recibida` | FLOAT | — | — |

## tratamiento

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `paciente_id` | INTEGER | NOT NULL | paciente.id |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `enfermera_id` | INTEGER | NOT NULL | enfermera.id |
| `emergencia_id` | INTEGER | — | emergencia.id |
| `fecha_inicio` | DATETIME | default: generado en Python | — |
| `fecha_fin` | DATETIME | — | — |
| `medicamentos_suministrados` | TEXT | — | — |
| `instrumentos_utilizados` | TEXT | — | — |
| `estado` | VARCHAR(20) | default: 'activo' | — |
| `observaciones` | TEXT | — | — |

## triaje

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `admision_id` | INTEGER | NOT NULL | admisiones.id |
| `enfermero_id` | INTEGER | — | enfermera.id |
| `presion_arterial` | VARCHAR(20) | — | — |
| `frecuencia_cardiaca` | INTEGER | — | — |
| `temperatura` | FLOAT | — | — |
| `saturacion_oxigeno` | FLOAT | — | — |
| `glucemia` | FLOAT | — | — |
| `escala_dolor` | INTEGER | — | — |
| `puntaje` | INTEGER | NOT NULL | — |
| `nivel_urgencia` | VARCHAR(8) | NOT NULL, default: 'Verde' | — |
| `observaciones` | TEXT | — | — |
| `fecha_registro` | DATETIME | NOT NULL, default: generado en Python | — |

## turno_medico

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `medico_id` | INTEGER | NOT NULL | medico.id |
| `dia_semana` | INTEGER | NOT NULL | — |
| `hora_inicio` | TIME | NOT NULL | — |
| `hora_fin` | TIME | NOT NULL | — |
| `activo` | BOOLEAN | — | — |

## usuario

| Campo | Tipo | Clave / Restricciones | FK hacia |
|-------|------|----------------------|----------|
| `id` | INTEGER | PK (autoincremental) | — |
| `username` | VARCHAR(80) | NOT NULL, UNIQUE | — |
| `email` | VARCHAR(120) | NOT NULL, UNIQUE | — |
| `password_hash` | VARCHAR(120) | NOT NULL | — |
| `rol` | VARCHAR(20) | default: 'usuario' | — |
| `fecha_registro` | DATETIME | default: generado en Python | — |
| `nombre_completo` | VARCHAR(200) | — | — |
| `activo` | BOOLEAN | — | — |
| `ultimo_acceso` | DATETIME | — | — |
