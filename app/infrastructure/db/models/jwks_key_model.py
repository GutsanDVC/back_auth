"""Modelo SQLAlchemy para JWKSKey"""

from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SQLEnum, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.infrastructure.db.session import Base


class KeyStatus(str, Enum):
    """Estados de las claves JWKS"""
    ACTIVE = "active"
    ROTATING = "rotating"
    RETIRED = "retired"


class JWKSKeyModel(Base):
    """Modelo SQLAlchemy para JWKSKey"""
    
    __tablename__ = "jwks_keys"
    __table_args__ = {'schema': settings.DB_ESQUEMA, 'extend_existing': True}
    
    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), 
        primary_key=True, 
        default=uuid4
    )
    kid: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
        comment="Key ID único para identificar la clave"
    )
    public_jwk: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Clave pública en formato JWK JSON"
    )
    private_pem_encrypted: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Clave privada encriptada en formato PEM"
    )
    status: Mapped[KeyStatus] = mapped_column(
        SQLEnum(KeyStatus),
        nullable=False,
        default=KeyStatus.ACTIVE,
        index=True,
        comment="Estado de la clave"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    def __repr__(self) -> str:
        return f"<JWKSKeyModel(id={self.id}, kid='{self.kid}', status='{self.status}')>"
    
    @property
    def is_active(self) -> bool:
        """Verifica si la clave está activa"""
        return self.status == KeyStatus.ACTIVE
    
    @property
    def is_rotating(self) -> bool:
        """Verifica si la clave está en rotación"""
        return self.status == KeyStatus.ROTATING
    
    @property
    def is_retired(self) -> bool:
        """Verifica si la clave está retirada"""
        return self.status == KeyStatus.RETIRED
    
    def activate(self) -> None:
        """Activa la clave"""
        self.status = KeyStatus.ACTIVE
    
    def start_rotation(self) -> None:
        """Inicia el proceso de rotación"""
        self.status = KeyStatus.ROTATING
    
    def retire(self) -> None:
        """Retira la clave"""
        self.status = KeyStatus.RETIRED
