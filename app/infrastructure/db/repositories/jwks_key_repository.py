"""Repositorio para JWKSKey utilizando SQL crudo"""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.domain.users.entities import JWKSKey, KeyStatus


class JWKSKeyRepository:
    """Repositorio para operaciones de JWKSKey usando SQL crudo"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.schema = settings.DB_ESQUEMA
    
    async def create(self, jwks_key: JWKSKey) -> JWKSKey:
        """Crea una nueva clave JWKS"""
        query = text(
            f"""
            INSERT INTO {self.schema}.jwks_keys (
                id, kid, public_jwk, private_pem_encrypted, status, created_at
            )
            VALUES (
                :id, :kid, :public_jwk, :private_pem_encrypted, :status, :created_at
            )
            RETURNING id, kid, public_jwk, private_pem_encrypted, status, created_at
            """
        )

        params = {
            "id": jwks_key.id,
            "kid": jwks_key.kid,
            "public_jwk": jwks_key.public_jwk,
            "private_pem_encrypted": jwks_key.private_pem_encrypted,
            "status": jwks_key.status.name,
            "created_at": jwks_key.created_at,
        }

        result = await self.session.execute(query, params)
        row = result.mappings().one()
        return self._row_to_entity(row)
    
    async def get_by_id(self, key_id: UUID) -> Optional[JWKSKey]:
        """Obtiene una clave JWKS por ID"""
        query = text(
            f"""
            SELECT id, kid, public_jwk, private_pem_encrypted, status, created_at
            FROM {self.schema}.jwks_keys
            WHERE id = :key_id
            """
        )

        result = await self.session.execute(query, {"key_id": key_id})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_by_kid(self, kid: str) -> Optional[JWKSKey]:
        """Obtiene una clave JWKS por kid"""
        query = text(
            f"""
            SELECT id, kid, public_jwk, private_pem_encrypted, status, created_at
            FROM {self.schema}.jwks_keys
            WHERE kid = :kid
            """
        )

        result = await self.session.execute(query, {"kid": kid})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_active_keys(self) -> List[JWKSKey]:
        """Obtiene todas las claves activas"""
        query = text(
            f"""
            SELECT id, kid, public_jwk, private_pem_encrypted, status, created_at
            FROM {self.schema}.jwks_keys
            WHERE status = :status
            ORDER BY created_at DESC
            """
        )

        result = await self.session.execute(query, {"status": KeyStatus.ACTIVE.name})
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def get_verification_keys(self) -> List[JWKSKey]:
        """Obtiene todas las claves que pueden verificar tokens (activas y en rotación)"""
        query = text(
            f"""
            SELECT id, kid, public_jwk, private_pem_encrypted, status, created_at
            FROM {self.schema}.jwks_keys
            WHERE status IN (:active, :rotating)
            ORDER BY created_at DESC
            """
        )

        params = {
            "active": KeyStatus.ACTIVE.name,
            "rotating": KeyStatus.ROTATING.name,
        }

        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def get_current_signing_key(self) -> Optional[JWKSKey]:
        """Obtiene la clave activa más reciente para firmar tokens"""
        query = text(
            f"""
            SELECT id, kid, public_jwk, private_pem_encrypted, status, created_at
            FROM {self.schema}.jwks_keys
            WHERE status = :status
            ORDER BY created_at DESC
            LIMIT 1
            """
        )

        result = await self.session.execute(query, {"status": KeyStatus.ACTIVE.name})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def update_status(self, key_id: UUID, status: KeyStatus) -> JWKSKey:
        """Actualiza el estado de una clave"""
        query = text(
            f"""
            UPDATE {self.schema}.jwks_keys
            SET status = :status
            WHERE id = :key_id
            """
        )

        params = {
            "status": status.name,
            "key_id": key_id,
        }

        result = await self.session.execute(query, params)
        if result.rowcount == 0:
            raise NotFoundError(f"JWKSKey con ID {key_id} no encontrada")
        
        updated_key = await self.get_by_id(key_id)
        if not updated_key:
            raise NotFoundError(f"JWKSKey con ID {key_id} no encontrada después de actualizar")
        
        return updated_key
    
    async def retire_old_keys(self, exclude_kid: str) -> int:
        """Retira todas las claves activas excepto la especificada"""
        query = text(
            f"""
            UPDATE {self.schema}.jwks_keys
            SET status = :retired
            WHERE status = :active
              AND kid != :exclude_kid
            """
        )

        params = {
            "retired": KeyStatus.RETIRED.name,
            "active": KeyStatus.ACTIVE.name,
            "exclude_kid": exclude_kid,
        }

        result = await self.session.execute(query, params)
        return result.rowcount
    
    async def start_key_rotation(self, current_kid: str) -> int:
        """Inicia el proceso de rotación para una clave específica"""
        query = text(
            f"""
            UPDATE {self.schema}.jwks_keys
            SET status = :rotating
            WHERE kid = :current_kid
              AND status = :active
            """
        )

        params = {
            "rotating": KeyStatus.ROTATING.name,
            "current_kid": current_kid,
            "active": KeyStatus.ACTIVE.name,
        }

        result = await self.session.execute(query, params)
        return result.rowcount
    
    async def get_all_keys(self) -> List[JWKSKey]:
        """Obtiene todas las claves (para administración)"""
        query = text(
            f"""
            SELECT id, kid, public_jwk, private_pem_encrypted, status, created_at
            FROM {self.schema}.jwks_keys
            ORDER BY created_at DESC
            """
        )

        result = await self.session.execute(query)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def delete(self, key_id: UUID) -> bool:
        """Elimina una clave (solo para claves retiradas)"""
        # Primero verificar que la clave esté retirada
        key = await self.get_by_id(key_id)
        if not key or key.status != KeyStatus.RETIRED:
            return False
        
        query = text(
            f"""
            DELETE FROM {self.schema}.jwks_keys
            WHERE id = :key_id
            """
        )

        result = await self.session.execute(query, {"key_id": key_id})
        return result.rowcount > 0
    
    def _row_to_entity(self, row) -> JWKSKey:
        """Convierte un registro SQL a entidad de dominio"""
        raw_status = row["status"]
        if raw_status in KeyStatus.__members__:
            status = KeyStatus[raw_status]
        else:
            status = KeyStatus(raw_status.lower()) if isinstance(raw_status, str) else KeyStatus(raw_status)

        return JWKSKey(
            id=row["id"],
            kid=row["kid"],
            public_jwk=row["public_jwk"],
            private_pem_encrypted=row["private_pem_encrypted"],
            status=status,
            created_at=row["created_at"],
        )
