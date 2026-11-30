-- ============================================================
-- EC4 - Módulo Inteligente de Recordatorios de Pago
-- Datos semilla (seed) para PostgreSQL 15
-- Se ejecuta automáticamente al iniciar el contenedor de
-- postgres mediante /docker-entrypoint-initdb.d/
-- ============================================================

-- Tabla: clientes
CREATE TABLE IF NOT EXISTS clientes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    apellido VARCHAR(100) NOT NULL,
    dni VARCHAR(20) UNIQUE NOT NULL,
    email VARCHAR(100),
    telefono VARCHAR(20),
    telegram_chat_id BIGINT,
    estado VARCHAR(20) DEFAULT 'activo',
    creado_en TIMESTAMP DEFAULT NOW()
);

-- Tabla: deudas
CREATE TABLE IF NOT EXISTS deudas (
    id SERIAL PRIMARY KEY,
    cliente_id INT REFERENCES clientes(id) ON DELETE CASCADE,
    monto DECIMAL(10,2) NOT NULL,
    descripcion VARCHAR(200),
    fecha_vencimiento DATE NOT NULL,
    estado VARCHAR(20) DEFAULT 'pendiente',
    dias_atraso INT DEFAULT 0,
    notificada_ultima_fecha DATE,
    creado_en TIMESTAMP DEFAULT NOW()
);

-- Tabla: pagos
CREATE TABLE IF NOT EXISTS pagos (
    id SERIAL PRIMARY KEY,
    deuda_id INT REFERENCES deudas(id) ON DELETE CASCADE,
    monto_pagado DECIMAL(10,2),
    fecha_pago TIMESTAMP DEFAULT NOW()
);

-- Tabla: notificaciones_log
CREATE TABLE IF NOT EXISTS notificaciones_log (
    id SERIAL PRIMARY KEY,
    cliente_id INT REFERENCES clientes(id) ON DELETE SET NULL,
    deuda_id INT REFERENCES deudas(id) ON DELETE SET NULL,
    tipo VARCHAR(30),
    mensaje TEXT,
    canal VARCHAR(20) DEFAULT 'telegram',
    estado VARCHAR(20),
    fecha TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- Clientes ficticios peruanos
-- ============================================================
INSERT INTO clientes (nombre, apellido, dni, email, telefono, estado) VALUES
('Juan',   'Pérez',     '70012345', 'juan.perez@example.com',   '987654321', 'activo'),
('María',  'López',     '70012346', 'maria.lopez@example.com',  '912345678', 'activo'),
('Carlos', 'Rodríguez', '70012347', 'carlos.rodriguez@example.com', '955544433', 'activo'),
('Ana',    'García',    '70012348', 'ana.garcia@example.com',   '966677788', 'activo'),
('Luis',   'Torres',    '70012349', 'luis.torres@example.com',  '933322211', 'activo');

-- ============================================================
-- Deudas variadas (fechas relativas a CURRENT_DATE)
-- ============================================================
-- Juan Pérez: deuda vencida hace 2 días (S/. 500)
INSERT INTO deudas (cliente_id, monto, descripcion, fecha_vencimiento, estado, dias_atraso) VALUES
(1, 500.00, 'Cuota 3 crédito vehicular', CURRENT_DATE - INTERVAL '2 days', 'vencida', 2);

-- María López: deuda por vencer en 1 día (S/. 800)
INSERT INTO deudas (cliente_id, monto, descripcion, fecha_vencimiento, estado, dias_atraso) VALUES
(2, 800.00, 'Cuota 7 préstamo personal', CURRENT_DATE + INTERVAL '1 day', 'pendiente', 0);

-- Carlos Rodríguez: deuda pagada (S/. 1200)
INSERT INTO deudas (cliente_id, monto, descripcion, fecha_vencimiento, estado, dias_atraso) VALUES
(3, 1200.00, 'Cuota 12 venta a plazo', CURRENT_DATE - INTERVAL '10 days', 'pagada', 0);

-- Ana García: deuda vencida hace 5 días (S/. 350)
INSERT INTO deudas (cliente_id, monto, descripcion, fecha_vencimiento, estado, dias_atraso) VALUES
(4, 350.00, 'Cuota 2 crédito vehicular', CURRENT_DATE - INTERVAL '5 days', 'en_mora', 5);

-- Luis Torres: deuda pendiente (S/. 1500), vence en 15 días
INSERT INTO deudas (cliente_id, monto, descripcion, fecha_vencimiento, estado, dias_atraso) VALUES
(5, 1500.00, 'Cuota 5 préstamo vehicular', CURRENT_DATE + INTERVAL '15 days', 'pendiente', 0);

-- ============================================================
-- Pago registrado para la deuda pagada de Carlos Rodríguez
-- ============================================================
INSERT INTO pagos (deuda_id, monto_pagado, fecha_pago) VALUES
(3, 1200.00, NOW() - INTERVAL '9 days');

-- ============================================================
-- Notificación de ejemplo en el historial
-- ============================================================
INSERT INTO notificaciones_log (cliente_id, deuda_id, tipo, mensaje, canal, estado) VALUES
(3, 3, 'recordatorio', 'Estimado Carlos, su cuota 12 fue registrada como pagada. ¡Gracias por su puntualidad!', 'telegram', 'enviado');
