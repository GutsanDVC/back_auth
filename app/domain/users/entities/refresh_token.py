"""Entidad de dominio RefreshToken - Pura, sin dependencias de framework"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID


@dataclass
class RefreshToken:
    """Entidad de dominio para RefreshToken"""
    
    id: UUID
    user_id: UUID
    session_id: str
    token_hash: str
    expires_at: datetime
    created_at: datetime
    revoked_at: Optional[datetime] = None
    
    def __post_init__(self):
        """Validaciones de dominio"""
        if not self.user_id:
            raise ValueError("user_id es requerido")
        
        if not self.session_id or not self.session_id.strip():
            raise ValueError("session_id es requerido")
        
        if not self.token_hash or not self.token_hash.strip():
            raise ValueError("token_hash es requerido")
        
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at debe ser posterior a created_at")
    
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
    
    @property
    def remaining_time(self) -> timedelta:
        """Tiempo restante antes de la expiración"""
        if self.is_expired:
            return timedelta(0)
        return self.expires_at - datetime.now(timezone.utc)
    
    def revoke(self) -> None:
        """Revoca el token"""
        if self.is_revoked:
            raise ValueError("Token ya está revocado")
        self.revoked_at = datetime.now(timezone.utc)
    
    def extend_expiration(self, additional_time: timedelta) -> None:
        """Extiende la fecha de expiración del token"""
        if self.is_revoked:
            raise ValueError("No se puede extender un token revocado")
        self.expires_at += additional_time
