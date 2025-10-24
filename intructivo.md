Instructivo — Servidor de Autenticación Central

Dominio: auth.grupoflesan.com
Rol: Emite y valida sesiones corporativas (Access Token/Refresh Token), publica claves públicas (JWKS), y ofrece introspección opcional.

1) Modelo de seguridad (resumen)

Identidad (Login): Google OAuth2/OpenID Connect usando ID Token de Google.

Emisión de sesión corporativa: Access Token JWT RS256 (corto), Refresh Token (largo, rotativo, almacenado servidor-side).

Distribución de claves: /.well-known/jwks.json (rotación de claves).

Revocación y Auditoría: lista de revocados + tabla de refresh tokens + bitácora.

2) Endpoints del Auth Server

Base: https://auth.grupoflesan.com

2.1 Autenticación con Google (ID Token → sesión corporativa)

POST /auth/login/google
Body (JSON):

{ "id_token": "<google_id_token>" }


Valida: firma/exp/iss/aud del token de Google y dominio del correo (@grupoflesan.com/permitidos).
Respuesta (200):

{
  "access_token": "<jwt_rs256_15min>",
  "token_type": "Bearer",
  "expires_in": 900,
  "session_id": "uuid-session",
  "user": {
    "id": 102,
    "email": "usuario@grupoflesan.com",
    "name": "Nombre Apellido",
    "picture": "https://..."
  }
}


Cookies (Set-Cookie):

refresh_token=<opaque|jwt>; HttpOnly; Secure; SameSite=Strict; Path=/auth; Max-Age=2592000

Nota: Access Token por header (Authorization: Bearer), Refresh en cookie HttpOnly.

2.2 Refresh de sesión

POST /auth/refresh
Cookies: refresh_token
Respuesta (200): igual a login (nuevo access + rotación de refresh).
Notas: Refresh rotativo; invalidar el anterior al emitir el nuevo.

2.3 Cerrar sesión (revocar)

POST /auth/logout
Cookies: refresh_token
Respuesta (204) sin cuerpo. Revoca refresh y opcional marca session_id como invalidado (lista o timestamp).

2.4 Verificación/Introspección (opcional para servicios internos)

POST /auth/introspect
Body:

{ "token": "<access_or_refresh>" }


Respuesta (200):

{
  "active": true,
  "sub": "102",
  "email": "usuario@grupoflesan.com",
  "exp": 1739736000,
  "iss": "https://auth.grupoflesan.com",
  "aud": ["flesan-apps"]
}


Para microservicios privados que prefieran preguntar al auth en lugar de validar localmente.

2.5 Claves públicas (para validación local en cada app)

GET /.well-known/jwks.json
Publica las claves públicas activas (kid, kty, n, e).

2.6 OpenID metadata (opcional)

GET /.well-known/openid-configuration
Facilita auto-configuración de clientes (URLs y endpoints del IdP interno).

2.7 Salud

GET /healthz → { "status": "ok" }

3) Estructura del Access Token (JWT RS256)

Header:

{ "alg": "RS256", "typ": "JWT", "kid": "key-2025-10-01" }


Claims (mínimos):

{
  "iss": "https://auth.grupoflesan.com",   // Emisor
  "sub": "102",                            // user_id interno
  "email": "usuario@grupoflesan.com",
  "email_verified": true,
  "aud": ["flesan-apps"],                  // audiencia común
  "sid": "uuid-session",                   // session id
  "iat": 1739732400,
  "exp": 1739733300,
  "jti": "uuid-token"                      // id único del token
}


Claims opcionales (útiles pero no obligatorios):

azp (authorized party / client_id del frontend central).

org (si requieres multi-empresa futuro).

Evitar meter roles globales aquí; los roles son de cada app.

Duraciones recomendadas:

Access Token: 15 minutos

Refresh Token: 30 días (rotativo)

4) Modelo de datos (mínimo)

users(id, email, name, picture, domain, is_active, created_at, updated_at)

refresh_tokens(id, user_id, session_id, token_hash, expires_at, revoked_at, created_at)

jwks_keys(id, kid, public_jwk, private_pem_encrypted, status[active|rotating|retired], created_at)

audit_logs(id, user_id, action[login|refresh|logout|revoke], ip, ua, meta, created_at)

5) Controles de seguridad y políticas

RS256 con rotación de claves (nuevo kid cada X meses). Publicar en JWKS antes de usarla.

Cookies: HttpOnly, Secure, SameSite=Strict.

CORS: permitir únicamente orígenes corporativos.

Rate limiting y antifraude en /auth/login/google y /auth/refresh.

Revocación: honorar revoked_at y session kill por sid.

Scopes/Audience: mantener aud genérica flesan-apps o usar token exchange (ver 6).

Mount de dominios: separar auth.* del resto.

Logs sin PII sensible; cumplir con normativa local.

6) (Opcional) Token Exchange por aplicación

Cuando necesites tokens acotados por app:
POST /auth/token/exchange
Body:

{ "access_token": "<jwt>", "target_aud": "eat" }


Respuesta:

{ "access_token": "<jwt_con_aud=['eat']>", "expires_in": 900, "token_type": "Bearer" }


Las apps pueden exigir aud propio.

7) Secuencia (alto nivel)
[Front] --Google Sign-In--> [Google]
[Front] --id_token---------> [AUTH /auth/login/google]
[AUTH] --valida Google------> OK
[AUTH] --emite Access+Refresh-> [Front] (Access por header, Refresh en cookie)
[App X] <---- Access Token ---- [Front]
[App X] --valida firma RS256 con JWKS de AUTH--> OK
[App X] --carga roles locales por user_id-----> OK
