"""Repositorio para RefreshToken utilizando SQL crudo"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.domain.users.entities import RefreshToken


class RefreshTokenRepository:
    """Repositorio para operaciones de RefreshToken usando SQL crudo"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.schema = settings.DB_ESQUEMA
    
    async def create(self, refresh_token: RefreshToken) -> RefreshToken:
        """Crea un nuevo refresh token"""
        query = text(
            f"""
            INSERT INTO {self.schema}.refresh_tokens (
                id, user_id, session_id, token_hash,
                expires_at, created_at, revoked_at
            )
            VALUES (
                :id, :user_id, :session_id, :token_hash,
                :expires_at, :created_at, :revoked_at
            )
            RETURNING
                id, user_id, session_id, token_hash,
                expires_at, created_at, revoked_at
            """
        )

        params = {
            "id": refresh_token.id,
            "user_id": refresh_token.user_id,
            "session_id": refresh_token.session_id,
            "token_hash": refresh_token.token_hash,
            "expires_at": refresh_token.expires_at,
            "created_at": refresh_token.created_at,
            "revoked_at": refresh_token.revoked_at,
        }

        result = await self.session.execute(query, params)
        row = result.mappings().one()
        return self._row_to_entity(row)
    
    async def get_by_id(self, token_id: UUID) -> Optional[RefreshToken]:
        """Obtiene un refresh token por ID"""
        query = text(
            f"""
            SELECT id, user_id, session_id, token_hash,
                   expires_at, created_at, revoked_at
            FROM {self.schema}.refresh_tokens
            WHERE id = :token_id
            """
        )

        result = await self.session.execute(query, {"token_id": token_id})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_by_token_hash(self, token_hash: str) -> Optional[RefreshToken]:
        """Obtiene un refresh token por hash"""
        query = text(
            f"""
            SELECT id, user_id, session_id, token_hash,
                   expires_at, created_at, revoked_at
            FROM {self.schema}.refresh_tokens
            WHERE token_hash = :token_hash
            """
        )

        result = await self.session.execute(query, {"token_hash": token_hash})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_by_session_id(self, session_id: str) -> Optional[RefreshToken]:
        """Obtiene un refresh token por session_id"""
        query = text(
            f"""
            SELECT id, user_id, session_id, token_hash,
                   expires_at, created_at, revoked_at
            FROM {self.schema}.refresh_tokens
            WHERE session_id = :session_id
              AND revoked_at IS NULL
            """
        )

        result = await self.session.execute(query, {"session_id": session_id})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_active_by_user_id(self, user_id: UUID) -> List[RefreshToken]:
        """Obtiene todos los refresh tokens activos de un usuario"""
        query = text(
            f"""
            SELECT id, user_id, session_id, token_hash,
                   expires_at, created_at, revoked_at
            FROM {self.schema}.refresh_tokens
            WHERE user_id = :user_id
              AND revoked_at IS NULL
              AND expires_at > :now
            """
        )

        params = {"user_id": user_id, "now": datetime.now(timezone.utc)}
        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def revoke_by_token_hash(self, token_hash: str) -> bool:
        """Revoca un refresh token por hash"""
        query = text(
            f"""
            UPDATE {self.schema}.refresh_tokens
            SET revoked_at = :revoked_at
            WHERE token_hash = :token_hash
              AND revoked_at IS NULL
            """
        )

        params = {
            "token_hash": token_hash,
            "revoked_at": datetime.now(timezone.utc),
        }

        result = await self.session.execute(query, params)
        return result.rowcount > 0
    
    async def revoke_by_session_id(self, session_id: str) -> bool:
        """Revoca un refresh token por session_id"""
        query = text(
            f"""
            UPDATE {self.schema}.refresh_tokens
            SET revoked_at = :revoked_at
            WHERE session_id = :session_id
              AND revoked_at IS NULL
            """
        )

        params = {
            "session_id": session_id,
            "revoked_at": datetime.now(timezone.utc),
        }

        result = await self.session.execute(query, params)
        return result.rowcount > 0
    
    async def revoke_all_by_user_id(self, user_id: UUID) -> int:
        """Revoca todos los refresh tokens de un usuario"""
        query = text(
            f"""
            UPDATE {self.schema}.refresh_tokens
            SET revoked_at = :revoked_at
            WHERE user_id = :user_id
              AND revoked_at IS NULL
            """
        )

        params = {
            "user_id": user_id,
            "revoked_at": datetime.now(timezone.utc),
        }

        result = await self.session.execute(query, params)
        return result.rowcount
    
    async def cleanup_expired(self) -> int:
        """Elimina refresh tokens expirados (limpieza de base de datos)"""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)  # Mantener por 7 días después de expirar
        
        query = text(
            f"""
            DELETE FROM {self.schema}.refresh_tokens
            WHERE expires_at < :cutoff_date
            """
        )

        result = await self.session.execute(query, {"cutoff_date": cutoff_date})
        return result.rowcount
    
    async def update(self, refresh_token: RefreshToken) -> RefreshToken:
        """Actualiza un refresh token existente"""
        query = text(
            f"""
            UPDATE {self.schema}.refresh_tokens
            SET
                session_id = :session_id,
                token_hash = :token_hash,
                expires_at = :expires_at,
                revoked_at = :revoked_at
            WHERE id = :id
            """
        )

        params = {
            "id": refresh_token.id,
            "session_id": refresh_token.session_id,
            "token_hash": refresh_token.token_hash,
            "expires_at": refresh_token.expires_at,
            "revoked_at": refresh_token.revoked_at,
        }

        result = await self.session.execute(query, params)
        if result.rowcount == 0:
            raise NotFoundError(f"RefreshToken con ID {refresh_token.id} no encontrado")
        
        return refresh_token
    
    def _row_to_entity(self, row) -> RefreshToken:
        """Convierte un registro SQL a entidad de dominio"""
        return RefreshToken(
            id=row["id"],
            user_id=row["user_id"],
            session_id=row["session_id"],
            token_hash=row["token_hash"],
            expires_at=row["expires_at"],
            created_at=row["created_at"],
            revoked_at=row["revoked_at"],
        )
