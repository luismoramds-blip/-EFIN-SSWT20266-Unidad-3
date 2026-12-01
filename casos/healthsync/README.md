# HealthSync: instalación y recorrido de prueba

## Inicio desde cero

Desde la carpeta `plantilla-seguridad-software`:

```bash
cp .env.example .env
docker compose down -v
docker compose up --build
```

Abra `http://localhost:8080`. La bandeja de correo de pruebas está en `http://localhost:8025`. El primer arranque puede tardar unos minutos. Las contraseñas de demostración están en `SEED_PASSWORD` y `ADMIN_PASSWORD` del archivo `.env`. `SECRET_KEY` y `WORKER_TOKEN` deben tener al menos 32 caracteres. Reemplace los valores de muestra y las contraseñas antes de una exposición fuera del equipo local. Para una instalación HTTPS configure `COOKIE_SECURE=true`.

## Cuentas y recorrido sugerido

| Rol | Usuario | Acceso inicial |
|---|---|---|
| Administrador | `ADMIN_EMAIL` | Revisar solicitudes de profesionales |
| Paciente | `paciente1@healthsync.test` | Sincronizar wearable, crear alertas, agendar y transferir créditos |
| Paciente | `paciente2@healthsync.test` | Recibir transferencias y consultar su historial |
| Profesional | `profesional1@healthsync.test` | Profesional semilla activo; usar su ID para agendar |
| Profesional | `profesional2@healthsync.test` | Profesional semilla activo |

Todas las cuentas de prueba usan `SEED_PASSWORD`; administrador usa `ADMIN_PASSWORD`. El directorio público muestra los profesionales activos con su ID. Para recorrer aprobación, registrar un nuevo profesional con fecha de nacimiento e imagen de tarjeta, entrar con el administrador y aprobarlo; el correo simulado llega a Mailpit. El registro acepta referidos como `R<ID>`; el panel muestra el código de cada usuario.

## Flujos

1. Como paciente, sincronice el wearable. El simulador importa frecuencia cardiaca, pasos, oxígeno y duración del sueño al historial.
2. Configure una alerta (ej. frecuencia cardiaca mayor que 120). El robot consulta las alertas vencidas y envía correo al paciente y al profesional seleccionado. Mailpit permite inspeccionar esos correos.
3. Agende una cita a futuro usando el ID del directorio. Cuesta 10 créditos y permite dar consentimiento para compartir métricas con ese profesional.
4. Como profesional, consulte el historial de citas y registre diagnóstico y notas. Con consentimiento, puede consultar métricas del paciente desde `/api/healthsync/metricas?paciente=<ID>`.
5. Transfiera créditos a otro usuario con su ID. El saldo se actualiza dentro de una transacción con bloqueo de filas.

## API principal

Todas las rutas autenticadas usan sesión de servidor en cookie `HttpOnly`.

| Método | Ruta | Uso |
|---|---|---|
| POST | `/api/healthsync/wearables/sincronizar` | Importar datos simulados |
| GET | `/api/healthsync/metricas` | Consultar métricas propias |
| POST | `/api/healthsync/citas` | Confirmar una consulta y cobrar 10 créditos |
| GET | `/api/healthsync/citas` | Historial del paciente/profesional |
| PUT | `/api/healthsync/citas/<id>/notas` | Guardar notas como profesional asignado |
| GET/POST | `/api/healthsync/alertas` | Listar o crear umbrales |
| POST | `/api/healthsync/transferencias` | Transferir créditos |
| GET | `/api/healthsync/admin/profesionales` | Listar solicitudes con su tarjeta |
| POST | `/api/healthsync/admin/profesionales/<id>/aprobar` o `/rechazar` | Validación manual |
| POST | `/api/healthsync/referidos/canjear` | Canjear 100 puntos por un mes premium |

La base inicial se crea con `database/init/*.sql`. Al cambiar el esquema, borre el volumen local con `docker compose down -v` y vuelva a construir. Las contraseñas se guardan con scrypt; no reutilice el volumen de una versión anterior que guardaba hashes MD5.

## Verificación y diagnóstico

```bash
docker compose ps
docker compose logs -f backend worker
```

`GET http://localhost:8080/api/salud` debe responder `{"estado":"ok"}`. `docker compose down -v` borra todos los datos locales de prueba.
