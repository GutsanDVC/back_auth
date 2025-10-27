"""Esquemas para endpoints de autenticación"""

from typing import Optional, List, Union, Any, Dict
from pydantic import BaseModel, Field, EmailStr


# Requests
class GoogleLoginRequest(BaseModel):
    """Request para login con Google ID Token"""
    id_token: str = Field(..., description="ID Token de Google OAuth2")


class IntrospectRequest(BaseModel):
    """Request para introspección de token"""
    token: str = Field(..., description="Access token o refresh token a verificar")


class TokenExchangeRequest(BaseModel):
    """Request para intercambio de token"""
    access_token: str = Field(..., description="Access token original")
    target_aud: str = Field(..., description="Audiencia objetivo para el nuevo token")


# User info
class UserInfo(BaseModel):
    """Información básica del usuario"""
    id: int = Field(..., description="ID interno del usuario")
    email: EmailStr = Field(..., description="Email del usuario")
    name: str = Field(..., description="Nombre completo del usuario")
    picture: Optional[str] = Field(None, description="URL de la imagen de perfil")


# Responses
class LoginResponse(BaseModel):
    """Response para login exitoso"""
    access_token: str = Field(..., description="JWT Access Token")
    token_type: str = Field("Bearer", description="Tipo de token")
    expires_in: int = Field(..., description="Segundos hasta la expiración del access token")
    session_id: str = Field(..., description="ID único de la sesión")
    user: UserInfo = Field(..., description="Información del usuario autenticado")


class RefreshResponse(BaseModel):
    """Response para refresh de token"""
    access_token: str = Field(..., description="Nuevo JWT Access Token")
    token_type: str = Field("Bearer", description="Tipo de token")
    expires_in: int = Field(..., description="Segundos hasta la expiración del access token")
    session_id: str = Field(..., description="ID de la sesión")
    user: UserInfo = Field(..., description="Información del usuario")


class IntrospectResponse(BaseModel):
    """Response para introspección de token"""
    active: bool = Field(..., description="Si el token está activo")
    sub: Optional[str] = Field(None, description="Subject (user_id) del token")
    email: Optional[EmailStr] = Field(None, description="Email del usuario")
    exp: Optional[int] = Field(None, description="Timestamp de expiración")
    iss: Optional[str] = Field(None, description="Emisor del token")
    aud: Optional[Union[str, List[str]]] = Field(None, description="Audiencia del token")
    sid: Optional[str] = Field(None, description="Session ID")
    iat: Optional[int] = Field(None, description="Timestamp de emisión")
    jti: Optional[str] = Field(None, description="JWT ID único")


class TokenExchangeResponse(BaseModel):
    """Response para intercambio de token"""
    access_token: str = Field(..., description="Nuevo JWT con audiencia específica")
    expires_in: int = Field(..., description="Segundos hasta la expiración")
    token_type: str = Field("Bearer", description="Tipo de token")


class JWKSResponse(BaseModel):
    """Response para endpoint JWKS"""
    keys: List[Dict[str, Any]] = Field(..., description="Array de claves públicas JWK")


class OpenIDConfiguration(BaseModel):
    """Response para OpenID Connect configuration"""
    issuer: str = Field(..., description="URL del emisor")
    authorization_endpoint: Optional[str] = Field(None, description="Endpoint de autorización")
    token_endpoint: Optional[str] = Field(None, description="Endpoint de token")
    userinfo_endpoint: Optional[str] = Field(None, description="Endpoint de información del usuario")
    jwks_uri: str = Field(..., description="URI de las claves públicas JWKS")
    introspection_endpoint: str = Field(..., description="Endpoint de introspección")
    revocation_endpoint: str = Field(..., description="Endpoint de revocación")
    token_exchange_endpoint: str = Field(..., description="Endpoint de intercambio de tokens")
    response_types_supported: List[str] = Field(
        default=["code", "token", "id_token"],
        description="Tipos de respuesta soportados"
    )
    subject_types_supported: List[str] = Field(
        default=["public"],
        description="Tipos de subject soportados"
    )
    id_token_signing_alg_values_supported: List[str] = Field(
        default=["RS256"],
        description="Algoritmos de firma soportados para ID tokens"
    )
    scopes_supported: List[str] = Field(
        default=["openid", "email", "profile"],
        description="Scopes soportados"
    )
    token_endpoint_auth_methods_supported: List[str] = Field(
        default=["client_secret_basic", "client_secret_post"],
        description="Métodos de autenticación soportados"
    )
    claims_supported: List[str] = Field(
        default=["sub", "email", "email_verified", "name", "picture", "iss", "aud", "exp", "iat"],
        description="Claims soportados"
    )


class HealthResponse(BaseModel):
    """Response para endpoint de salud"""
    status: str = Field("ok", description="Estado del servicio")
    timestamp: str = Field(..., description="Timestamp de la respuesta")
    version: Optional[str] = Field(None, description="Versión del servicio")


class ErrorResponse(BaseModel):
    """Response estándar para errores"""
    message: str = Field(..., description="Mensaje de error")
    error_code: str = Field(..., description="Código de error")
    details: Optional[Dict[str, Any]] = Field(None, description="Detalles adicionales del error")
    timestamp: Optional[str] = Field(None, description="Timestamp del error")
