"""Modelo SQLAlchemy para RefreshToken"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.infrastructure.db.session import Base


class RefreshTokenModel(Base):
    """Modelo SQLAlchemy para RefreshToken"""
    
    __tablename__ = "refresh_tokens"
    __table_args__ = {'schema': settings.DB_ESQUEMA, 'extend_existing': True}
    
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), 
        primary_key=True, 
        default=uuid4
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(f"{settings.DB_ESQUEMA}.users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    session_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="ID único de sesión"
    )
    token_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
        comment="Hash del refresh token"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Fecha de expiración del token"
    )
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Fecha de revocación del token"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    # Relación con User
    user = relationship("UserModel", back_populates="refresh_tokens")
    
    def __repr__(self) -> str:
        return f"<RefreshTokenModel(id={self.id}, user_id={self.user_id}, session_id='{self.session_id}')>"
    
    @property
    def is_expired(self) -> bool:
        """Verifica si el token ha expirado"""
        return datetime.now(timezone.utc) > self.expires_at
    
    @property
    def is_revoked(self) -> bool:
        """Verifica si el token ha sido revocado"""
        return self.revoked_at is not None
    
    @property
    def is_valid(self) -> bool:
        """Verifica si el token es válido (no expirado ni revocado)"""
        return not self.is_expired and not self.is_revoked
    
    def revoke(self) -> None:
        """Revoca el token"""
        self.revoked_at = datetime.now(timezone.utc)
