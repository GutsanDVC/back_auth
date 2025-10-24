"""Repositorio para JWKSKey"""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.domain.users.entities import JWKSKey, KeyStatus
from app.infrastructure.db.models import JWKSKeyModel


class JWKSKeyRepository:
    """Repositorio para operaciones de JWKSKey"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, jwks_key: JWKSKey) -> JWKSKey:
        """Crea una nueva clave JWKS"""
        model = JWKSKeyModel(
            id=jwks_key.id,
            kid=jwks_key.kid,
            public_jwk=jwks_key.public_jwk,
            private_pem_encrypted=jwks_key.private_pem_encrypted,
            status=jwks_key.status,
            created_at=jwks_key.created_at
        )
        
        self.session.add(model)
        await self.session.flush()
        
        return self._model_to_entity(model)
    
    async def get_by_id(self, key_id: UUID) -> Optional[JWKSKey]:
        """Obtiene una clave JWKS por ID"""
        stmt = select(JWKSKeyModel).where(JWKSKeyModel.id == key_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
    async def get_by_kid(self, kid: str) -> Optional[JWKSKey]:
        """Obtiene una clave JWKS por kid"""
        stmt = select(JWKSKeyModel).where(JWKSKeyModel.kid == kid)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
    async def get_active_keys(self) -> List[JWKSKey]:
        """Obtiene todas las claves activas"""
        stmt = select(JWKSKeyModel).where(
            JWKSKeyModel.status == KeyStatus.ACTIVE
        ).order_by(JWKSKeyModel.created_at.desc())
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def get_verification_keys(self) -> List[JWKSKey]:
        """Obtiene todas las claves que pueden verificar tokens (activas y en rotación)"""
        stmt = select(JWKSKeyModel).where(
            JWKSKeyModel.status.in_([KeyStatus.ACTIVE, KeyStatus.ROTATING])
        ).order_by(JWKSKeyModel.created_at.desc())
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def get_current_signing_key(self) -> Optional[JWKSKey]:
        """Obtiene la clave activa más reciente para firmar tokens"""
        stmt = select(JWKSKeyModel).where(
            JWKSKeyModel.status == KeyStatus.ACTIVE
        ).order_by(JWKSKeyModel.created_at.desc()).limit(1)
        
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
    async def update_status(self, key_id: UUID, status: KeyStatus) -> JWKSKey:
        """Actualiza el estado de una clave"""
        stmt = update(JWKSKeyModel).where(
            JWKSKeyModel.id == key_id
        ).values(status=status)
        
        result = await self.session.execute(stmt)
        if result.rowcount == 0:
            raise NotFoundError(f"JWKSKey con ID {key_id} no encontrada")
        
        # Obtener la clave actualizada
        updated_key = await self.get_by_id(key_id)
        if not updated_key:
            raise NotFoundError(f"JWKSKey con ID {key_id} no encontrada después de actualizar")
        
        return updated_key
    
    async def retire_old_keys(self, exclude_kid: str) -> int:
        """Retira todas las claves activas excepto la especificada"""
        stmt = update(JWKSKeyModel).where(
            JWKSKeyModel.status == KeyStatus.ACTIVE,
            JWKSKeyModel.kid != exclude_kid
        ).values(status=KeyStatus.RETIRED)
        
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def start_key_rotation(self, current_kid: str) -> int:
        """Inicia el proceso de rotación para una clave específica"""
        stmt = update(JWKSKeyModel).where(
            JWKSKeyModel.kid == current_kid,
            JWKSKeyModel.status == KeyStatus.ACTIVE
        ).values(status=KeyStatus.ROTATING)
        
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def get_all_keys(self) -> List[JWKSKey]:
        """Obtiene todas las claves (para administración)"""
        stmt = select(JWKSKeyModel).order_by(JWKSKeyModel.created_at.desc())
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def delete(self, key_id: UUID) -> bool:
        """Elimina una clave (solo para claves retiradas)"""
        # Primero verificar que la clave esté retirada
        key = await self.get_by_id(key_id)
        if not key or key.status != KeyStatus.RETIRED:
            return False
        
        stmt = select(JWKSKeyModel).where(JWKSKeyModel.id == key_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        if model:
            await self.session.delete(model)
            return True
        
        return False
    
    def _model_to_entity(self, model: JWKSKeyModel) -> JWKSKey:
        """Convierte un modelo SQLAlchemy a entidad de dominio"""
        return JWKSKey(
            id=model.id,
            kid=model.kid,
            public_jwk=model.public_jwk,
            private_pem_encrypted=model.private_pem_encrypted,
            status=model.status,
            created_at=model.created_at
        )
