"""Entidad de dominio JWKSKey - Pura, sin dependencias de framework"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, Any
from uuid import UUID
import json


class KeyStatus(str, Enum):
    """Estados de las claves JWKS"""
    ACTIVE = "active"
    ROTATING = "rotating"
    RETIRED = "retired"


@dataclass
class JWKSKey:
    """Entidad de dominio para JWKSKey"""
    
    id: UUID
    kid: str
    public_jwk: str
    private_pem_encrypted: str
    status: KeyStatus
    created_at: datetime
    
    def __post_init__(self):
        """Validaciones de dominio"""
        if not self.kid or not self.kid.strip():
            raise ValueError("kid es requerido")
        
        if not self.public_jwk or not self.public_jwk.strip():
            raise ValueError("public_jwk es requerido")
        
        if not self.private_pem_encrypted or not self.private_pem_encrypted.strip():
            raise ValueError("private_pem_encrypted es requerido")
        
        # Validar que public_jwk sea JSON válido
        try:
            json.loads(self.public_jwk)
        except json.JSONDecodeError:
            raise ValueError("public_jwk debe ser JSON válido")
    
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
    
    @property
    def public_jwk_dict(self) -> Dict[str, Any]:
        """Retorna el JWK público como diccionario"""
        return json.loads(self.public_jwk)
    
    def activate(self) -> None:
        """Activa la clave"""
        if self.is_retired:
            raise ValueError("No se puede activar una clave retirada")
        self.status = KeyStatus.ACTIVE
    
    def start_rotation(self) -> None:
        """Inicia el proceso de rotación"""
        if self.is_retired:
            raise ValueError("No se puede rotar una clave retirada")
        self.status = KeyStatus.ROTATING
    
    def retire(self) -> None:
        """Retira la clave"""
        self.status = KeyStatus.RETIRED
    
    def can_sign_tokens(self) -> bool:
        """Verifica si la clave puede firmar tokens"""
        return self.is_active
    
    def can_verify_tokens(self) -> bool:
        """Verifica si la clave puede verificar tokens"""
        # Las claves activas y en rotación pueden verificar tokens
        return self.is_active or self.is_rotating
