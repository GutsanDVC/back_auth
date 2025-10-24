# 🍪 Configuración de Cookies - Servidor de Autenticación

## 🎯 Problema Común: Error 401 en Refresh Token

Si recibes error **401 Unauthorized** al intentar refrescar el token, probablemente las cookies **no se están enviando** desde el frontend.

## 🔧 Configuración para Desarrollo Local

### Backend (.env)

```env
# Para desarrollo local con HTTP (localhost)
COOKIE_SECURE=false
COOKIE_SAMESITE=lax

# CORS debe incluir tu frontend
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173
```

### Frontend (Vue.js)

**Configuración de Axios:**

```typescript
// services/authService.ts
import axios, { type AxiosInstance } from 'axios';

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_AUTH_SERVER_URL,
  withCredentials: true,  // 👈 CRÍTICO: Habilita envío de cookies
  headers: {
    'Content-Type': 'application/json',
  },
});
```

**IMPORTANTE:** `withCredentials: true` es **obligatorio** para que el navegador envíe y reciba cookies en requests cross-origin.

## 🌐 Configuración de CORS en el Backend

El backend ya está configurado para permitir cookies:

```python
# En main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=normalized_origins,
    allow_credentials=True,  # 👈 Permite cookies
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["Set-Cookie"],
    max_age=3600,
)
```

## 📋 Opciones de Configuración de Cookies

### COOKIE_SECURE

| Valor | Descripción | Uso |
|-------|-------------|-----|
| `false` | Cookies se envían por HTTP y HTTPS | ✅ **Desarrollo local** |
| `true` | Cookies solo se envían por HTTPS | ✅ **Producción** |

**Ejemplo:**
```env
# Desarrollo
COOKIE_SECURE=false

# Producción
COOKIE_SECURE=true
```

### COOKIE_SAMESITE

| Valor | Descripción | Requiere HTTPS | Compatible con |
|-------|-------------|----------------|----------------|
| `lax` | Cookies se envían en navegación normal | ❌ No | ✅ HTTP localhost |
| `strict` | Cookies solo en mismo sitio | ❌ No | ✅ HTTP localhost |
| `none` | Cookies en todos los contextos | ✅ **Sí** | ❌ Solo HTTPS |

**Ejemplo:**
```env
# Desarrollo local (HTTP)
COOKIE_SAMESITE=lax

# Producción cross-origin (HTTPS)
COOKIE_SAMESITE=none
COOKIE_SECURE=true
```

## 🛠️ Configuraciones por Entorno

### Desarrollo Local

```env
# .env (desarrollo)
ENVIRONMENT=development
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
```

**Frontend debe tener:**
```typescript
withCredentials: true
```

### Staging (con HTTPS)

```env
# .env (staging)
ENVIRONMENT=staging
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
CORS_ALLOWED_ORIGINS=https://staging.frontend.com
```

### Producción (con HTTPS)

```env
# .env (producción)
ENVIRONMENT=production
COOKIE_SECURE=true
COOKIE_SAMESITE=none  # Si frontend está en dominio diferente
# O
COOKIE_SAMESITE=strict  # Si frontend está en mismo dominio
CORS_ALLOWED_ORIGINS=https://app.grupoflesan.com
```

## 🔍 Verificar que las Cookies Funcionen

### 1. Verificar en el Navegador (DevTools)

#### Después de Login Exitoso:

1. Abre **DevTools** (F12)
2. Ve a la pestaña **Application** (Chrome) o **Storage** (Firefox)
3. En el panel izquierdo, selecciona **Cookies** → `http://localhost:8000`
4. Deberías ver la cookie `refresh_token`:

```
Name: refresh_token
Value: [hash largo]
Domain: localhost
Path: /auth
HttpOnly: ✅ (checked)
Secure: ❌ (unchecked en desarrollo)
SameSite: Lax
```

#### Verificar en Network:

1. Ve a la pestaña **Network**
2. Intenta hacer refresh del token
3. Busca el request a `/auth/refresh`
4. En la sección **Request Headers**, verifica:

```
Cookie: refresh_token=eyJhbGc...
```

Si **NO ves el header Cookie**, las cookies no se están enviando.

### 2. Verificar desde el Backend (Logs)

Agrega logs temporales en el endpoint de refresh:

```python
@router.post("/refresh")
async def refresh_token(http_request: Request, ...):
    # Log temporal para debug
    print("🍪 Cookies recibidas:", http_request.cookies)
    print("🔑 Refresh token:", http_request.cookies.get("refresh_token"))
    
    refresh_token_hash = http_request.cookies.get("refresh_token")
    if not refresh_token_hash:
        print("❌ No se encontró cookie de refresh_token")
        raise AuthenticationError("Refresh token no encontrado")
```

## ⚠️ Problemas Comunes y Soluciones

### Problema 1: Cookie no se guarda

**Síntoma:** Después del login, no aparece cookie en DevTools.

**Causas posibles:**
1. ❌ `COOKIE_SECURE=true` con HTTP localhost
2. ❌ `COOKIE_SAMESITE=none` sin `COOKIE_SECURE=true`
3. ❌ Dominio incorrecto

**Solución:**
```env
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
```

### Problema 2: Cookie no se envía en requests

**Síntoma:** Cookie existe pero no se envía en requests.

**Causas posibles:**
1. ❌ Falta `withCredentials: true` en el frontend
2. ❌ Path de la cookie no coincide con la URL del request
3. ❌ SameSite policy bloqueando la cookie

**Solución frontend:**
```typescript
axios.create({
  withCredentials: true,  // 👈 Agregar esto
})
```

**Solución backend:**
```python
response.set_cookie(
    key="refresh_token",
    path="/auth",  # 👈 Asegurar que coincida con la ruta
    ...
)
```

### Problema 3: CORS bloquea cookies

**Síntoma:** Error de CORS en la consola del navegador.

**Solución:**
```env
# Backend - Agregar origen del frontend
CORS_ALLOWED_ORIGINS=http://localhost:5173

# Backend - Verificar en main.py
allow_credentials=True  # Debe estar en True
```

### Problema 4: SameSite=none requiere HTTPS

**Síntoma:** Cookie no funciona con `SameSite=none`.

**Explicación:** El navegador **requiere HTTPS** cuando `SameSite=none`.

**Solución para desarrollo:**
```env
# Usar lax en lugar de none
COOKIE_SAMESITE=lax
COOKIE_SECURE=false
```

## 🧪 Test de Configuración

### Script de Prueba (cURL)

```bash
# 1. Login y guardar cookies
curl -X POST http://localhost:8000/auth/login/google \
  -H "Content-Type: application/json" \
  -d '{"id_token": "tu_google_token"}' \
  -c cookies.txt

# 2. Usar refresh token
curl -X POST http://localhost:8000/auth/refresh \
  -b cookies.txt

# Si funciona, deberías ver un nuevo access_token
```

### Script de Prueba (JavaScript)

```javascript
// En la consola del navegador después del login
console.log('Cookies:', document.cookie);

// Intentar refresh
fetch('http://localhost:8000/auth/refresh', {
  method: 'POST',
  credentials: 'include'  // Equivalente a withCredentials
})
  .then(r => r.json())
  .then(console.log)
  .catch(console.error);
```

## 📚 Referencias

- [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN: SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie/SameSite)
- [Chrome SameSite Updates](https://www.chromium.org/updates/same-site/)
- [Axios withCredentials](https://axios-http.com/docs/req_config)

## ✅ Checklist de Configuración

- [ ] `COOKIE_SECURE=false` en `.env` (desarrollo)
- [ ] `COOKIE_SAMESITE=lax` en `.env` (desarrollo)
- [ ] `CORS_ALLOWED_ORIGINS` incluye tu frontend
- [ ] Frontend usa `withCredentials: true`
- [ ] CORS en backend tiene `allow_credentials=True`
- [ ] Cookie aparece en DevTools después del login
- [ ] Cookie se envía en requests posteriores
- [ ] Endpoint de refresh funciona correctamente

---

**🎯 Con esta configuración, las cookies deberían funcionar correctamente en desarrollo local!**
