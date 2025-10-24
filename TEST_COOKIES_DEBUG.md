# 🧪 Test y Debug de Cookies en Desarrollo

## 🎯 Problema: Las cookies no se envían en desarrollo

Si las cookies no funcionan, sigue esta guía paso a paso para identificar y solucionar el problema.

## ✅ **Paso 1: Verificar Configuración del Backend**

### 1.1 Verificar `.env`

```bash
# Tu archivo .env debe tener:
COOKIE_SECURE=false
COOKIE_SAMESITE=lax
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
```

### 1.2 Reiniciar el Servidor

```bash
# Asegúrate de reiniciar después de cambiar .env
uvicorn main:app --reload --port 8000
```

## 🔍 **Paso 2: Verificar que el Backend Envía las Cookies**

### Test con cURL (Terminal)

```bash
# Login con Google (reemplaza con tu token real)
curl -v -X POST http://localhost:8000/auth/login/google \
  -H "Content-Type: application/json" \
  -d '{"id_token": "tu_google_token_aqui"}' \
  2>&1 | grep -i "set-cookie"

# Deberías ver algo como:
# < Set-Cookie: refresh_token=eyJ...; Path=/auth; HttpOnly; SameSite=lax
```

### Test con Postman

1. **Login:**
   - URL: `http://localhost:8000/auth/login/google`
   - Método: POST
   - Body (JSON): `{"id_token": "tu_google_token"}`
   - Verifica en la pestaña **Cookies** que se guardó `refresh_token`

2. **Refresh:**
   - URL: `http://localhost:8000/auth/refresh`
   - Método: POST
   - La cookie debería enviarse automáticamente
   - Si funciona → El backend está bien configurado ✅

## 🌐 **Paso 3: Verificar Configuración del Frontend**

### 3.1 Verificar `AuthService.ts`

Tu servicio de autenticación **DEBE** tener `withCredentials: true`:

```typescript
// src/services/AuthService.ts
import axios, { type AxiosInstance } from 'axios';

class AuthService {
  private apiClient: AxiosInstance;

  constructor() {
    this.apiClient = axios.create({
      baseURL: import.meta.env.VITE_AUTH_SERVER_URL, // 'http://localhost:8000'
      withCredentials: true,  // 👈 CRÍTICO - SIN ESTO NO FUNCIONA
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  async loginWithGoogle(idToken: string): Promise<LoginResponse> {
    const response = await this.apiClient.post<LoginResponse>('/auth/login/google', {
      id_token: idToken,
    });
    return response.data;
  }

  async refreshToken(): Promise<RefreshResponse> {
    // NO necesitas pasar la cookie manualmente
    // axios la envía automáticamente con withCredentials: true
    const response = await this.apiClient.post<RefreshResponse>('/auth/refresh');
    return response.data;
  }

  async logout(): Promise<void> {
    await this.apiClient.post('/auth/logout');
  }
}

export const authService = new AuthService();
```

### 3.2 Verificar Variables de Entorno del Frontend

```bash
# .env o .env.local (en tu proyecto Vue)
VITE_AUTH_SERVER_URL=http://localhost:8000
```

## 🔍 **Paso 4: Verificar en el Navegador**

### 4.1 Abrir DevTools

1. Abre tu aplicación Vue en el navegador
2. Presiona **F12** para abrir DevTools
3. Ve a la pestaña **Console**

### 4.2 Script de Debug en Consola

Pega este código en la **consola del navegador** DESPUÉS de hacer login:

```javascript
// 1. Verificar que la cookie existe
console.log('=== VERIFICACIÓN DE COOKIES ===');
console.log('Cookies del documento:', document.cookie);

// 2. Verificar cookies del dominio del backend
// (Las HttpOnly cookies NO aparecen en document.cookie, es normal)

// 3. Test manual de refresh
console.log('\n=== TEST DE REFRESH TOKEN ===');
fetch('http://localhost:8000/auth/refresh', {
  method: 'POST',
  credentials: 'include',  // Importante: enviar cookies
  headers: {
    'Content-Type': 'application/json'
  }
})
  .then(response => {
    console.log('Status:', response.status);
    console.log('Headers:', [...response.headers.entries()]);
    return response.json();
  })
  .then(data => {
    console.log('✅ Refresh exitoso:', data);
  })
  .catch(error => {
    console.error('❌ Error en refresh:', error);
  });

// 4. Verificar configuración de axios
console.log('\n=== VERIFICACIÓN DE AXIOS ===');
// Si tienes acceso al authService
// console.log('BaseURL:', authService.apiClient.defaults.baseURL);
// console.log('WithCredentials:', authService.apiClient.defaults.withCredentials);
```

### 4.3 Verificar en Application Tab

1. **Application** → **Cookies** → `http://localhost:8000`
2. Deberías ver:

```
Name: refresh_token
Value: eyJhbGc... (largo hash)
Domain: localhost
Path: /auth
HttpOnly: ✓ (checked)
Secure: (unchecked en desarrollo)
SameSite: Lax
```

**⚠️ IMPORTANTE:** 
- Si **NO ves la cookie** → El backend no la está enviando
- Si **ves la cookie** → El problema está en el frontend

### 4.4 Verificar en Network Tab

1. Pestaña **Network**
2. Haz login con Google
3. Busca el request a `/auth/login/google`
4. En **Response Headers** deberías ver:

```
Set-Cookie: refresh_token=...; Path=/auth; HttpOnly; SameSite=Lax
```

5. Ahora intenta refresh (o recarga la página)
6. Busca el request a `/auth/refresh`
7. En **Request Headers** deberías ver:

```
Cookie: refresh_token=eyJhbGc...
```

**Si NO ves el header Cookie:**
- El navegador no está enviando la cookie
- Verifica `withCredentials: true` en axios

## 🐛 **Paso 5: Debugging del Backend**

Agrega logs temporales en el endpoint de refresh:

<function_calls>
<invoke name="read_file">
<parameter name="file_path">c:\Workspace\Desarrollos\Back_Auth\back_auth\app\interfaces\api\routers\auth.py
