"""Dependencias para la capa API"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.users import (
    AssignRoleCommand,
    AuditServicePort,
    CreateUserCommand,
    DeactivateUserCommand,
    EmailServicePort,
    GetUserByEmailQuery,
    GetUserQuery,
    ListUsersQuery,
    SearchUsersQuery,
    UpdateUserCommand,
    UserRepositoryPort,
)
from app.infrastructure.db import SQLAlchemyUserRepository, get_db
from app.infrastructure.external import MockAuditGateway, MockEmailGateway


# Repositorios
def get_user_repository(
    session: AsyncSession = Depends(get_db),
) -> UserRepositoryPort:
    """Dependency para obtener repositorio de usuarios"""
    return SQLAlchemyUserRepository(session)


# Servicios externos
def get_email_service() -> EmailServicePort:
    """Dependency para obtener servicio de email"""
    # En producción, usar EmailGateway con configuración real
    return MockEmailGateway()


def get_audit_service() -> AuditServicePort:
    """Dependency para obtener servicio de auditoría"""
    # En producción, usar AuditGateway con configuración real
    return MockAuditGateway()


# Comandos (casos de uso de escritura)
def get_create_user_command(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
    email_service: EmailServicePort = Depends(get_email_service),
    audit_service: AuditServicePort = Depends(get_audit_service),
) -> CreateUserCommand:
    """Dependency para obtener comando de crear usuario"""
    return CreateUserCommand(user_repository, email_service, audit_service)


def get_update_user_command(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
    audit_service: AuditServicePort = Depends(get_audit_service),
) -> UpdateUserCommand:
    """Dependency para obtener comando de actualizar usuario"""
    return UpdateUserCommand(user_repository, audit_service)


def get_assign_role_command(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
    audit_service: AuditServicePort = Depends(get_audit_service),
) -> AssignRoleCommand:
    """Dependency para obtener comando de asignar rol"""
    return AssignRoleCommand(user_repository, audit_service)


def get_deactivate_user_command(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
    email_service: EmailServicePort = Depends(get_email_service),
    audit_service: AuditServicePort = Depends(get_audit_service),
) -> DeactivateUserCommand:
    """Dependency para obtener comando de desactivar usuario"""
    return DeactivateUserCommand(user_repository, email_service, audit_service)


# Queries (casos de uso de lectura)
def get_user_query(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
) -> GetUserQuery:
    """Dependency para obtener query de usuario"""
    return GetUserQuery(user_repository)


def get_user_by_email_query(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
) -> GetUserByEmailQuery:
    """Dependency para obtener query de usuario por email"""
    return GetUserByEmailQuery(user_repository)


def get_list_users_query(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
) -> ListUsersQuery:
    """Dependency para obtener query de lista de usuarios"""
    return ListUsersQuery(user_repository)


def get_search_users_query(
    user_repository: UserRepositoryPort = Depends(get_user_repository),
) -> SearchUsersQuery:
    """Dependency para obtener query de búsqueda de usuarios"""
    return SearchUsersQuery(user_repository)
