"""Router para endpoints de autenticación corporativa"""

import logging
from typing import Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import BaseAppException, AuthenticationError, ValidationError
from app.application.auth import AuthService, TokenService
from app.infrastructure.auth.google_oauth_service import GoogleOAuthService
from app.infrastructure.auth.jwt_service import JWTService
from app.infrastructure.auth.user_token_service import UserTokenService
from app.infrastructure.db.repositories import (
    SQLAlchemyUserRepository,
    RefreshTokenRepository,
    JWKSKeyRepository,
    AuditLogRepository
)
from app.infrastructure.db.session import get_db
from app.interfaces.api.schemas.auth_schemas import (
    GoogleLoginRequest,
    LoginResponse,
    RefreshResponse,
    IntrospectRequest,
    IntrospectResponse,
    TokenExchangeRequest,
    TokenExchangeResponse,
    ErrorResponse
)

router = APIRouter(prefix="/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


# Dependencias de servicios
async def get_auth_service(session = Depends(get_db)) -> AuthService:
    """Dependency para obtener AuthService"""
    user_repository = SQLAlchemyUserRepository(session)
    refresh_token_repository = RefreshTokenRepository(session)
    jwks_key_repository = JWKSKeyRepository(session)
    audit_log_repository = AuditLogRepository(session)
    google_oauth_service = GoogleOAuthService()
    jwt_service = JWTService()
    
    return AuthService(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        jwks_key_repository=jwks_key_repository,
        audit_log_repository=audit_log_repository,
        google_oauth_service=google_oauth_service,
        jwt_service=jwt_service
    )


async def get_token_service(session = Depends(get_db)) -> TokenService:
    """Dependency para obtener TokenService"""
    jwks_key_repository = JWKSKeyRepository(session)
    audit_log_repository = AuditLogRepository(session)
    jwt_service = JWTService()
    
    return TokenService(
        jwks_key_repository=jwks_key_repository,
        audit_log_repository=audit_log_repository,
        jwt_service=jwt_service
    )


def get_client_ip(request: Request) -> Optional[str]:
    """Extrae la IP del cliente"""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_user_agent(request: Request) -> Optional[str]:
    """Extrae el User-Agent del cliente"""
    return request.headers.get("User-Agent")


@router.post(
    "/login/google",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Login con Google ID Token",
    description="Autentica un usuario usando un ID Token de Google y emite tokens corporativos",
    responses={
        200: {"description": "Login exitoso"},
        400: {"model": ErrorResponse, "description": "Token inválido o dominio no permitido"},
        401: {"model": ErrorResponse, "description": "Autenticación fallida"}
    }
)
async def login_google(
    request: GoogleLoginRequest,
    http_request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    user_token_service: UserTokenService = Depends(lambda: UserTokenService()),
    client_ip: Optional[str] = Depends(get_client_ip),
    user_agent: Optional[str] = Depends(get_user_agent)
):
    """
    Endpoint para login con Google ID Token
    
    Valida el ID Token de Google, verifica el dominio corporativo,
    crea o actualiza el usuario y emite tokens corporativos.
    """
    logger.info(
        "Iniciando login con Google",
        extra={"ip": client_ip, "user_agent": user_agent}
    )
    
    try:
        # Procesar login usando el servicio de aplicación
        login_result = await auth_service.login_with_google(
            id_token=request.id_token,
            ip_address=client_ip,
            user_agent=user_agent
        )
        
        # Configurar cookie de refresh token
        response.set_cookie(
            key="refresh_token",
            value=login_result["refresh_token_hash"],
            httponly=True,
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE,
            path="/auth",
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
        )

        # Generar y configurar cookie de user_token (HS256 con SECRET_KEY)
        try:
            user_info = login_result["user"]
            user_token = user_token_service.create_user_token(
                user_id=str(user_info["id"]),
                email=user_info["email"],
                name=user_info.get("name"),
                session_id=login_result["session_id"],
            )
            print(user_token)
            response.set_cookie(
                key=settings.USER_TOKEN_COOKIE_NAME,
                value=user_token,
                httponly=True,
                secure=settings.COOKIE_SECURE,
                samesite=settings.COOKIE_SAMESITE,
                path="/",
                max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            )
        except Exception as e:
            logger.warning("No se pudo generar user_token: %s", str(e))
        
        logger.info(
            "Login exitoso",
            extra={
                "user_id": login_result["user"]["id"],
                "email": login_result["user"]["email"],
                "session_id": login_result["session_id"]
            }
        )
        
        return LoginResponse(
            access_token=login_result["access_token"],
            token_type=login_result["token_type"],
            expires_in=login_result["expires_in"],
            session_id=login_result["session_id"],
            user=login_result["user"]
        )
        
    except AuthenticationError as e:
        logger.warning(
            f"Falló login: {str(e)}",
            extra={"ip": client_ip, "error_type": "authentication"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": str(e), "error_code": "AUTHENTICATION_FAILED"}
        )
    except ValidationError as e:
        logger.warning(
            f"Validación fallida en login: {str(e)}",
            extra={"ip": client_ip, "error_type": "validation"}
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "error_code": "VALIDATION_ERROR"}
        )
    except Exception as e:
        logger.error(
            f"Error inesperado en login: {str(e)}",
            extra={"ip": client_ip},
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error interno del servidor", "error_code": "INTERNAL_ERROR"}
        )


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    summary="Refresh de sesión",
    description="Renueva el access token usando el refresh token de la cookie",
    responses={
        200: {"description": "Token renovado exitosamente"},
        401: {"model": ErrorResponse, "description": "Refresh token inválido o expirado"}
    }
)
async def refresh_token(
    http_request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    user_token_service: UserTokenService = Depends(lambda: UserTokenService()),
    client_ip: Optional[str] = Depends(get_client_ip),
    user_agent: Optional[str] = Depends(get_user_agent)
):
    """
    Endpoint para renovar access token usando refresh token
    
    Lee el refresh token de la cookie, lo valida y emite un nuevo
    access token junto con un nuevo refresh token rotativo.
    """
    logger.info(
        "Iniciando refresh token",
        extra={"ip": client_ip, "user_agent": user_agent}
    )
    
    try:
        # Obtener refresh token de la cookie
        refresh_token_hash = http_request.cookies.get("refresh_token")
        
        # Log de debug de cookies
        if refresh_token_hash:
            logger.debug(
                "Refresh token encontrado en cookie",
                extra={"token_preview": refresh_token_hash[:20] + "..."}
            )
        else:
            logger.warning(
                "No se encontró cookie de refresh_token",
                extra={
                    "cookies_recibidas": list(http_request.cookies.keys()),
                    "ip": client_ip
                }
            )
        
        if not refresh_token_hash:
            raise AuthenticationError("Refresh token no encontrado")
        
        # Procesar refresh usando el servicio de aplicación
        refresh_result = await auth_service.refresh_token(
            refresh_token_hash=refresh_token_hash,
            ip_address=client_ip,
            user_agent=user_agent
        )
        
        # Configurar nueva cookie de refresh token (rotativo)
        response.set_cookie(
            key="refresh_token",
            value=refresh_result["refresh_token_hash"],
            httponly=True,
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE,
            path="/auth",
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
        )

        # Regenerar cookie de user_token para la nueva sesión
        try:
            user_info = refresh_result["user"]
            user_token = user_token_service.create_user_token(
                user_id=str(user_info["id"]),
                email=user_info["email"],
                name=user_info.get("name"),
                session_id=refresh_result["session_id"],
            )
            response.set_cookie(
                key=settings.USER_TOKEN_COOKIE_NAME,
                value=user_token,
                httponly=True,
                secure=settings.COOKIE_SECURE,
                samesite=settings.COOKIE_SAMESITE,
                path="/",
                max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            )
        except Exception as e:
            logger.warning("No se pudo regenerar user_token: %s", str(e))
        
        logger.info(
            "Refresh token exitoso",
            extra={
                "user_id": refresh_result["user"]["id"],
                "session_id": refresh_result["session_id"]
            }
        )
        
        return RefreshResponse(
            access_token=refresh_result["access_token"],
            token_type=refresh_result["token_type"],
            expires_in=refresh_result["expires_in"],
            session_id=refresh_result["session_id"],
            user=refresh_result["user"]
        )
        
    except AuthenticationError as e:
        logger.warning(
            f"Falló refresh token: {str(e)}",
            extra={"ip": client_ip, "error_type": "authentication"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": str(e), "error_code": "INVALID_REFRESH_TOKEN"}
        )
    except Exception as e:
        logger.error(
            f"Error inesperado en refresh: {str(e)}",
            extra={"ip": client_ip},
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error interno del servidor", "error_code": "INTERNAL_ERROR"}
        )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cerrar sesión",
    description="Revoca el refresh token y cierra la sesión del usuario",
    responses={
        204: {"description": "Sesión cerrada exitosamente"},
        401: {"model": ErrorResponse, "description": "Token inválido"}
    }
)
async def logout(
    http_request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    client_ip: Optional[str] = Depends(get_client_ip),
    user_agent: Optional[str] = Depends(get_user_agent)
):
    """
    Endpoint para cerrar sesión
    
    Revoca el refresh token y limpia las cookies de sesión.
    """
    logger.info(
        "Iniciando logout",
        extra={"ip": client_ip}
    )
    
    try:
        # Obtener refresh token de la cookie
        refresh_token_hash = http_request.cookies.get("refresh_token")
        
        if refresh_token_hash:
            logger.debug("Revocando refresh token")
            # Procesar logout usando el servicio de aplicación
            await auth_service.logout(
                refresh_token_hash=refresh_token_hash,
                ip_address=client_ip,
                user_agent=user_agent
            )
        
        else:
            logger.debug("Logout sin refresh token en cookie")
        
        # Limpiar cookie de refresh token
        response.delete_cookie(
            key="refresh_token",
            path="/auth",
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE
        )

        # Limpiar cookie de user_token
        response.delete_cookie(
            key=settings.USER_TOKEN_COOKIE_NAME,
            path="/",
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE,
        )
        
        logger.info(
            "Logout exitoso",
            extra={"ip": client_ip}
        )
        
        return Response(status_code=status.HTTP_204_NO_CONTENT)
        
    except Exception as e:
        logger.error(
            f"Error en logout: {str(e)}",
            extra={"ip": client_ip},
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error interno del servidor", "error_code": "INTERNAL_ERROR"}
        )


@router.post(
    "/introspect",
    response_model=IntrospectResponse,
    summary="Introspección de token",
    description="Verifica y obtiene información de un access token o refresh token",
    responses={
        200: {"description": "Token válido"},
        401: {"model": ErrorResponse, "description": "Token inválido"}
    }
)
async def introspect_token(
    request: IntrospectRequest,
    auth_service: AuthService = Depends(get_auth_service)
):
    """
    Endpoint para introspección de tokens
    
    Permite a microservicios internos verificar tokens sin
    validar localmente usando JWKS.
    """
    logger.debug(
        "Iniciando introspección de token",
        extra={"token_preview": request.token[:20] + "..." if len(request.token) > 20 else request.token}
    )
    
    try:
        # Procesar introspección usando el servicio de aplicación
        introspect_result = await auth_service.introspect_token(request.token)
        
        logger.info(
            "Introspección exitosa",
            extra={
                "active": introspect_result.get("active"),
                "user_id": introspect_result.get("sub")
            }
        )
        
        return IntrospectResponse(**introspect_result)
        
    except AuthenticationError as e:
        logger.debug(f"Token inválido en introspección: {str(e)}")
        return IntrospectResponse(active=False)
    except Exception as e:
        logger.error(
            f"Error en introspección: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error interno del servidor", "error_code": "INTERNAL_ERROR"}
        )


@router.post(
    "/token/exchange",
    response_model=TokenExchangeResponse,
    summary="Intercambio de token por aplicación",
    description="Intercambia un access token por uno con audiencia específica",
    responses={
        200: {"description": "Token intercambiado exitosamente"},
        400: {"model": ErrorResponse, "description": "Token o audiencia inválida"},
        401: {"model": ErrorResponse, "description": "Token inválido"}
    }
)
async def token_exchange(
    request: TokenExchangeRequest,
    http_request: Request,
    token_service: TokenService = Depends(get_token_service),
    client_ip: Optional[str] = Depends(get_client_ip),
    user_agent: Optional[str] = Depends(get_user_agent)
):
    """
    Endpoint para intercambio de tokens (Token Exchange)
    
    Permite obtener tokens con audiencia específica para
    aplicaciones que requieren tokens acotados.
    """
    logger.info(
        "Iniciando intercambio de token",
        extra={
            "target_audience": request.target_aud,
            "ip": client_ip
        }
    )
    
    try:
        # Procesar intercambio usando el servicio de aplicación
        exchange_result = await token_service.exchange_token(
            access_token=request.access_token,
            target_audience=request.target_aud,
            ip_address=client_ip,
            user_agent=user_agent
        )
        
        logger.info(
            "Intercambio de token exitoso",
            extra={
                "target_audience": request.target_aud,
                "ip": client_ip
            }
        )
        
        return TokenExchangeResponse(
            access_token=exchange_result["access_token"],
            expires_in=exchange_result["expires_in"],
            token_type=exchange_result["token_type"]
        )
        
    except AuthenticationError as e:
        logger.warning(
            f"Falló intercambio de token: {str(e)}",
            extra={"ip": client_ip, "target_aud": request.target_aud}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": str(e), "error_code": "INVALID_TOKEN"}
        )
    except ValidationError as e:
        logger.warning(
            f"Validación fallida en intercambio: {str(e)}",
            extra={"ip": client_ip, "target_aud": request.target_aud}
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "error_code": "VALIDATION_ERROR"}
        )
    except Exception as e:
        logger.error(
            f"Error inesperado en intercambio: {str(e)}",
            extra={"ip": client_ip},
            exc_info=True
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error interno del servidor", "error_code": "INTERNAL_ERROR"}
        )
