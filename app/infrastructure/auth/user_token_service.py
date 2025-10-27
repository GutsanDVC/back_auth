"""Servicio para token de usuario con SECRET_KEY (HS256)

Este servicio genera un JWT compacto firmado con HS256 usando
`settings.SECRET_KEY`. Se usa para emitir una cookie HttpOnly
`user_token` que pueda ser verificada por otros servicios internos
con el mismo `SECRET_KEY`.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from jose import jwt

from app.core.config import settings


class UserTokenService:
    """Generación y verificación de user_token (HS256)."""

    def __init__(self) -> None:
        self.secret = settings.SECRET_KEY
        # Reutilizamos issuer y expiración del access token por consistencia
        self.issuer = settings.JWT_ISSUER
        self.expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
        self.algorithm = "HS256"

    def create_user_token(
        self,
        *,
        user_id: str,
        email: str,
        name: Optional[str],
        session_id: str,
        extra: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Crea un JWT HS256 con claims mínimos para la cookie user_token.

        Claims:
          - iss: emisor corporativo
          - sub: id de usuario (string)
          - email, name: datos básicos
          - sid: id de sesión
          - iat, exp: tiempos estándar
        """
        now = datetime.now(timezone.utc)
        exp = now + timedelta(minutes=self.expire_minutes)

        claims: Dict[str, Any] = {
            "iss": self.issuer,
            "sub": str(user_id),
            "email": email,
            "name": name,
            "sid": session_id,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
            # Audience opcional; muchos consumidores solo verifican firma y expiración
        }

        if extra:
            claims.update(extra)
        return jwt.encode(claims, self.secret, algorithm=self.algorithm)

    def verify_user_token(self, token: str) -> Dict[str, Any]:
        """Verifica y decodifica un user_token usando SECRET_KEY.

        Retorna los claims si es válido; levanta excepción de jose.jwt si no lo es.
        """
        return jwt.decode(token, self.secret, algorithms=[self.algorithm], issuer=self.issuer)

