# 🗄️ Configuración de Esquema de Base de Datos

## 📋 Resumen de Cambios

Se ha actualizado toda la aplicación para utilizar **esquemas de base de datos configurables** mediante la variable de entorno `DB_ESQUEMA`.

## ⚙️ Configuración

### Variable de Entorno

Agrega la siguiente variable a tu archivo `.env`:

```env
# Esquema de la base de datos PostgreSQL
DB_ESQUEMA=public
```

**Valores comunes:**
- `public` - Esquema por defecto de PostgreSQL
- `auth` - Esquema dedicado para autenticación
- `sistema_autenticacion` - Esquema personalizado
- Cualquier nombre válido de esquema PostgreSQL

### Ejemplo de Configuración Completa

```env
# Base de datos
DB_HOST=localhost
DB_PORT=5432
DB_NAME=auth_db
DB_USER=postgres
DB_PASSWORD=tu_password
DB_DRIVER=asyncpg
DB_ESQUEMA=auth  # 👈 Configuración de esquema
```

## 🏗️ Arquitectura

### Modelos Actualizados

Todos los modelos SQLAlchemy ahora incluyen la configuración de esquema:

```python
from app.core.config import settings

class UserModel(Base):
    __tablename__ = "users"
    __table_args__ = {'schema': settings.DB_ESQUEMA}  # 👈 Usa el esquema configurado
```

**Modelos actualizados:**
- ✅ `UserModel` → `{schema}.users`
- ✅ `RefreshTokenModel` → `{schema}.refresh_tokens`
- ✅ `JWKSKeyModel` → `{schema}.jwks_keys`
- ✅ `AuditLogModel` → `{schema}.audit_logs`

### Foreign Keys

Las claves foráneas también usan el esquema configurado:

```python
user_id: Mapped[UUID] = mapped_column(
    PGUUID(as_uuid=True),
    ForeignKey(f"{settings.DB_ESQUEMA}.users.id", ondelete="CASCADE"),
    nullable=False
)
```

## 🔧 Migraciones

### Opción 1: Script Python (Recomendado)

El script de migración usa automáticamente el esquema configurado:

```bash
python scripts/add_picture_column.py
```

**Salida esperada:**
```
🔍 Esquema de base de datos: auth
✅ La columna 'picture' ya existe en la tabla 'auth.users'
🎉 Migración completada exitosamente
```

### Opción 2: SQL Manual

Si usas el script SQL, debes editar la variable `v_schema`:

```sql
-- En migrations/add_picture_column.sql
DECLARE
    v_schema VARCHAR := 'auth'; -- 👈 Cambiar según tu configuración
```

## 📝 Crear Nuevo Esquema en PostgreSQL

Si necesitas crear un nuevo esquema:

```sql
-- Conectarse a PostgreSQL
psql -U postgres -d auth_db

-- Crear el esquema
CREATE SCHEMA IF NOT EXISTS auth;

-- Dar permisos al usuario
GRANT ALL PRIVILEGES ON SCHEMA auth TO tu_usuario;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA auth TO tu_usuario;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA auth TO tu_usuario;

-- Configurar search_path (opcional)
ALTER DATABASE auth_db SET search_path TO auth, public;
```

## 🚀 Crear Tablas en el Esquema

### Opción 1: Desde la Aplicación

```python
# En un script o al iniciar la aplicación
from app.infrastructure.db.session import create_tables

async def init_db():
    await create_tables()
```

### Opción 2: SQL Manual

```sql
-- Las tablas se crearán en el esquema configurado
-- Ejemplo para auth schema:

CREATE TABLE auth.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    picture VARCHAR(500),
    domain VARCHAR(100) NOT NULL,
    roles TEXT NOT NULL DEFAULT 'user',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    last_login TIMESTAMP
);

CREATE INDEX idx_users_email ON auth.users(email);
CREATE INDEX idx_users_domain ON auth.users(domain);
```

## 🔍 Verificar Esquema Actual

### Desde PostgreSQL

```sql
-- Ver esquemas disponibles
SELECT schema_name 
FROM information_schema.schemata 
WHERE schema_name NOT IN ('pg_catalog', 'information_schema');

-- Ver tablas en un esquema específico
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'auth';

-- Ver columnas de una tabla
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'auth' 
AND table_name = 'users';
```

### Desde Python

```python
import asyncio
from sqlalchemy import text
from app.core.config import settings
from app.infrastructure.db.session import engine

async def check_schema():
    schema = settings.DB_ESQUEMA
    print(f"Esquema configurado: {schema}")
    
    async with engine.begin() as conn:
        # Ver tablas en el esquema
        result = await conn.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = :schema
        """), {"schema": schema})
        
        print("\nTablas en el esquema:")
        for row in result:
            print(f"  - {row.table_name}")

asyncio.run(check_schema())
```

## ⚠️ Consideraciones Importantes

### 1. Migración de Datos Existentes

Si ya tienes datos en el esquema `public` y quieres moverlos:

```sql
-- Opción 1: Mover tablas al nuevo esquema
ALTER TABLE public.users SET SCHEMA auth;
ALTER TABLE public.refresh_tokens SET SCHEMA auth;
ALTER TABLE public.jwks_keys SET SCHEMA auth;
ALTER TABLE public.audit_logs SET SCHEMA auth;

-- Opción 2: Copiar datos
INSERT INTO auth.users SELECT * FROM public.users;
```

### 2. Permisos

Asegúrate de que el usuario de la base de datos tenga permisos en el esquema:

```sql
GRANT USAGE ON SCHEMA auth TO tu_usuario;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA auth TO tu_usuario;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA auth TO tu_usuario;
```

### 3. Búsqueda de Esquemas (search_path)

PostgreSQL busca tablas en orden según `search_path`. Si no especificas esquema:

```sql
-- Ver search_path actual
SHOW search_path;

-- Configurar search_path (opcional)
SET search_path TO auth, public;

-- O permanentemente para la base de datos
ALTER DATABASE auth_db SET search_path TO auth, public;
```

### 4. Conexiones Existentes

Después de cambiar `DB_ESQUEMA`, debes:
- ✅ Reiniciar la aplicación
- ✅ Limpiar pools de conexión
- ✅ Verificar que las tablas existen en el nuevo esquema

## 🧪 Pruebas

### Verificar Configuración

```python
# test_schema.py
import asyncio
from app.core.config import settings
from app.infrastructure.db.repositories import SQLAlchemyUserRepository
from app.infrastructure.db.session import AsyncSessionLocal

async def test_schema():
    print(f"Esquema configurado: {settings.DB_ESQUEMA}")
    
    async with AsyncSessionLocal() as session:
        repo = SQLAlchemyUserRepository(session)
        
        # Intentar buscar usuario (esto probará la configuración)
        user = await repo.find_by_email("test@example.com")
        print("✅ Configuración de esquema funcionando correctamente")

asyncio.run(test_schema())
```

## 📚 Referencias

- [PostgreSQL Schemas Documentation](https://www.postgresql.org/docs/current/ddl-schemas.html)
- [SQLAlchemy Schema Support](https://docs.sqlalchemy.org/en/20/core/metadata.html#specifying-the-schema-name)
- [PostgreSQL search_path](https://www.postgresql.org/docs/current/ddl-schemas.html#DDL-SCHEMAS-PATH)

## 🆘 Solución de Problemas

### Error: "relation does not exist"

**Causa:** Las tablas están en un esquema diferente al configurado.

**Solución:**
1. Verificar `DB_ESQUEMA` en `.env`
2. Verificar que las tablas existan en ese esquema:
   ```sql
   SELECT table_schema, table_name 
   FROM information_schema.tables 
   WHERE table_name = 'users';
   ```

### Error: "schema does not exist"

**Causa:** El esquema no existe en la base de datos.

**Solución:**
```sql
CREATE SCHEMA IF NOT EXISTS tu_esquema;
```

### Error: "permission denied for schema"

**Causa:** El usuario no tiene permisos en el esquema.

**Solución:**
```sql
GRANT ALL PRIVILEGES ON SCHEMA tu_esquema TO tu_usuario;
```

## ✅ Checklist de Implementación

- [ ] Configurar `DB_ESQUEMA` en `.env`
- [ ] Crear el esquema en PostgreSQL (si no existe)
- [ ] Dar permisos al usuario de la base de datos
- [ ] Ejecutar migraciones con el script Python
- [ ] Verificar que las tablas existan en el esquema correcto
- [ ] Reiniciar la aplicación
- [ ] Probar login y operaciones básicas
- [ ] Revisar logs para confirmar que no hay errores

---

**🎯 Con estos cambios, tu aplicación puede trabajar con cualquier esquema de PostgreSQL, permitiendo mejor organización y segmentación de datos.**
