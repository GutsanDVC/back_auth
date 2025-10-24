"""Repositorio para RefreshToken"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.domain.users.entities import RefreshToken
from app.infrastructure.db.models import RefreshTokenModel


class RefreshTokenRepository:
    """Repositorio para operaciones de RefreshToken"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, refresh_token: RefreshToken) -> RefreshToken:
        """Crea un nuevo refresh token"""
        model = RefreshTokenModel(
            id=refresh_token.id,
            user_id=refresh_token.user_id,
            session_id=refresh_token.session_id,
            token_hash=refresh_token.token_hash,
            expires_at=refresh_token.expires_at,
            created_at=refresh_token.created_at,
            revoked_at=refresh_token.revoked_at
        )
        
        self.session.add(model)
        await self.session.flush()
        
        return self._model_to_entity(model)
    
    async def get_by_id(self, token_id: UUID) -> Optional[RefreshToken]:
        """Obtiene un refresh token por ID"""
        stmt = select(RefreshTokenModel).where(RefreshTokenModel.id == token_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
    async def get_by_token_hash(self, token_hash: str) -> Optional[RefreshToken]:
        """Obtiene un refresh token por hash"""
        stmt = select(RefreshTokenModel).where(RefreshTokenModel.token_hash == token_hash)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
    async def get_by_session_id(self, session_id: str) -> Optional[RefreshToken]:
        """Obtiene un refresh token por session_id"""
        stmt = select(RefreshTokenModel).where(
            RefreshTokenModel.session_id == session_id,
            RefreshTokenModel.revoked_at.is_(None)
        )
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
    async def get_active_by_user_id(self, user_id: UUID) -> List[RefreshToken]:
        """Obtiene todos los refresh tokens activos de un usuario"""
        stmt = select(RefreshTokenModel).where(
            RefreshTokenModel.user_id == user_id,
            RefreshTokenModel.revoked_at.is_(None),
            RefreshTokenModel.expires_at > datetime.now(timezone.utc)
        )
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def revoke_by_token_hash(self, token_hash: str) -> bool:
        """Revoca un refresh token por hash"""
        stmt = update(RefreshTokenModel).where(
            RefreshTokenModel.token_hash == token_hash,
            RefreshTokenModel.revoked_at.is_(None)
        ).values(revoked_at=datetime.now(timezone.utc))
        
        result = await self.session.execute(stmt)
        return result.rowcount > 0
    
    async def revoke_by_session_id(self, session_id: str) -> bool:
        """Revoca un refresh token por session_id"""
        stmt = update(RefreshTokenModel).where(
            RefreshTokenModel.session_id == session_id,
            RefreshTokenModel.revoked_at.is_(None)
        ).values(revoked_at=datetime.now(timezone.utc))
        
        result = await self.session.execute(stmt)
        return result.rowcount > 0
    
    async def revoke_all_by_user_id(self, user_id: UUID) -> int:
        """Revoca todos los refresh tokens de un usuario"""
        stmt = update(RefreshTokenModel).where(
            RefreshTokenModel.user_id == user_id,
            RefreshTokenModel.revoked_at.is_(None)
        ).values(revoked_at=datetime.now(timezone.utc))
        
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def cleanup_expired(self) -> int:
        """Elimina refresh tokens expirados (limpieza de base de datos)"""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)  # Mantener por 7 días después de expirar
        
        stmt = delete(RefreshTokenModel).where(
            RefreshTokenModel.expires_at < cutoff_date
        )
        
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def update(self, refresh_token: RefreshToken) -> RefreshToken:
        """Actualiza un refresh token existente"""
        stmt = update(RefreshTokenModel).where(
            RefreshTokenModel.id == refresh_token.id
        ).values(
            session_id=refresh_token.session_id,
            token_hash=refresh_token.token_hash,
            expires_at=refresh_token.expires_at,
            revoked_at=refresh_token.revoked_at
        )
        
        result = await self.session.execute(stmt)
        if result.rowcount == 0:
            raise NotFoundError(f"RefreshToken con ID {refresh_token.id} no encontrado")
        
        return refresh_token
    
    def _model_to_entity(self, model: RefreshTokenModel) -> RefreshToken:
        """Convierte un modelo SQLAlchemy a entidad de dominio"""
        return RefreshToken(
            id=model.id,
            user_id=model.user_id,
            session_id=model.session_id,
            token_hash=model.token_hash,
            expires_at=model.expires_at,
            created_at=model.created_at,
            revoked_at=model.revoked_at
        )
