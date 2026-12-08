-- Corre una sola vez, la primera vez que el contenedor de PostgreSQL arranca
-- con un volumen vacío. Para recrearla: docker compose down -v

-- ---------------------------------------------------------------------------
-- Conocimiento del negocio (lo que el agente consulta para responder)
-- ---------------------------------------------------------------------------

-- Catálogo del live. `numero` es el que el vendedor muestra en cámara
-- ("yo el 3", "cuánto el 5?").
CREATE TABLE IF NOT EXISTS productos (
    id        SERIAL PRIMARY KEY,
    numero    INTEGER NOT NULL UNIQUE CHECK (numero > 0),
    nombre    TEXT NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN
              ('ropa', 'calzado', 'maquillaje', 'accesorios', 'tecnologia')),
    precio_bs NUMERIC(10, 2) NOT NULL CHECK (precio_bs > 0),
    tallas    TEXT[] NOT NULL DEFAULT '{}',   -- vacío = talla única / no aplica
    colores   TEXT[] NOT NULL DEFAULT '{}',
    material  TEXT,
    stock     INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    activo    BOOLEAN NOT NULL DEFAULT TRUE
);

-- Políticas de la tienda. El agente cita `seccion` en sus respuestas a
-- comentarios de PagoEnvio y Objecion.
CREATE TABLE IF NOT EXISTS politicas (
    id        SERIAL PRIMARY KEY,
    tema      TEXT NOT NULL CHECK (tema IN
              ('pago', 'envio', 'garantia', 'originalidad', 'devolucion', 'confianza', 'precio')),
    seccion   TEXT NOT NULL UNIQUE,
    contenido TEXT NOT NULL
);

-- ---------------------------------------------------------------------------
-- Registro del agente (para reproducir la demostración)
-- ---------------------------------------------------------------------------

-- Una fila por cada comentario que procesa el agente.
CREATE TABLE IF NOT EXISTS ejecuciones (
    id                  SERIAL PRIMARY KEY,
    fecha               TIMESTAMPTZ NOT NULL DEFAULT now(),
    origen              TEXT NOT NULL CHECK (origen IN ('manual', 'live', 'prueba')),
    comentario          TEXT NOT NULL,
    usuario             TEXT,                -- autor del comentario en el live, si se conoce
    clase_modelo        TEXT,                -- clase devuelta por el clasificador
    probabilidad_modelo DOUBLE PRECISION,
    -- Ruta elegida por el router (LLM) y su justificación.
    ruta                TEXT CHECK (ruta IN
                        ('pedido', 'pregunta', 'pago_envio', 'objecion',
                         'pedir_info', 'fuera_alcance', 'ignorar')),
    motivo_ruta         TEXT,
    parametros          JSONB,               -- datos extraídos: producto, talla, color, tema...
    hechos              JSONB,               -- resultado de las herramientas del especialista
    -- Acción que propone el agente; 'separar' solo se ejecuta si el vendedor aprueba.
    accion              TEXT CHECK (accion IN ('responder', 'pedir_info', 'separar')),
    estado              TEXT NOT NULL DEFAULT 'en_curso' CHECK (estado IN
                        ('en_curso', 'pendiente_aprobacion', 'aprobada', 'corregida',
                         'rechazada', 'fuera_alcance', 'ignorada', 'error')),
    respuesta_propuesta TEXT,                -- borrador generado por el agente
    fuente              TEXT,                -- sección de política o producto citado
    respuesta_final     TEXT,                -- lo que el vendedor aprobó o corrigió
    llamadas_llm        INTEGER NOT NULL DEFAULT 0,
    llamadas_herramienta INTEGER NOT NULL DEFAULT 0,
    error               TEXT,
    finalizada          TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ejecuciones_fecha_idx ON ejecuciones (fecha DESC);
CREATE INDEX IF NOT EXISTS ejecuciones_estado_idx ON ejecuciones (estado);

-- Traza paso a paso de cada ejecución: decisiones, llamadas al modelo de
-- lenguaje, herramientas, errores y la intervención humana.
CREATE TABLE IF NOT EXISTS pasos (
    id           SERIAL PRIMARY KEY,
    ejecucion_id INTEGER NOT NULL REFERENCES ejecuciones(id) ON DELETE CASCADE,
    orden        INTEGER NOT NULL,
    fecha        TIMESTAMPTZ NOT NULL DEFAULT now(),
    tipo         TEXT NOT NULL CHECK (tipo IN
                 ('validacion', 'router', 'llm', 'herramienta', 'humano', 'error')),
    nombre       TEXT NOT NULL,              -- p. ej. 'clasificar_comentario', 'redactar_respuesta'
    entrada      JSONB,
    salida       JSONB,
    error        TEXT,
    duracion_ms  INTEGER,
    UNIQUE (ejecucion_id, orden)
);

-- Pedidos separados. Solo se crean cuando el vendedor aprueba la acción
-- 'separar' propuesta por el agente (human in the loop).
CREATE TABLE IF NOT EXISTS pedidos (
    id              SERIAL PRIMARY KEY,
    ejecucion_id    INTEGER NOT NULL UNIQUE REFERENCES ejecuciones(id),
    fecha           TIMESTAMPTZ NOT NULL DEFAULT now(),
    producto_id     INTEGER NOT NULL REFERENCES productos(id),
    usuario         TEXT,
    talla           TEXT,
    color           TEXT,
    cantidad        INTEGER NOT NULL CHECK (cantidad BETWEEN 1 AND 5),
    precio_unitario NUMERIC(10, 2) NOT NULL,
    estado          TEXT NOT NULL DEFAULT 'separado' CHECK (estado IN
                    ('separado', 'pagado', 'cancelado'))
);

-- ---------------------------------------------------------------------------
-- Datos de demostración
-- ---------------------------------------------------------------------------

INSERT INTO productos (numero, nombre, categoria, precio_bs, tallas, colores, material, stock) VALUES
    (1, 'Polera oversize básica',      'ropa',       65.00,  '{S,M,L,XL}',      '{negro,blanco,beige}', 'algodón',          24),
    (2, 'Jean mom fit',                'ropa',       140.00, '{26,28,30,32}',   '{celeste,azul}',       'denim',            10),
    (3, 'Chamarra de cuero sintético', 'ropa',       280.00, '{S,M,L}',         '{negro,café}',         'cuero sintético',  5),
    (4, 'Zapatillas urbanas',          'calzado',    220.00, '{36,37,38,39,40}', '{blanco,negro}',      'lona y goma',      8),
    (5, 'Botines con plataforma',      'calzado',    310.00, '{35,36,37,38}',   '{negro}',              'cuero sintético',  0),
    (6, 'Kit de labiales matte x3',    'maquillaje', 85.00,  '{}',              '{nude,rojo,rosa}',     NULL,               30),
    (7, 'Paleta de sombras 18 tonos',  'maquillaje', 120.00, '{}',              '{}',                   NULL,               12),
    (8, 'Cartera bandolera',           'accesorios', 175.00, '{}',              '{negro,caramelo}',     'cuero sintético',  6),
    (9, 'Audífonos inalámbricos',      'tecnologia', 199.00, '{}',              '{blanco,negro}',       NULL,               15),
    (10,'Reloj inteligente',           'tecnologia', 350.00, '{}',              '{negro,rosado}',       NULL,               3);

INSERT INTO politicas (tema, seccion, contenido) VALUES
    ('pago', 'Métodos de pago',
     'Aceptamos QR (todos los bancos), transferencia y efectivo contra entrega solo en La Paz y El Alto. El pedido se separa por 24 horas; si no se paga en ese plazo se libera.'),
    ('envio', 'Envíos nacionales',
     'Enviamos a todo el país por flota o encomienda. El envío al interior cuesta 20 Bs y llega en 2 a 4 días hábiles. En La Paz y El Alto hay delivery por 10 Bs o recojo gratis en tienda.'),
    ('garantia', 'Garantía',
     'Tecnología tiene 3 meses de garantía por fallas de fábrica. Ropa y calzado se revisan contigo en video antes del envío.'),
    ('devolucion', 'Cambios y devoluciones',
     'Puedes cambiar talla o color dentro de los 7 días de recibido, con etiqueta y sin uso. No hay devolución de dinero en maquillaje por higiene.'),
    ('originalidad', 'Originalidad de productos',
     'Los productos de tecnología son originales con caja sellada. La ropa y el calzado son de marca propia, no réplicas de marcas conocidas.'),
    ('confianza', 'Seguimiento del pedido',
     'Cada envío tiene número de guía que mandamos por WhatsApp el mismo día. Tenemos tienda física en la zona Miraflores, La Paz, donde puedes verificar los productos.'),
    ('precio', 'Precios y calidad',
     'Nuestros precios incluyen revisión del producto en video antes del envío y cambio de talla o color en 7 días. En tecnología hay 3 meses de garantía, que no tienen los productos de mercado. Comprando 2 o más productos en el mismo live el envío es gratis.');
