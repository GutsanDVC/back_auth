"""Modelo SQLAlchemy para AuditLog"""

from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SQLEnum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.infrastructure.db.session import Base


class AuditAction(str, Enum):
    """Acciones de auditoría"""
    LOGIN = "login"
    REFRESH = "refresh"
    LOGOUT = "logout"
    REVOKE = "revoke"
    TOKEN_EXCHANGE = "token_exchange"
    INTROSPECT = "introspect"


class AuditLogModel(Base):
    """Modelo SQLAlchemy para AuditLog"""
    
    __tablename__ = "audit_logs"
    __table_args__ = {'schema': settings.DB_ESQUEMA, 'extend_existing': True}
    
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), 
        primary_key=True, 
        default=uuid4
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(f"{settings.DB_ESQUEMA}.users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="ID del usuario (puede ser NULL para acciones anónimas)"
    )
    action: Mapped[AuditAction] = mapped_column(
        SQLEnum(AuditAction),
        nullable=False,
        index=True,
        comment="Acción realizada"
    )
    ip: Mapped[str] = mapped_column(
        String(45),
        nullable=True,
        comment="Dirección IP del cliente (IPv4/IPv6)"
    )
    user_agent: Mapped[str] = mapped_column(
        String(500),
        nullable=True,
        comment="User Agent del cliente"
    )
    meta: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        comment="Metadatos adicionales en formato JSON"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    
    # Relación con User
    user = relationship("UserModel", back_populates="audit_logs")
    
    def __repr__(self) -> str:
        return f"<AuditLogModel(id={self.id}, user_id={self.user_id}, action='{self.action}', ip='{self.ip}')>"
