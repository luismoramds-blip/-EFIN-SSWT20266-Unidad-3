# Ficha de entrega

## Datos del grupo

- **Modalidad:** trabajo individual.
- **Grupo:** completar con el número asignado, si aplica.
- **Integrante:** Luis Mora.
- **Caso:** HealthSync.
- **Versión entregada:** código local preparado el 2026-12-01; asignar etiqueta o commit al publicar el repositorio.
- **Fecha:** 2026-12-01.

## Cómo levantar la aplicación

Siga [`GUIA_AUDITOR.md`](GUIA_AUDITOR.md) y el recorrido específico en [`casos/healthsync/README.md`](casos/healthsync/README.md). No hay pasos adicionales. La primera ejecución requiere Docker Engine/Compose v2 e internet para descargar las imágenes.

## Cuentas de prueba

Use `SEED_PASSWORD` para las cuentas listadas y `ADMIN_PASSWORD` para el administrador. Los valores iniciales de ambas variables están en `.env.example`; cambie secretos y contraseñas para su entorno.

| Rol | Correo | Datos semilla asociados |
|---|---|---|
| admin | `admin@plantilla.test` (o `ADMIN_EMAIL`) | Panel de aprobación |
| paciente | `paciente1@healthsync.test` | 100 créditos iniciales |
| paciente | `paciente2@healthsync.test` | 100 créditos iniciales |
| profesional | `profesional1@healthsync.test` | Profesional activo de prueba |
| profesional | `profesional2@healthsync.test` | Profesional activo de prueba |

## Estado de los módulos

| Módulo | Estado | Observaciones |
|---|---|---|
| Registro, inicio de sesión y perfil | Completo | Roles paciente/profesional; fecha de nacimiento y tarjeta para profesionales |
| Aprobación de profesionales | Completo | Panel administrativo y robot periódico con correo simulado |
| Referidos | Completo | Código `R<ID>`, 10 puntos por referido válido y canje de 100 puntos por mes premium |
| Wearables | Completo | Importación desde el simulador Open mHealth incluido |
| Consultas | Completo | Cobro de 10 créditos, consentimiento, notas y registro histórico |
| Alertas programadas | Completo | Umbrales y robot de evaluación cada segundo |
| Transferencias | Completo | Saldo actualizado en transacción con bloqueo de filas |

## Limitaciones conocidas

- Los datos del wearable y el correo son simulados para el curso. Las alertas se prueban con lecturas deterministas del simulador.
- Esta copia aún requiere ejecutar el stack con Docker para confirmar la integración en la máquina de entrega. El entorno de desarrollo usado para preparar esta ficha no tiene Docker ni las cabeceras locales de libcurl.
- Antes de entregar, el equipo debe completar grupo e integrantes, correr el recorrido con Docker, publicar el código en su repositorio y otorgar acceso al docente. No hay URL del repositorio ni identidad del docente indicada en esta copia.
