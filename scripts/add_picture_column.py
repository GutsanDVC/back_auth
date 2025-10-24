"""Script para agregar la columna picture a la tabla users"""

import asyncio
import sys
from pathlib import Path

# Agregar el directorio raíz al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from app.core.config import settings
from app.infrastructure.db.session import engine


async def add_picture_column():
    """Agrega la columna picture a la tabla users si no existe"""
    
    schema = settings.DB_ESQUEMA
    print(f"🔍 Esquema de base de datos: {schema}")
    
    async with engine.begin() as conn:
        # Verificar si la columna ya existe
        result = await conn.execute(text("""
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.columns 
                WHERE table_schema = :schema
                AND table_name = 'users' 
                AND column_name = 'picture'
            )
        """), {"schema": schema})
        
        column_exists = result.scalar()
        
        if column_exists:
            print(f"✅ La columna 'picture' ya existe en la tabla '{schema}.users'")
            return
        
        # Agregar la columna
        print(f"🔧 Agregando columna 'picture' a la tabla '{schema}.users'...")
        await conn.execute(text(f"""
            ALTER TABLE {schema}.users 
            ADD COLUMN picture VARCHAR(500)
        """))
        
        # Agregar comentario
        await conn.execute(text(f"""
            COMMENT ON COLUMN {schema}.users.picture IS 'URL de imagen de perfil de Google'
        """))
        
        print("✅ Columna 'picture' agregada exitosamente")
        
        # Mostrar estructura de la tabla
        print(f"\n📋 Estructura de la tabla '{schema}.users':")
        result = await conn.execute(text("""
            SELECT 
                column_name, 
                data_type, 
                character_maximum_length, 
                is_nullable
            FROM information_schema.columns
            WHERE table_schema = :schema
            AND table_name = 'users'
            ORDER BY ordinal_position
        """), {"schema": schema})
        
        for row in result:
            nullable = "NULL" if row.is_nullable == "YES" else "NOT NULL"
            max_length = f"({row.character_maximum_length})" if row.character_maximum_length else ""
            print(f"  - {row.column_name}: {row.data_type}{max_length} {nullable}")


async def main():
    """Función principal"""
    try:
        print("🚀 Iniciando migración de base de datos...")
        await add_picture_column()
        print("\n🎉 Migración completada exitosamente")
    except Exception as e:
        print(f"\n❌ Error durante la migración: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
