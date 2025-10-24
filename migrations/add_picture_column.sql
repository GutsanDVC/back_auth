-- Migración: Agregar columna picture a la tabla users
-- Fecha: 2025-10-20
-- Descripción: Agrega la columna picture para almacenar la URL de la imagen de perfil de Google

-- IMPORTANTE: Reemplaza 'tu_esquema' con el valor de DB_ESQUEMA de tu .env
-- Por ejemplo: 'public', 'auth', 'sistema_autenticacion', etc.

-- Configurar el esquema (editar según tu configuración)
DO $$ 
DECLARE
    v_schema VARCHAR := 'auth'; -- CAMBIAR ESTO según tu DB_ESQUEMA
BEGIN
    -- Verificar si la columna ya existe
    IF NOT EXISTS (
        SELECT 1 
        FROM information_schema.columns 
        WHERE table_schema = v_schema
        AND table_name = 'users' 
        AND column_name = 'picture'
    ) THEN
        -- Agregar la columna picture
        EXECUTE format('ALTER TABLE %I.users ADD COLUMN picture VARCHAR(500)', v_schema);
        
        -- Agregar comentario
        EXECUTE format('COMMENT ON COLUMN %I.users.picture IS %L', 
            v_schema, 
            'URL de imagen de perfil de Google'
        );
        
        RAISE NOTICE 'Columna picture agregada exitosamente en %.users', v_schema;
    ELSE
        RAISE NOTICE 'La columna picture ya existe en %.users', v_schema;
    END IF;
    
    -- Verificar la estructura de la tabla
    RAISE NOTICE 'Estructura de la tabla %.users:', v_schema;
END $$;

-- Verificar la estructura de la tabla
-- (Reemplaza 'public' con tu esquema)
SELECT 
    column_name, 
    data_type, 
    character_maximum_length, 
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'public' -- CAMBIAR ESTO según tu DB_ESQUEMA
AND table_name = 'users'
ORDER BY ordinal_position;
