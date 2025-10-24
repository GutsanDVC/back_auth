"""Servicio de aplicación para autenticación"""

from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
from uuid import uuid4
import logging

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ValidationError, NotFoundError
from app.core.security import Role
from app.domain.users.entities import User, RefreshToken, AuditLog, AuditAction
from app.domain.users.services import UserDomainService
from app.infrastructure.auth.google_oauth_service import GoogleOAuthService
from app.infrastructure.auth.jwt_service import JWTService
from app.infrastructure.db.repositories import (
    SQLAlchemyUserRepository,
    RefreshTokenRepository,
    JWKSKeyRepository,
    AuditLogRepository
)


class AuthService:
    """Servicio de aplicación para operaciones de autenticación"""
    
    def __init__(
        self,
        user_repository: SQLAlchemyUserRepository,
        refresh_token_repository: RefreshTokenRepository,
        jwks_key_repository: JWKSKeyRepository,
        audit_log_repository: AuditLogRepository,
        google_oauth_service: GoogleOAuthService,
        jwt_service: JWTService
    ):
        self.user_repository = user_repository
        self.refresh_token_repository = refresh_token_repository
        self.jwks_key_repository = jwks_key_repository
        self.audit_log_repository = audit_log_repository
        self.google_oauth_service = google_oauth_service
        self.jwt_service = jwt_service
        self.logger = logging.getLogger("security")  # Logger de seguridad
    
    async def login_with_google(
        self,
        id_token: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Procesa el login con Google ID Token
        
        Args:
            id_token: ID Token de Google
            ip_address: IP del cliente
            user_agent: User Agent del cliente
            
        Returns:
            Dict con access_token, session_id y información del usuario
        """
        try:
            # 1. Validar ID Token de Google
            google_user_info = await self.google_oauth_service.validate_id_token(id_token)
            
            # 2. Verificar dominio corporativo
            email = google_user_info['email']
            if not self.google_oauth_service.validate_corporate_domain(email, settings.ALLOWED_DOMAINS):
                domain = self.google_oauth_service.extract_domain_from_email(email)
                raise AuthenticationError(f"Dominio {domain} no está permitido para acceso corporativo")
            
            # 3. Buscar o crear usuario
            user = await self._get_or_create_user(google_user_info)
            
            # 4. Generar session_id único
            session_id = str(uuid4())
            
            # 5. Obtener clave de firma activa
            signing_key = await self.jwks_key_repository.get_current_signing_key()
            if not signing_key:
                raise ValidationError("No hay claves de firma disponibles")
            
            # 6. Crear Access Token
            access_token = self.jwt_service.create_access_token(
                user_id=str(user.id),
                email=user.email,
                session_id=session_id,
                jwks_key=signing_key
            )
            
            # 7. Crear Refresh Token
            refresh_token_hash = self.jwt_service.create_refresh_token_hash(
                str(user.id), session_id
            )
            
            refresh_token_entity = RefreshToken(
                id=uuid4(),
                user_id=user.id,
                session_id=session_id,
                token_hash=refresh_token_hash,
                expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
                created_at=datetime.now(timezone.utc)
            )
            
            await self.refresh_token_repository.create(refresh_token_entity)
            
            # 8. Actualizar último login del usuario
            user.update_last_login(datetime.now(timezone.utc))
            await self.user_repository.update(user)
            
            # 9. Registrar auditoría
            audit_log = AuditLog.create_login_log(
                log_id=uuid4(),
                user_id=user.id,
                ip=ip_address,
                user_agent=user_agent,
                session_id=session_id,
                provider="google"
            )
            await self.audit_log_repository.create(audit_log)
            
            # 10. Log de seguridad - Login exitoso
            self.logger.info(
                f"Login exitoso: {email}",
                extra={
                    "event": "login_success",
                    "user_id": str(user.id),
                    "email": email,
                    "session_id": session_id,
                    "ip": ip_address,
                    "user_agent": user_agent,
                    "provider": "google"
                }
            )
            
            return {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "session_id": session_id,
                "refresh_token_hash": refresh_token_hash,  # Para la cookie
                "user": {
                    "id": int(str(user.id).replace('-', '')[:10], 16),  # Convertir UUID a int para compatibilidad
                    "email": user.email,
                    "name": user.full_name,
                    "picture": user.picture
                }
            }
            
        except AuthenticationError as e:
            # Log de seguridad - Login fallido
            self.logger.warning(
                f"Login fallido: {str(e)}",
                extra={
                    "event": "login_failed",
                    "reason": str(e),
                    "ip": ip_address,
                    "user_agent": user_agent,
                    "provider": "google"
                }
            )
            # Re-lanzar errores de autenticación
            raise
        except Exception as e:
            # Log de seguridad - Error en login
            self.logger.error(
                f"Error durante login: {str(e)}",
                extra={
                    "event": "login_error",
                    "error": str(e),
                    "ip": ip_address,
                    "user_agent": user_agent
                }
            )
            # Registrar error y lanzar excepción genérica
            raise AuthenticationError(f"Error durante el proceso de login: {str(e)}")
    
    async def refresh_token(
        self,
        refresh_token_hash: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Renueva un access token usando refresh token
        
        Args:
            refresh_token_hash: Hash del refresh token
            ip_address: IP del cliente
            user_agent: User Agent del cliente
            
        Returns:
            Dict con nuevo access_token y refresh_token
        """
        try:
            # 1. Validar refresh token
            refresh_token = await self.refresh_token_repository.get_by_token_hash(refresh_token_hash)
            if not refresh_token or not refresh_token.is_valid:
                raise AuthenticationError("Refresh token inválido o expirado")
            
            # 2. Obtener usuario
            user = await self.user_repository.get_by_id(refresh_token.user_id)
            if not user or not user.is_active:
                raise AuthenticationError("Usuario no encontrado o inactivo")
            
            # 3. Revocar refresh token actual
            await self.refresh_token_repository.revoke_by_token_hash(refresh_token_hash)
            
            # 4. Generar nuevo session_id
            new_session_id = str(uuid4())
            
            # 5. Obtener clave de firma activa
            signing_key = await self.jwks_key_repository.get_current_signing_key()
            if not signing_key:
                raise ValidationError("No hay claves de firma disponibles")
            
            # 6. Crear nuevo Access Token
            new_access_token = self.jwt_service.create_access_token(
                user_id=str(user.id),
                email=user.email,
                session_id=new_session_id,
                jwks_key=signing_key
            )
            
            # 7. Crear nuevo Refresh Token (rotativo)
            new_refresh_token_hash = self.jwt_service.create_refresh_token_hash(
                str(user.id), new_session_id
            )
            
            new_refresh_token_entity = RefreshToken(
                id=uuid4(),
                user_id=user.id,
                session_id=new_session_id,
                token_hash=new_refresh_token_hash,
                expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
                created_at=datetime.now(timezone.utc)
            )
            
            await self.refresh_token_repository.create(new_refresh_token_entity)
            
            # 8. Registrar auditoría
            audit_log = AuditLog(
                id=uuid4(),
                user_id=user.id,
                action=AuditAction.REFRESH,
                ip=ip_address,
                user_agent=user_agent,
                meta=f'{{"session_id": "{new_session_id}"}}',
                created_at=datetime.now(timezone.utc)
            )
            await self.audit_log_repository.create(audit_log)
            
            return {
                "access_token": new_access_token,
                "token_type": "Bearer",
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "session_id": new_session_id,
                "refresh_token_hash": new_refresh_token_hash,
                "user": {
                    "id": int(str(user.id).replace('-', '')[:10], 16),
                    "email": user.email,
                    "name": user.full_name,
                    "picture": user.picture
                }
            }
            
        except AuthenticationError:
            raise
        except Exception as e:
            raise AuthenticationError(f"Error durante el refresh de token: {str(e)}")
    
    async def logout(
        self,
        refresh_token_hash: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> bool:
        """
        Cierra sesión revocando el refresh token
        
        Args:
            refresh_token_hash: Hash del refresh token
            ip_address: IP del cliente
            user_agent: User Agent del cliente
            
        Returns:
            True si se cerró la sesión exitosamente
        """
        try:
            # 1. Obtener refresh token
            refresh_token = await self.refresh_token_repository.get_by_token_hash(refresh_token_hash)
            
            user_id = None
            session_id = None
            
            if refresh_token:
                user_id = refresh_token.user_id
                session_id = refresh_token.session_id
                
                # 2. Revocar refresh token
                await self.refresh_token_repository.revoke_by_token_hash(refresh_token_hash)
            
            # 3. Registrar auditoría (incluso si el token no existe)
            if user_id:
                audit_log = AuditLog.create_logout_log(
                    log_id=uuid4(),
                    user_id=user_id,
                    ip=ip_address,
                    user_agent=user_agent,
                    session_id=session_id
                )
                await self.audit_log_repository.create(audit_log)
            
            return True
            
        except Exception as e:
            # No lanzar excepción en logout, solo registrar
            return False
    
    async def introspect_token(self, token: str) -> Dict[str, Any]:
        """
        Introspecciona un token (access o refresh)
        
        Args:
            token: Token a verificar
            
        Returns:
            Dict con información del token
        """
        try:
            # 1. Obtener claves de verificación
            verification_keys = await self.jwks_key_repository.get_verification_keys()
            if not verification_keys:
                return {"active": False}
            
            # 2. Intentar verificar como JWT (access token)
            try:
                claims = self.jwt_service.verify_token(token, verification_keys)
                
                # 3. Verificar que el usuario siga activo
                user = await self.user_repository.get_by_id(claims.get('sub'))
                if not user or not user.is_active:
                    return {"active": False}
                
                return {
                    "active": True,
                    "sub": claims.get('sub'),
                    "email": claims.get('email'),
                    "exp": claims.get('exp'),
                    "iss": claims.get('iss'),
                    "aud": claims.get('aud'),
                    "sid": claims.get('sid'),
                    "iat": claims.get('iat'),
                    "jti": claims.get('jti')
                }
                
            except AuthenticationError:
                # 4. Si no es JWT válido, verificar como refresh token
                refresh_token = await self.refresh_token_repository.get_by_token_hash(token)
                if refresh_token and refresh_token.is_valid:
                    user = await self.user_repository.get_by_id(refresh_token.user_id)
                    if user and user.is_active:
                        return {
                            "active": True,
                            "sub": str(refresh_token.user_id),
                            "exp": int(refresh_token.expires_at.timestamp()),
                            "token_type": "refresh_token"
                        }
                
                return {"active": False}
                
        except Exception:
            return {"active": False}
    
    async def _get_or_create_user(self, google_user_info: Dict[str, Any]) -> User:
        """Obtiene un usuario existente o crea uno nuevo desde información de Google"""
        email = google_user_info['email']
        
        # Buscar usuario existente
        user = await self.user_repository.get_by_email(email)
        
        if user:
            # Actualizar información del usuario existente
            user = UserDomainService.update_user_info(
                user,
                first_name=google_user_info.get('given_name', user.first_name),
                last_name=google_user_info.get('family_name', user.last_name),
                picture=google_user_info.get('picture', user.picture)
            )
            await self.user_repository.update(user)
            return user
        
        # Crear nuevo usuario
        user = UserDomainService.create_user_from_google_token(
            email=email,
            first_name=google_user_info.get('given_name', ''),
            last_name=google_user_info.get('family_name', ''),
            picture=google_user_info.get('picture'),
            allowed_domains=settings.ALLOWED_DOMAINS,
            default_roles=[Role.USER]  # Rol por defecto para nuevos usuarios
        )
        
        return await self.user_repository.create(user)
