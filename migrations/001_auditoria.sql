CREATE TABLE IF NOT EXISTS auditoria (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario_id integer,
    accion text NOT NULL,
    tabla text NOT NULL,
    registro_id integer,
    detalles jsonb NOT NULL DEFAULT '{}'::jsonb,
    creado_en timestamp with time zone NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_auditoria_creado ON auditoria (creado_en DESC);
CREATE INDEX IF NOT EXISTS ix_auditoria_usuario ON auditoria (usuario_id);
