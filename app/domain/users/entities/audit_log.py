"""Entidad de dominio AuditLog - Pura, sin dependencias de framework"""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, Any, Optional
from uuid import UUID
import json


class AuditAction(str, Enum):
    """Acciones de auditoría"""
    LOGIN = "login"
    REFRESH = "refresh"
    LOGOUT = "logout"
    REVOKE = "revoke"
    TOKEN_EXCHANGE = "token_exchange"
    INTROSPECT = "introspect"


@dataclass
class AuditLog:
    """Entidad de dominio para AuditLog"""
    
    id: UUID
    user_id: Optional[UUID]
    action: AuditAction
    ip: Optional[str]
    user_agent: Optional[str]
    meta: Optional[str]
    created_at: datetime
    
    def __post_init__(self):
        """Validaciones de dominio"""
        if not isinstance(self.action, AuditAction):
            raise ValueError("action debe ser un AuditAction válido")
        
        # Validar que meta sea JSON válido si está presente
        if self.meta:
            try:
                json.loads(self.meta)
            except json.JSONDecodeError:
                raise ValueError("meta debe ser JSON válido")
        
        # Validar formato de IP si está presente
        if self.ip and not self._is_valid_ip(self.ip):
            raise ValueError("Formato de IP inválido")
    
    @property
    def meta_dict(self) -> Optional[Dict[str, Any]]:
        """Retorna los metadatos como diccionario"""
        if not self.meta:
            return None
        return json.loads(self.meta)
    
    @property
    def is_anonymous(self) -> bool:
        """Verifica si es una acción anónima (sin user_id)"""
        return self.user_id is None
    
    def add_metadata(self, key: str, value: Any) -> None:
        """Agrega metadatos al log"""
        current_meta = self.meta_dict or {}
        current_meta[key] = value
        self.meta = json.dumps(current_meta, ensure_ascii=False)
    
    def get_metadata(self, key: str, default: Any = None) -> Any:
        """Obtiene un valor específico de los metadatos"""
        meta_dict = self.meta_dict
        if not meta_dict:
            return default
        return meta_dict.get(key, default)
    
    @staticmethod
    def _is_valid_ip(ip: str) -> bool:
        """Valida formato básico de IP (IPv4 o IPv6)"""
        import ipaddress
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False
    
    @classmethod
    def create_login_log(
        cls,
        log_id: UUID,
        user_id: UUID,
        ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        session_id: Optional[str] = None,
        provider: str = "google"
    ) -> "AuditLog":
        """Factory method para crear log de login"""
        meta = {
            "provider": provider,
            "session_id": session_id
        } if session_id else {"provider": provider}
        
        return cls(
            id=log_id,
            user_id=user_id,
            action=AuditAction.LOGIN,
            ip=ip,
            user_agent=user_agent,
            meta=json.dumps(meta, ensure_ascii=False),
            created_at=datetime.now(timezone.utc)
        )
    
    @classmethod
    def create_logout_log(
        cls,
        log_id: UUID,
        user_id: UUID,
        ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> "AuditLog":
        """Factory method para crear log de logout"""
        meta = {"session_id": session_id} if session_id else {}
        
        return cls(
            id=log_id,
            user_id=user_id,
            action=AuditAction.LOGOUT,
            ip=ip,
            user_agent=user_agent,
            meta=json.dumps(meta, ensure_ascii=False) if meta else None,
            created_at=datetime.now(timezone.utc)
        )
