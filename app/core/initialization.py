"""Inicialización del sistema de autenticación"""

import asyncio
from datetime import datetime, timezone
from typing import Optional

from app.application.auth import JWKSService
from app.core.config import settings
from app.infrastructure.auth.jwt_service import JWTService
from app.infrastructure.db.repositories import JWKSKeyRepository
from app.infrastructure.db.session import get_db_session


async def initialize_auth_system() -> dict:
    """
    Inicializa el sistema de autenticación con la primera clave JWKS
    
    Returns:
        Dict con información sobre la inicialización
    """
    try:
        # Obtener sesión de base de datos
        async with get_db_session() as session:
            # Crear repositorios y servicios
            jwks_key_repository = JWKSKeyRepository(session)
            jwt_service = JWTService()
            jwks_service = JWKSService(jwks_key_repository, jwt_service)
            
            # Verificar si ya existe una clave activa
            current_key = await jwks_key_repository.get_current_signing_key()
            
            if current_key:
                return {
                    "status": "already_initialized",
                    "message": "Sistema ya inicializado",
                    "current_key_id": current_key.kid,
                    "created_at": current_key.created_at.isoformat()
                }
            
            # Crear primera clave
            first_key = await jwks_service.initialize_keys()
            
            # Confirmar transacción
            await session.commit()
            
            return {
                "status": "initialized",
                "message": "Sistema inicializado exitosamente",
                "key_id": first_key.kid,
                "created_at": first_key.created_at.isoformat(),
                "issuer": settings.JWT_ISSUER,
                "audience": settings.JWT_AUDIENCE
            }
            
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error inicializando sistema: {str(e)}"
        }


async def check_system_health() -> dict:
    """
    Verifica el estado de salud del sistema de autenticación
    
    Returns:
        Dict con información sobre el estado del sistema
    """
    try:
        async with get_db_session() as session:
            jwks_key_repository = JWKSKeyRepository(session)
            
            # Verificar claves
            active_keys = await jwks_key_repository.get_active_keys()
            verification_keys = await jwks_key_repository.get_verification_keys()
            all_keys = await jwks_key_repository.get_all_keys()
            
            # Verificar configuración
            config_issues = []
            
            if not settings.GOOGLE_CLIENT_ID:
                config_issues.append("GOOGLE_CLIENT_ID no configurado")
            
            if not settings.GOOGLE_CLIENT_SECRET:
                config_issues.append("GOOGLE_CLIENT_SECRET no configurado")
            
            if not settings.JWT_PRIVATE_KEY_PASSWORD:
                config_issues.append("JWT_PRIVATE_KEY_PASSWORD no configurado")
            
            if not settings.ALLOWED_DOMAINS:
                config_issues.append("ALLOWED_DOMAINS no configurado")
            
            # Determinar estado general
            if not active_keys:
                status = "critical"
                message = "No hay claves activas para firmar tokens"
            elif config_issues:
                status = "warning"
                message = f"Problemas de configuración: {', '.join(config_issues)}"
            else:
                status = "healthy"
                message = "Sistema funcionando correctamente"
            
            return {
                "status": status,
                "message": message,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "keys": {
                    "total": len(all_keys),
                    "active": len(active_keys),
                    "verification": len(verification_keys),
                    "current_signing_key": active_keys[0].kid if active_keys else None
                },
                "config": {
                    "issuer": settings.JWT_ISSUER,
                    "audience": settings.JWT_AUDIENCE,
                    "allowed_domains": settings.ALLOWED_DOMAINS,
                    "access_token_expire_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
                    "refresh_token_expire_days": settings.REFRESH_TOKEN_EXPIRE_DAYS,
                    "issues": config_issues
                }
            }
            
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error verificando estado del sistema: {str(e)}",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


async def rotate_keys_command() -> dict:
    """
    Comando para rotar claves JWKS
    
    Returns:
        Dict con información sobre la rotación
    """
    try:
        async with get_db_session() as session:
            jwks_key_repository = JWKSKeyRepository(session)
            jwt_service = JWTService()
            jwks_service = JWKSService(jwks_key_repository, jwt_service)
            
            # Ejecutar rotación
            result = await jwks_service.rotate_keys()
            
            # Confirmar transacción
            await session.commit()
            
            return result
            
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error durante rotación de claves: {str(e)}"
        }


def main():
    """Función principal para ejecutar desde línea de comandos"""
    import sys
    
    if len(sys.argv) < 2:
        print("Uso: python -m app.core.initialization <comando>")
        print("Comandos disponibles:")
        print("  init     - Inicializar sistema con primera clave")
        print("  health   - Verificar estado del sistema")
        print("  rotate   - Rotar claves JWKS")
        return
    
    command = sys.argv[1]
    
    if command == "init":
        result = asyncio.run(initialize_auth_system())
    elif command == "health":
        result = asyncio.run(check_system_health())
    elif command == "rotate":
        result = asyncio.run(rotate_keys_command())
    else:
        print(f"Comando desconocido: {command}")
        return
    
    # Mostrar resultado
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
