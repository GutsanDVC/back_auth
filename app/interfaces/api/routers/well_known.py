"""Router para endpoints .well-known (JWKS y OpenID Connect)"""

import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, status, Depends

from app.core.config import settings
from app.application.auth import JWKSService
from app.infrastructure.auth.jwt_service import JWTService
from app.infrastructure.db.repositories import JWKSKeyRepository
from app.infrastructure.db.session import get_db
from app.interfaces.api.schemas.auth_schemas import JWKSResponse, OpenIDConfiguration, HealthResponse

router = APIRouter(tags=["well-known"])
logger = logging.getLogger(__name__)


# Dependencia para JWKSService
async def get_jwks_service(session = Depends(get_db)) -> JWKSService:
    """Dependency para obtener JWKSService"""
    jwks_key_repository = JWKSKeyRepository(session)
    jwt_service = JWTService()
    
    return JWKSService(
        jwks_key_repository=jwks_key_repository,
        jwt_service=jwt_service
    )


@router.get(
    "/.well-known/jwks.json",
    response_model=JWKSResponse,
    summary="Claves públicas JWKS",
    description="Endpoint para obtener las claves públicas para validación de JWT",
    responses={
        200: {"description": "Claves públicas obtenidas exitosamente"}
    }
)
async def get_jwks(jwks_service: JWKSService = Depends(get_jwks_service)):
    """
    Endpoint para obtener las claves públicas JWKS
    
    Retorna las claves públicas activas que pueden ser usadas
    por los microservicios para validar JWT localmente.
    """
    try:
        # Obtener claves públicas usando el servicio
        jwks_response = await jwks_service.get_public_keys()
        
        logger.debug(f"JWKS obtenido: {len(jwks_response.get('keys', []))} claves públicas")
        
        return JWKSResponse(**jwks_response)
        
    except Exception as e:
        logger.error(
            f"Error obteniendo claves JWKS: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error obteniendo claves JWKS", "error_code": "JWKS_ERROR"}
        )


@router.get(
    "/.well-known/openid-configuration",
    response_model=OpenIDConfiguration,
    summary="Configuración OpenID Connect",
    description="Endpoint de metadata OpenID Connect para auto-configuración de clientes",
    responses={
        200: {"description": "Configuración obtenida exitosamente"}
    }
)
async def get_openid_configuration():
    """
    Endpoint para configuración OpenID Connect
    
    Facilita la auto-configuración de clientes proporcionando
    metadata sobre los endpoints y capacidades del servidor.
    """
    try:
        base_url = settings.JWT_ISSUER.rstrip('/')
        
        logger.debug("Configuración OpenID solicitada")
        
        return OpenIDConfiguration(
            issuer=settings.JWT_ISSUER,
            authorization_endpoint=f"{base_url}/auth/authorize",  # Opcional, no implementado
            token_endpoint=f"{base_url}/auth/token",  # Opcional, no implementado
            userinfo_endpoint=f"{base_url}/auth/userinfo",  # Opcional, no implementado
            jwks_uri=f"{base_url}/.well-known/jwks.json",
            introspection_endpoint=f"{base_url}/auth/introspect",
            revocation_endpoint=f"{base_url}/auth/logout",
            token_exchange_endpoint=f"{base_url}/auth/token/exchange",
            response_types_supported=["code", "token", "id_token"],
            subject_types_supported=["public"],
            id_token_signing_alg_values_supported=["RS256"],
            scopes_supported=["openid", "email", "profile"],
            token_endpoint_auth_methods_supported=["client_secret_basic", "client_secret_post"],
            claims_supported=[
                "sub", "email", "email_verified", "name", "picture", 
                "iss", "aud", "exp", "iat", "sid", "jti"
            ]
        )
        
    except Exception as e:
        logger.error(
            f"Error obteniendo configuración OpenID: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error obteniendo configuración OpenID", "error_code": "OPENID_CONFIG_ERROR"}
        )


@router.get(
    "/healthz",
    response_model=HealthResponse,
    summary="Estado de salud del servicio",
    description="Endpoint para verificar el estado de salud del servidor de autenticación",
    responses={
        200: {"description": "Servicio funcionando correctamente"}
    }
)
async def health_check():
    """
    Endpoint de salud del servicio
    
    Permite verificar que el servidor de autenticación
    está funcionando correctamente.
    """
    try:
        # TODO: Implementar verificaciones adicionales:
        # - Conectividad a base de datos
        # - Estado de claves JWKS
        # - Conectividad a Google OAuth2
        
        return HealthResponse(
            status="ok",
            timestamp=datetime.now(timezone.utc).isoformat(),
            version=settings.VERSION
        )
        
    except Exception as e:
        logger.error(
            f"Health check falló: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"message": "Servicio no disponible", "error_code": "SERVICE_UNAVAILABLE"}
        )
