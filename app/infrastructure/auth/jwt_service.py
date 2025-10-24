"""Servicio para manejo de JWT RS256 y JWKS"""

import json
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, List
from uuid import uuid4

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jose import jwt, jwk
from jose.exceptions import JWTError

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ValidationError
from app.domain.users.entities import JWKSKey, KeyStatus


class JWTService:
    """Servicio para manejo de JWT RS256 y claves JWKS"""
    
    def __init__(self):
        self.issuer = settings.JWT_ISSUER
        self.audience = settings.JWT_AUDIENCE
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.algorithm = "RS256"
    
    def generate_key_pair(self, kid: Optional[str] = None) -> JWKSKey:
        """
        Genera un nuevo par de claves RSA para firmar JWT
        
        Args:
            kid: Key ID opcional, si no se proporciona se genera uno
            
        Returns:
            JWKSKey con el par de claves generado
        """
        if not kid:
            kid = f"key-{datetime.now(timezone.utc).strftime('%Y-%m-%d')}-{uuid4().hex[:8]}"
        
        # Generar par de claves RSA
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        
        public_key = private_key.public_key()
        
        # Serializar clave privada (encriptada)
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.BestAvailableEncryption(
                settings.JWT_PRIVATE_KEY_PASSWORD.encode()
            )
        )
        
        # Crear JWK público
        public_jwk = jwk.RSAKey(
            key=public_key,
            algorithm=self.algorithm
        ).to_dict()
        
        # Agregar kid al JWK
        public_jwk['kid'] = kid
        public_jwk['use'] = 'sig'
        public_jwk['alg'] = self.algorithm
        
        return JWKSKey(
            id=uuid4(),
            kid=kid,
            public_jwk=json.dumps(public_jwk),
            private_pem_encrypted=private_pem.decode(),
            status=KeyStatus.ACTIVE,
            created_at=datetime.now(timezone.utc)
        )
    
    def load_private_key(self, jwks_key: JWKSKey):
        """
        Carga una clave privada desde una entidad JWKSKey
        
        Args:
            jwks_key: Entidad con la clave encriptada
            
        Returns:
            Clave privada deserializada
        """
        try:
            return serialization.load_pem_private_key(
                jwks_key.private_pem_encrypted.encode(),
                password=settings.JWT_PRIVATE_KEY_PASSWORD.encode()
            )
        except Exception as e:
            raise ValidationError(f"Error cargando clave privada: {str(e)}")
    
    def create_access_token(
        self,
        user_id: str,
        email: str,
        session_id: str,
        jwks_key: JWKSKey,
        additional_claims: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Crea un Access Token JWT RS256
        
        Args:
            user_id: ID del usuario
            email: Email del usuario
            session_id: ID de la sesión
            jwks_key: Clave para firmar el token
            additional_claims: Claims adicionales opcionales
            
        Returns:
            JWT firmado
        """
        if not jwks_key.can_sign_tokens():
            raise ValidationError("La clave no puede firmar tokens")
        
        now = datetime.now(timezone.utc)
        expire = now + timedelta(minutes=self.access_token_expire_minutes)
        
        # Claims básicos según el instructivo
        claims = {
            "iss": self.issuer,
            "sub": user_id,
            "email": email,
            "email_verified": True,
            "aud": self.audience,
            "sid": session_id,
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "jti": str(uuid4())
        }
        
        # Agregar claims adicionales si se proporcionan
        if additional_claims:
            claims.update(additional_claims)
        
        # Cargar clave privada
        private_key = self.load_private_key(jwks_key)
        
        # Crear header con kid
        headers = {
            "alg": self.algorithm,
            "typ": "JWT",
            "kid": jwks_key.kid
        }
        
        try:
            return jwt.encode(
                claims,
                private_key,
                algorithm=self.algorithm,
                headers=headers
            )
        except JWTError as e:
            raise ValidationError(f"Error creando JWT: {str(e)}")
    
    def verify_token(self, token: str, jwks_keys: List[JWKSKey]) -> Dict[str, Any]:
        """
        Verifica un JWT usando las claves JWKS disponibles
        
        Args:
            token: JWT a verificar
            jwks_keys: Lista de claves JWKS para verificación
            
        Returns:
            Claims del token verificado
        """
        try:
            # Obtener header sin verificar para extraer kid
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get('kid')
            
            if not kid:
                raise AuthenticationError("Token sin kid en header")
            
            # Buscar la clave correspondiente
            jwks_key = None
            for key in jwks_keys:
                if key.kid == kid and key.can_verify_tokens():
                    jwks_key = key
                    break
            
            if not jwks_key:
                raise AuthenticationError(f"Clave no encontrada o inválida para kid: {kid}")
            
            # Cargar clave pública desde JWK
            public_jwk_dict = jwks_key.public_jwk_dict
            public_key = jwk.RSAKey(public_jwk_dict).key
            
            # Verificar token
            claims = jwt.decode(
                token,
                public_key,
                algorithms=[self.algorithm],
                audience=self.audience,
                issuer=self.issuer
            )
            
            return claims
            
        except JWTError as e:
            raise AuthenticationError(f"Token inválido: {str(e)}")
        except Exception as e:
            raise AuthenticationError(f"Error verificando token: {str(e)}")
    
    def create_refresh_token_hash(self, user_id: str, session_id: str) -> str:
        """
        Crea un hash para el refresh token
        
        Args:
            user_id: ID del usuario
            session_id: ID de la sesión
            
        Returns:
            Hash del refresh token
        """
        # Crear un token opaco usando información del usuario y timestamp
        token_data = f"{user_id}:{session_id}:{datetime.now(timezone.utc).isoformat()}:{uuid4().hex}"
        
        # Crear hash SHA256
        return hashlib.sha256(
            token_data.encode() + settings.SECRET_KEY.encode()
        ).hexdigest()
    
    def generate_jwks_response(self, active_keys: List[JWKSKey]) -> Dict[str, Any]:
        """
        Genera la respuesta JWKS con las claves públicas activas
        
        Args:
            active_keys: Lista de claves activas
            
        Returns:
            Diccionario con formato JWKS
        """
        keys = []
        
        for jwks_key in active_keys:
            if jwks_key.can_verify_tokens():
                keys.append(jwks_key.public_jwk_dict)
        
        return {"keys": keys}
    
    def create_token_exchange(
        self,
        original_token: str,
        target_audience: str,
        jwks_keys: List[JWKSKey],
        signing_key: JWKSKey
    ) -> str:
        """
        Crea un nuevo token con audiencia específica (Token Exchange)
        
        Args:
            original_token: Token original a intercambiar
            target_audience: Nueva audiencia para el token
            jwks_keys: Claves para verificar el token original
            signing_key: Clave para firmar el nuevo token
            
        Returns:
            Nuevo JWT con audiencia específica
        """
        # Verificar token original
        original_claims = self.verify_token(original_token, jwks_keys)
        
        # Crear nuevo token con audiencia específica
        new_claims = original_claims.copy()
        new_claims['aud'] = [target_audience]
        new_claims['jti'] = str(uuid4())  # Nuevo ID de token
        new_claims['iat'] = int(datetime.now(timezone.utc).timestamp())
        
        # Mantener la misma expiración o crear una nueva más corta
        expire = datetime.now(timezone.utc) + timedelta(minutes=self.access_token_expire_minutes)
        new_claims['exp'] = int(expire.timestamp())
        
        # Cargar clave privada
        private_key = self.load_private_key(signing_key)
        
        # Crear header con kid
        headers = {
            "alg": self.algorithm,
            "typ": "JWT",
            "kid": signing_key.kid
        }
        
        try:
            return jwt.encode(
                new_claims,
                private_key,
                algorithm=self.algorithm,
                headers=headers
            )
        except JWTError as e:
            raise ValidationError(f"Error creando token exchange: {str(e)}")
