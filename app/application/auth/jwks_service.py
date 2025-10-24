"""Servicio de aplicación para manejo de claves JWKS"""

from typing import Dict, Any, List, Optional
from uuid import uuid4

from app.core.exceptions import ValidationError, NotFoundError
from app.domain.users.entities import JWKSKey, KeyStatus
from app.infrastructure.auth.jwt_service import JWTService
from app.infrastructure.db.repositories import JWKSKeyRepository


class JWKSService:
    """Servicio de aplicación para operaciones de claves JWKS"""
    
    def __init__(
        self,
        jwks_key_repository: JWKSKeyRepository,
        jwt_service: JWTService
    ):
        self.jwks_key_repository = jwks_key_repository
        self.jwt_service = jwt_service
    
    async def get_public_keys(self) -> Dict[str, Any]:
        """
        Obtiene las claves públicas para el endpoint JWKS
        
        Returns:
            Dict en formato JWKS con las claves públicas
        """
        try:
            # Obtener claves que pueden verificar tokens (activas y en rotación)
            verification_keys = await self.jwks_key_repository.get_verification_keys()
            
            return self.jwt_service.generate_jwks_response(verification_keys)
            
        except Exception as e:
            raise ValidationError(f"Error obteniendo claves públicas: {str(e)}")
    
    async def generate_new_key(self, kid: Optional[str] = None) -> JWKSKey:
        """
        Genera una nueva clave RSA para firmar JWT
        
        Args:
            kid: Key ID opcional, si no se proporciona se genera uno
            
        Returns:
            Nueva clave JWKS creada
        """
        try:
            # Generar nueva clave
            new_key = self.jwt_service.generate_key_pair(kid)
            
            # Guardar en base de datos
            return await self.jwks_key_repository.create(new_key)
            
        except Exception as e:
            raise ValidationError(f"Error generando nueva clave: {str(e)}")
    
    async def rotate_keys(self) -> Dict[str, Any]:
        """
        Inicia el proceso de rotación de claves
        
        Returns:
            Dict con información sobre la rotación
        """
        try:
            # 1. Obtener clave activa actual
            current_key = await self.jwks_key_repository.get_current_signing_key()
            
            # 2. Generar nueva clave
            new_key = await self.generate_new_key()
            
            # 3. Si hay clave actual, marcarla como en rotación
            if current_key:
                await self.jwks_key_repository.update_status(
                    current_key.id, 
                    KeyStatus.ROTATING
                )
            
            # 4. La nueva clave ya está activa por defecto
            
            return {
                "message": "Rotación de claves iniciada",
                "new_key_id": new_key.kid,
                "previous_key_id": current_key.kid if current_key else None,
                "status": "success"
            }
            
        except Exception as e:
            raise ValidationError(f"Error durante rotación de claves: {str(e)}")
    
    async def complete_key_rotation(self, old_key_id: str) -> Dict[str, Any]:
        """
        Completa el proceso de rotación retirando la clave antigua
        
        Args:
            old_key_id: ID de la clave a retirar
            
        Returns:
            Dict con información sobre la finalización
        """
        try:
            # 1. Buscar la clave antigua
            old_key = await self.jwks_key_repository.get_by_kid(old_key_id)
            if not old_key:
                raise NotFoundError(f"Clave con ID {old_key_id} no encontrada")
            
            # 2. Verificar que esté en rotación
            if old_key.status != KeyStatus.ROTATING:
                raise ValidationError(f"La clave {old_key_id} no está en proceso de rotación")
            
            # 3. Retirar la clave antigua
            await self.jwks_key_repository.update_status(old_key.id, KeyStatus.RETIRED)
            
            return {
                "message": "Rotación de claves completada",
                "retired_key_id": old_key_id,
                "status": "success"
            }
            
        except (NotFoundError, ValidationError):
            raise
        except Exception as e:
            raise ValidationError(f"Error completando rotación de claves: {str(e)}")
    
    async def get_key_status(self) -> Dict[str, Any]:
        """
        Obtiene el estado actual de las claves
        
        Returns:
            Dict con información sobre todas las claves
        """
        try:
            all_keys = await self.jwks_key_repository.get_all_keys()
            
            active_keys = [k for k in all_keys if k.status == KeyStatus.ACTIVE]
            rotating_keys = [k for k in all_keys if k.status == KeyStatus.ROTATING]
            retired_keys = [k for k in all_keys if k.status == KeyStatus.RETIRED]
            
            return {
                "total_keys": len(all_keys),
                "active_keys": len(active_keys),
                "rotating_keys": len(rotating_keys),
                "retired_keys": len(retired_keys),
                "current_signing_key": active_keys[0].kid if active_keys else None,
                "keys": [
                    {
                        "kid": key.kid,
                        "status": key.status.value,
                        "created_at": key.created_at.isoformat(),
                        "can_sign": key.can_sign_tokens(),
                        "can_verify": key.can_verify_tokens()
                    }
                    for key in all_keys
                ]
            }
            
        except Exception as e:
            raise ValidationError(f"Error obteniendo estado de claves: {str(e)}")
    
    async def initialize_keys(self) -> JWKSKey:
        """
        Inicializa el sistema con la primera clave si no existe ninguna
        
        Returns:
            Primera clave creada
        """
        try:
            # Verificar si ya existen claves activas
            current_key = await self.jwks_key_repository.get_current_signing_key()
            if current_key:
                return current_key
            
            # Crear primera clave
            first_key = await self.generate_new_key("initial-key")
            
            return first_key
            
        except Exception as e:
            raise ValidationError(f"Error inicializando claves: {str(e)}")
    
    async def cleanup_retired_keys(self, keep_days: int = 30) -> Dict[str, Any]:
        """
        Limpia claves retiradas antiguas
        
        Args:
            keep_days: Días para mantener claves retiradas antes de eliminar
            
        Returns:
            Dict con información sobre la limpieza
        """
        try:
            # Por seguridad, no implementamos eliminación automática
            # Las claves retiradas se mantienen para auditoría
            retired_keys = await self.jwks_key_repository.get_all_keys()
            retired_count = len([k for k in retired_keys if k.status == KeyStatus.RETIRED])
            
            return {
                "message": "Las claves retiradas se mantienen para auditoría",
                "retired_keys_count": retired_count,
                "recommendation": "Revisar manualmente las claves retiradas antiguas"
            }
            
        except Exception as e:
            raise ValidationError(f"Error en limpieza de claves: {str(e)}")
