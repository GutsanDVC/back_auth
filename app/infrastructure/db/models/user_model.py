"""Modelo SQLAlchemy para User"""

from datetime import datetime, timezone
from typing import List
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.infrastructure.db.session import Base


class UserModel(Base):
    """Modelo SQLAlchemy para User"""
    
    __tablename__ = "users"
    __table_args__ = {'schema': settings.DB_ESQUEMA, 'extend_existing': True}
    
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), 
        primary_key=True, 
        default=uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255), 
        unique=True, 
        index=True, 
        nullable=False
    )
    first_name: Mapped[str] = mapped_column(
        String(100), 
        nullable=False
    )
    last_name: Mapped[str] = mapped_column(
        String(100), 
        nullable=False
    )
    picture: Mapped[str] = mapped_column(
        String(500), 
        nullable=True,
        comment="URL de imagen de perfil de Google"
    )
    domain: Mapped[str] = mapped_column(
        String(100), 
        nullable=False,
        index=True,
        comment="Dominio corporativo del email"
    )
    roles: Mapped[str] = mapped_column(
        Text, 
        nullable=False,
        comment="JSON array de roles"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, 
        default=True, 
        nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.now(timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        nullable=True
    )
    last_login: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        nullable=True
    )
    
    # Relaciones
    refresh_tokens = relationship("RefreshTokenModel", back_populates="user", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLogModel", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<UserModel(id={self.id}, email='{self.email}')>"
