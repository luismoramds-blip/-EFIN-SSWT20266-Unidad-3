CREATE TABLE IF NOT EXISTS perfiles_salud (
  cuenta_id BIGINT UNSIGNED PRIMARY KEY,
  fecha_nacimiento DATE NOT NULL,
  foto_tarjeta TEXT NULL,
  referido_por BIGINT UNSIGNED NULL,
  puntos INT NOT NULL DEFAULT 0,
  creditos INT NOT NULL DEFAULT 100,
  premium_hasta DATE NULL,
  FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
  FOREIGN KEY (referido_por) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS dispositivos (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  paciente_id BIGINT UNSIGNED NOT NULL,
  proveedor VARCHAR(80) NOT NULL,
  vinculado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_dispositivo_paciente (paciente_id, proveedor),
  FOREIGN KEY (paciente_id) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS metricas (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  paciente_id BIGINT UNSIGNED NOT NULL,
  metrica VARCHAR(40) NOT NULL,
  valor DECIMAL(12,3) NOT NULL,
  unidad VARCHAR(20) NOT NULL,
  tomada_en DATETIME NOT NULL,
  importada_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_metricas_paciente_fecha (paciente_id, tomada_en),
  UNIQUE KEY uq_metrica_muestra (paciente_id, metrica, tomada_en),
  FOREIGN KEY (paciente_id) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS citas (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  paciente_id BIGINT UNSIGNED NOT NULL,
  profesional_id BIGINT UNSIGNED NOT NULL,
  fecha DATETIME NOT NULL,
  costo INT NOT NULL,
  estado ENUM('confirmada','realizada','cancelada') NOT NULL DEFAULT 'confirmada',
  consentimiento BOOLEAN NOT NULL DEFAULT FALSE,
  diagnostico VARCHAR(500) NULL,
  notas TEXT NULL,
  creada_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_citas_profesional_fecha (profesional_id, fecha),
  FOREIGN KEY (paciente_id) REFERENCES cuentas(id),
  FOREIGN KEY (profesional_id) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS alertas (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  paciente_id BIGINT UNSIGNED NOT NULL,
  metrica VARCHAR(40) NOT NULL,
  operador ENUM('gt','lt') NOT NULL,
  umbral DECIMAL(12,3) NOT NULL,
  profesional_id BIGINT UNSIGNED NULL,
  activa BOOLEAN NOT NULL DEFAULT TRUE,
  ultimo_disparo DATETIME NULL,
  FOREIGN KEY (paciente_id) REFERENCES cuentas(id),
  FOREIGN KEY (profesional_id) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS transferencias (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  origen_id BIGINT UNSIGNED NOT NULL,
  destino_id BIGINT UNSIGNED NOT NULL,
  creditos INT NOT NULL,
  creada_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (origen_id) REFERENCES cuentas(id),
  FOREIGN KEY (destino_id) REFERENCES cuentas(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
