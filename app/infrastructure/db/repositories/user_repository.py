"""Repositorio de usuarios utilizando consultas SQL crudas"""

import json
from typing import List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.users.ports import UserRepositoryPort
from app.core.config import settings
from app.core.security import Role
from app.domain.users.entities import User


class SQLAlchemyUserRepository(UserRepositoryPort):
    """Repositorio basado en SQL crudo para usuarios"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.schema = settings.DB_ESQUEMA
    
    async def create(self, user: User) -> User:
        """Crea un nuevo usuario"""
        query = text(
            f"""
            INSERT INTO {self.schema}.users (
                id, email, first_name, last_name, picture, domain, roles,
                is_active, created_at, updated_at, last_login
            )
            VALUES (
                :id, :email, :first_name, :last_name, :picture, :domain, :roles,
                :is_active, :created_at, :updated_at, :last_login
            )
            RETURNING
                id, email, first_name, last_name, picture, domain, roles,
                is_active, created_at, updated_at, last_login
            """
        )

        params = {
            "id": user.id,
            "email": user.email.lower(),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "picture": user.picture,
            "domain": user.domain,
            "roles": json.dumps([role.value for role in user.roles]),
            "is_active": user.is_active,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
            "last_login": user.last_login,
        }

        result = await self.session.execute(query, params)
        row = result.mappings().one()
        return self._row_to_entity(row)
    
    async def get_by_id(self, user_id: UUID) -> Optional[User]:
        """Obtiene un usuario por ID"""
        query = text(
            f"""
            SELECT id, email, first_name, last_name, picture, domain, roles,
                   is_active, created_at, updated_at, last_login
            FROM {self.schema}.users
            WHERE id = :user_id
            """
        )

        result = await self.session.execute(query, {"user_id": user_id})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_by_email(self, email: str) -> Optional[User]:
        """Obtiene un usuario por email"""
        query = text(
            f"""
            SELECT id, email, first_name, last_name, picture, domain, roles,
                   is_active, created_at, updated_at, last_login
            FROM {self.schema}.users
            WHERE email = :email
            """
        )

        result = await self.session.execute(query, {"email": email.lower()})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def update(self, user: User) -> User:
        """Actualiza un usuario"""
        query = text(
            f"""
            UPDATE {self.schema}.users
            SET
                email = :email,
                first_name = :first_name,
                last_name = :last_name,
                picture = :picture,
                domain = :domain,
                roles = :roles,
                is_active = :is_active,
                updated_at = :updated_at,
                last_login = :last_login
            WHERE id = :id
            RETURNING
                id, email, first_name, last_name, picture, domain, roles,
                is_active, created_at, updated_at, last_login
            """
        )

        params = {
            "id": user.id,
            "email": user.email.lower(),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "picture": user.picture,
            "domain": user.domain,
            "roles": json.dumps([role.value for role in user.roles]),
            "is_active": user.is_active,
            "updated_at": user.updated_at,
            "last_login": user.last_login,
        }

        result = await self.session.execute(query, params)
        row = result.mappings().one()
        return self._row_to_entity(row)
    
    async def delete(self, user_id: UUID) -> bool:
        """Elimina un usuario (soft delete - marca como inactivo)"""
        query = text(
            f"""
            UPDATE {self.schema}.users
            SET is_active = FALSE
            WHERE id = :user_id AND is_active = TRUE
            """
        )

        result = await self.session.execute(query, {"user_id": user_id})
        return result.rowcount > 0
    
    async def list_users(
        self,
        skip: int = 0,
        limit: int = 10,
        email: Optional[str] = None,
        is_active: Optional[bool] = None
    ) -> List[User]:
        """Lista usuarios con filtros opcionales"""
        conditions = []
        params = {"skip": skip, "limit": limit}

        if email:
            conditions.append("email ILIKE :email")
            params["email"] = f"%{email}%"
        if is_active is not None:
            conditions.append("is_active = :is_active")
            params["is_active"] = is_active

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = text(
            f"""
            SELECT id, email, first_name, last_name, picture, domain, roles,
                   is_active, created_at, updated_at, last_login
            FROM {self.schema}.users
            {where_clause}
            ORDER BY created_at DESC
            OFFSET :skip
            LIMIT :limit
            """
        )

        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def count_users(
        self,
        email: Optional[str] = None,
        is_active: Optional[bool] = None
    ) -> int:
        """Cuenta usuarios con filtros opcionales"""
        conditions = []
        params = {}

        if email:
            conditions.append("email ILIKE :email")
            params["email"] = f"%{email}%"
        if is_active is not None:
            conditions.append("is_active = :is_active")
            params["is_active"] = is_active

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = text(
            f"""
            SELECT COUNT(id) AS total
            FROM {self.schema}.users
            {where_clause}
            """
        )

        result = await self.session.execute(query, params)
        return result.scalar_one()
    
    async def exists_by_email(self, email: str) -> bool:
        """Verifica si existe un usuario con el email dado"""
        query = text(
            f"""
            SELECT COUNT(id) AS total
            FROM {self.schema}.users
            WHERE email = :email
            """
        )

        result = await self.session.execute(query, {"email": email.lower()})
        return result.scalar_one() > 0
    
    def _row_to_entity(self, row) -> User:
        """Convierte un registro SQL a entidad de dominio"""
        roles_data = json.loads(row["roles"])
        roles = [Role(role) for role in roles_data]

        return User(
            id=row["id"],
            email=row["email"],
            first_name=row["first_name"],
            last_name=row["last_name"],
            picture=row["picture"],
            domain=row["domain"],
            roles=roles,
            is_active=row["is_active"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            last_login=row["last_login"],
        )
