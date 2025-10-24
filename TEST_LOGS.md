# 🔍 Guía para Debuggear Logs - Problema de Refresh Token

## 🎯 Problema Actual

El frontend reporta error **401 Unauthorized** en `/auth/refresh`, pero **NO aparece en los logs del backend**.

Esto significa una de dos cosas:
1. ❌ El request **NO está llegando** al backend (problema de red/CORS/cookies)
2. ❌ Los logs no están configurados correctamente

## ✅ Solución Implementada

He agregado **logging mejorado** en:
- ✅ Middleware HTTP que logea **TODOS los requests entrantes**
- ✅ Logging especial para `/auth/refresh` con detalles de cookies
- ✅ Logs en todos los endpoints de autenticación

## 🔧 Paso 1: Activar Logs DEBUG

### Editar `.env`:

```env
# Cambiar de INFO a DEBUG
LOG_LEVEL=DEBUG

# Asegurarse que las cookies estén bien configuradas
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
```

### Reiniciar el servidor:

```bash
# Detener con Ctrl+C
# Reiniciar:
uvicorn main:app --reload --port 8000
```

## 🔍 Paso 2: Ver los Logs en Tiempo Real

Abre una **nueva terminal** y ejecuta:

```bash
# Ver todos los logs en tiempo real
cd c:\Workspace\Desarrollos\Back_Auth\back_auth
Get-Content logs\app.log -Wait -Tail 50
```

O en PowerShell más moderno:

```powershell
# Ver logs con formato legible
Get-Content logs\app.log -Wait | ForEach-Object { 
    try {
        $json = $_ | ConvertFrom-Json
        Write-Host "[$($json.timestamp)] $($json.level) - $($json.message)" -ForegroundColor $(
            switch($json.level) {
                "ERROR" { "Red" }
                "WARNING" { "Yellow" }
                "INFO" { "Green" }
                "DEBUG" { "Cyan" }
                default { "White" }
            }
        )
        if ($json.cookies) {
            Write-Host "  🍪 Cookies: $($json.cookies | ConvertTo-Json -Compress)" -ForegroundColor Magenta
        }
    } catch {
        Write-Host $_
    }
}
```

## 📊 Paso 3: Hacer Login y Ver Logs

### 3.1 Hacer Login con Google

En el frontend, haz login. Deberías ver en los logs:

```json
{
  "timestamp": "2025-10-20T...",
  "level": "INFO",
  "logger": "__main__",
  "message": "→ POST /auth/login/google",
  "method": "POST",
  "path": "/auth/login/google",
  "ip": "127.0.0.1",
  "has_cookies": false,
  "cookie_keys": []
}
```

Luego:

```json
{
  "timestamp": "2025-10-20T...",
  "level": "INFO",
  "logger": "app.interfaces.api.routers.auth",
  "message": "Login exitoso",
  "user_id": "...",
  "email": "tu@email.com",
  "session_id": "..."
}
```

Y finalmente:

```json
{
  "timestamp": "2025-10-20T...",
  "level": "INFO",
  "logger": "__main__",
  "message": "← POST /auth/login/google - 200",
  "status_code": 200,
  "duration_ms": 123.45
}
```

### 3.2 Intentar Refresh

Recarga la página o espera a que el frontend intente refresh automático.

#### Si el request LLEGA al backend:

```json
{
  "timestamp": "2025-10-20T...",
  "level": "INFO",
  "logger": "__main__",
  "message": "→ POST /auth/refresh",
  "method": "POST",
  "path": "/auth/refresh",
  "ip": "127.0.0.1",
  "has_cookies": true,
  "cookie_keys": ["refresh_token"]
}
```

```json
{
  "timestamp": "2025-10-20T...",
  "level": "DEBUG",
  "logger": "__main__",
  "message": "🍪 Request a /auth/refresh",
  "cookies": {"refresh_token": "eyJhbGc..."},
  "has_refresh_token": true,
  "origin": "http://localhost:5173",
  "referer": "http://localhost:5173/"
}
```

#### Si el request NO LLEGA:

**NO verás ningún log**. Esto significa:
- ❌ El navegador no está enviando el request
- ❌ O hay problema de CORS que lo bloquea antes de llegar
- ❌ O la cookie no existe y el frontend no intenta el request

## 🔍 Paso 4: Diagnóstico según Logs

### Caso A: No aparece NINGÚN log de `/auth/refresh`

**Significa:** El request **NO está llegando** al backend.

**Verificar:**

1. **En el navegador (DevTools → Console):**
   ```javascript
   // Ver si hay errores de CORS
   // Ver si hay errores de red
   ```

2. **En el navegador (DevTools → Network):**
   - Busca el request a `/auth/refresh`
   - Si aparece con estado `(failed)` → Error de red/CORS
   - Si NO aparece → El frontend no lo está enviando

3. **En el navegador (DevTools → Application → Cookies):**
   - Verifica si existe la cookie `refresh_token` en `localhost:8000`
   - Si NO existe → El login no guardó la cookie

**Solución:**
```env
# Verificar .env
COOKIE_SECURE=false  # DEBE ser false para HTTP
COOKIE_SAMESITE=lax  # DEBE ser lax o none (con Secure=true)
CORS_ALLOWED_ORIGINS=http://localhost:5173
```

```typescript
// Verificar frontend - AuthService.ts
axios.create({
  withCredentials: true,  // 👈 DEBE ser true
})
```

### Caso B: Aparece log de request pero sin cookies

```json
{
  "message": "→ POST /auth/refresh",
  "has_cookies": false,
  "cookie_keys": []
}
```

**Significa:** El request llega, pero **sin cookies**.

**Verificar:**
1. La cookie existe en DevTools pero no se envía → Problema con `withCredentials`
2. La cookie no existe → Problema en el login

**Solución:**
```typescript
// Frontend - AuthService.ts
withCredentials: true  // Asegurar que esté presente
```

### Caso C: Aparece log con cookies pero error 401

```json
{
  "message": "→ POST /auth/refresh",
  "has_cookies": true,
  "cookie_keys": ["refresh_token"]
}
```

Pero luego:

```json
{
  "level": "WARNING",
  "message": "Falló refresh token: Token inválido"
}
```

**Significa:** La cookie llega pero es **inválida** (expirada, revocada, o corrupta).

**Solución:**
1. Hacer logout
2. Limpiar cookies manualmente
3. Hacer login nuevamente

### Caso D: Todo funciona correctamente

```json
{
  "message": "→ POST /auth/refresh",
  "has_cookies": true
}
{
  "message": "Refresh token exitoso",
  "user_id": "...",
  "session_id": "..."
}
{
  "message": "← POST /auth/refresh - 200",
  "status_code": 200
}
```

**¡Perfecto!** El refresh funciona.

## 🎯 Diagnóstico Rápido en la Terminal

Después de intentar refresh, ejecuta en PowerShell:

```powershell
# Ver últimos logs de refresh
Get-Content logs\app.log | Select-String "refresh" -Context 2,2 | Select-Object -Last 10
```

O buscar específicamente el método:

```powershell
# Ver todos los requests POST a /auth/refresh
Get-Content logs\app.log | ConvertFrom-Json | Where-Object { 
    $_.path -eq "/auth/refresh" 
} | Select-Object timestamp, message, has_cookies, status_code
```

## 📝 Resumen de Comandos Útiles

```powershell
# Ver logs en tiempo real
Get-Content logs\app.log -Wait -Tail 20

# Ver solo errores
Get-Content logs\error.log -Tail 50

# Contar requests por endpoint
Get-Content logs\app.log | ConvertFrom-Json | 
    Group-Object path | 
    Sort-Object Count -Descending | 
    Select-Object Count, Name

# Ver requests con error 401
Get-Content logs\app.log | ConvertFrom-Json | 
    Where-Object { $_.status_code -eq 401 } | 
    Select-Object timestamp, path, message

# Limpiar logs para empezar limpio
Remove-Item logs\*.log
```

## ✅ Checklist de Debugging

- [ ] Cambiar `LOG_LEVEL=DEBUG` en `.env`
- [ ] Reiniciar servidor backend
- [ ] Abrir terminal con logs en tiempo real
- [ ] Hacer login con Google
- [ ] Verificar que aparezcan logs de `/auth/login/google`
- [ ] Intentar refresh (recargar página)
- [ ] **¿Aparece log de `/auth/refresh`?**
  - [ ] **SÍ** → Revisar si tiene cookies
  - [ ] **NO** → El request no llega, verificar frontend y CORS

## 🔥 Si Todavía No Funciona

Si después de todo esto **NO aparece el log de `/auth/refresh`**, entonces el problema está en:

1. **Frontend no envía el request** → Revisar código de `AuthService.ts`
2. **CORS bloquea el request** → Aparecerá error en consola del navegador
3. **URL incorrecta** → Verificar `VITE_AUTH_SERVER_URL`

Comparte los logs que veas y podemos diagnosticar exactamente dónde está el problema.
