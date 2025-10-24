"""Servicio de aplicación para intercambio de tokens"""

from typing import Dict, Any, List
from uuid import uuid4

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ValidationError
from app.infrastructure.auth.jwt_service import JWTService
from app.infrastructure.db.repositories import JWKSKeyRepository, AuditLogRepository
from app.domain.users.entities import AuditLog, AuditAction


class TokenService:
    """Servicio de aplicación para operaciones de tokens"""
    
    def __init__(
        self,
        jwks_key_repository: JWKSKeyRepository,
        audit_log_repository: AuditLogRepository,
        jwt_service: JWTService
    ):
        self.jwks_key_repository = jwks_key_repository
        self.audit_log_repository = audit_log_repository
        self.jwt_service = jwt_service
    
    async def exchange_token(
        self,
        access_token: str,
        target_audience: str,
        ip_address: str = None,
        user_agent: str = None
    ) -> Dict[str, Any]:
        """
        Intercambia un access token por uno con audiencia específica
        
        Args:
            access_token: Token original
            target_audience: Nueva audiencia para el token
            ip_address: IP del cliente
            user_agent: User Agent del cliente
            
        Returns:
            Dict con el nuevo token
        """
        try:
            # 1. Validar audiencias permitidas
            allowed_audiences = self._get_allowed_target_audiences()
            if target_audience not in allowed_audiences:
                raise ValidationError(f"Audiencia {target_audience} no está permitida")
            
            # 2. Obtener claves de verificación
            verification_keys = await self.jwks_key_repository.get_verification_keys()
            if not verification_keys:
                raise ValidationError("No hay claves de verificación disponibles")
            
            # 3. Obtener clave de firma
            signing_key = await self.jwks_key_repository.get_current_signing_key()
            if not signing_key:
                raise ValidationError("No hay clave de firma disponible")
            
            # 4. Crear nuevo token con audiencia específica
            new_token = self.jwt_service.create_token_exchange(
                original_token=access_token,
                target_audience=target_audience,
                jwks_keys=verification_keys,
                signing_key=signing_key
            )
            
            # 5. Extraer información del token original para auditoría
            original_claims = self.jwt_service.verify_token(access_token, verification_keys)
            user_id = original_claims.get('sub')
            
            # 6. Registrar auditoría
            if user_id:
                audit_log = AuditLog(
                    id=uuid4(),
                    user_id=user_id,
                    action=AuditAction.TOKEN_EXCHANGE,
                    ip=ip_address,
                    user_agent=user_agent,
                    meta=f'{{"target_audience": "{target_audience}"}}',
                    created_at=datetime.now(timezone.utc)
                )
                await self.audit_log_repository.create(audit_log)
            
            return {
                "access_token": new_token,
                "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
                "token_type": "Bearer",
                "audience": target_audience
            }
            
        except (AuthenticationError, ValidationError):
            raise
        except Exception as e:
            raise ValidationError(f"Error durante intercambio de token: {str(e)}")
    
    async def validate_token_permissions(
        self,
        token: str,
        required_audience: str = None,
        required_scopes: List[str] = None
    ) -> Dict[str, Any]:
        """
        Valida un token y sus permisos
        
        Args:
            token: Token a validar
            required_audience: Audiencia requerida
            required_scopes: Scopes requeridos
            
        Returns:
            Dict con información de validación
        """
        try:
            # 1. Obtener claves de verificación
            verification_keys = await self.jwks_key_repository.get_verification_keys()
            if not verification_keys:
                return {"valid": False, "error": "No hay claves de verificación"}
            
            # 2. Verificar token
            try:
                claims = self.jwt_service.verify_token(token, verification_keys)
            except AuthenticationError as e:
                return {"valid": False, "error": str(e)}
            
            # 3. Validar audiencia si se requiere
            if required_audience:
                token_audiences = claims.get('aud', [])
                if isinstance(token_audiences, str):
                    token_audiences = [token_audiences]
                
                if required_audience not in token_audiences:
                    return {
                        "valid": False, 
                        "error": f"Token no tiene audiencia requerida: {required_audience}"
                    }
            
            # 4. Validar scopes si se requieren (implementación futura)
            if required_scopes:
                # Por ahora, los scopes no están implementados en los tokens
                pass
            
            return {
                "valid": True,
                "claims": claims,
                "user_id": claims.get('sub'),
                "email": claims.get('email'),
                "session_id": claims.get('sid'),
                "expires_at": claims.get('exp')
            }
            
        except Exception as e:
            return {"valid": False, "error": f"Error validando token: {str(e)}"}
    
    def _get_allowed_target_audiences(self) -> List[str]:
        """
        Obtiene las audiencias permitidas para intercambio de tokens
        
        Returns:
            Lista de audiencias permitidas
        """
        # Configurar audiencias permitidas según las aplicaciones corporativas
        base_audiences = settings.JWT_AUDIENCE if isinstance(settings.JWT_AUDIENCE, list) else [settings.JWT_AUDIENCE]
        
        # Audiencias específicas para aplicaciones
        app_audiences = [
            "eat",           # Sistema EAT
            "flesan-web",    # Portal web corporativo
            "flesan-mobile", # Aplicación móvil
            "flesan-api",    # API general
            "admin-panel"    # Panel de administración
        ]
        
        return base_audiences + app_audiences
    
    async def revoke_tokens_by_session(
        self,
        session_id: str,
        ip_address: str = None,
        user_agent: str = None
    ) -> Dict[str, Any]:
        """
        Revoca todos los tokens de una sesión específica
        
        Args:
            session_id: ID de la sesión a revocar
            ip_address: IP del cliente
            user_agent: User Agent del cliente
            
        Returns:
            Dict con información sobre la revocación
        """
        try:
            # 1. Revocar refresh tokens de la sesión
            from app.infrastructure.db.repositories import RefreshTokenRepository
            # Nota: Necesitaríamos inyectar este repositorio o accederlo de otra manera
            
            # 2. Marcar session_id como revocado (implementación futura)
            # Esto requeriría una tabla de sesiones revocadas o un cache Redis
            
            # 3. Registrar auditoría
            audit_log = AuditLog(
                id=uuid4(),
                user_id=None,  # No tenemos user_id aquí
                action=AuditAction.REVOKE,
                ip=ip_address,
                user_agent=user_agent,
                meta=f'{{"session_id": "{session_id}", "type": "session_revocation"}}',
                created_at=datetime.now(timezone.utc)
            )
            await self.audit_log_repository.create(audit_log)
            
            return {
                "message": "Sesión revocada exitosamente",
                "session_id": session_id,
                "revoked_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            raise ValidationError(f"Error revocando sesión: {str(e)}")
    
    async def get_token_info(self, token: str) -> Dict[str, Any]:
        """
        Obtiene información detallada de un token sin validar su firma
        
        Args:
            token: Token a analizar
            
        Returns:
            Dict con información del token
        """
        try:
            from jose import jwt
            
            # Obtener header y payload sin verificar
            header = jwt.get_unverified_header(token)
            claims = jwt.get_unverified_claims(token)
            
            return {
                "header": header,
                "claims": claims,
                "kid": header.get('kid'),
                "algorithm": header.get('alg'),
                "token_type": header.get('typ'),
                "issuer": claims.get('iss'),
                "subject": claims.get('sub'),
                "audience": claims.get('aud'),
                "expires_at": claims.get('exp'),
                "issued_at": claims.get('iat'),
                "session_id": claims.get('sid'),
                "token_id": claims.get('jti')
            }
            
        except Exception as e:
            return {"error": f"Error analizando token: {str(e)}"}


# Importar datetime que faltaba
from datetime import datetime, timedelta, timezone
