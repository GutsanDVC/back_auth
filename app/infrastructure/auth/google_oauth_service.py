"""Servicio para integración con Google OAuth2/OpenID Connect"""

import json
from typing import Dict, Any, Optional
from datetime import datetime

import httpx
from google.auth.transport import requests
from google.oauth2 import id_token
from google.auth.exceptions import GoogleAuthError

from app.core.config import settings
from app.core.exceptions import AuthenticationError


class GoogleOAuthService:
    """Servicio para validar tokens de Google OAuth2/OpenID Connect"""
    
    def __init__(self):
        self.client_id = settings.GOOGLE_CLIENT_ID
        self.client_secret = settings.GOOGLE_CLIENT_SECRET
        self.redirect_uri = settings.GOOGLE_REDIRECT_URI
        
    async def validate_id_token(self, id_token_str: str) -> Dict[str, Any]:
        """
        Valida un ID Token de Google y extrae la información del usuario
        
        Args:
            id_token_str: El ID Token JWT de Google
            
        Returns:
            Dict con información del usuario validada
            
        Raises:
            AuthenticationError: Si el token es inválido
        """
        try:
            # Validar el token con Google
            # clock_skew_in_seconds: Tolerancia de tiempo para sincronización de relojes
            idinfo = id_token.verify_oauth2_token(
                id_token_str, 
                requests.Request(), 
                self.client_id,
                clock_skew_in_seconds=300  # Permitir 5 minutos de diferencia
            )
            
            # Verificar el issuer
            if idinfo['iss'] not in ['accounts.google.com', 'https://accounts.google.com']:
                raise AuthenticationError("Token inválido: issuer incorrecto")
            
            # Nota: La validación de expiración ya la hace verify_oauth2_token con clock_skew
            # No necesitamos validar exp manualmente
            
            # Verificar que el email esté verificado
            if not idinfo.get('email_verified', False):
                raise AuthenticationError("Email no verificado en Google")
            
            # Extraer información del usuario
            user_info = {
                'sub': idinfo['sub'],  # Google User ID
                'email': idinfo['email'],
                'email_verified': idinfo['email_verified'],
                'name': idinfo.get('name', ''),
                'given_name': idinfo.get('given_name', ''),
                'family_name': idinfo.get('family_name', ''),
                'picture': idinfo.get('picture'),
                'locale': idinfo.get('locale'),
                'iat': idinfo.get('iat'),
                'exp': idinfo.get('exp')
            }
            
            return user_info
            
        except GoogleAuthError as e:
            raise AuthenticationError(f"Error validando token de Google: {str(e)}")
        except ValueError as e:
            raise AuthenticationError(f"Token de Google inválido: {str(e)}")
        except Exception as e:
            raise AuthenticationError(f"Error inesperado validando token: {str(e)}")
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """
        Obtiene información adicional del usuario usando el access token de Google
        
        Args:
            access_token: Access token de Google
            
        Returns:
            Dict con información extendida del usuario
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://www.googleapis.com/oauth2/v2/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"}
                )
                
                if response.status_code != 200:
                    raise AuthenticationError("Error obteniendo información del usuario de Google")
                
                return response.json()
                
        except httpx.RequestError as e:
            raise AuthenticationError(f"Error de red obteniendo información del usuario: {str(e)}")
        except Exception as e:
            raise AuthenticationError(f"Error inesperado obteniendo información del usuario: {str(e)}")
    
    def extract_domain_from_email(self, email: str) -> str:
        """Extrae el dominio de un email"""
        if not email or '@' not in email:
            raise AuthenticationError("Email inválido")
        return email.split('@')[1].lower()
    
    def validate_corporate_domain(self, email: str, allowed_domains: list[str]) -> bool:
        """
        Valida si el email pertenece a un dominio corporativo permitido
        
        Args:
            email: Email del usuario
            allowed_domains: Lista de dominios permitidos
            
        Returns:
            True si el dominio está permitido, False en caso contrario
        """
        try:
            domain = self.extract_domain_from_email(email)
            return domain in [d.lower() for d in allowed_domains]
        except AuthenticationError:
            return False
    
    async def revoke_token(self, token: str) -> bool:
        """
        Revoca un token de Google (access token o refresh token)
        
        Args:
            token: Token a revocar
            
        Returns:
            True si se revocó exitosamente
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://oauth2.googleapis.com/revoke",
                    data={"token": token},
                    headers={"Content-Type": "application/x-www-form-urlencoded"}
                )
                
                return response.status_code == 200
                
        except Exception:
            # Si falla la revocación, no es crítico
            return False
