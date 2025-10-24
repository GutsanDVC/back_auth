# 📋 Instructivo de Integración Frontend - Vue.js + TypeScript

## 🎯 Resumen del Flujo de Autenticación

El frontend Vue.js debe implementar un flujo de autenticación basado en **Google OAuth2** con **tokens JWT RS256** y **refresh tokens rotativos** almacenados en cookies HttpOnly.

## 🔧 Arquitectura de Integración

```
Frontend Vue.js → Google OAuth2 → Auth Server → Microservicios
```

## 🚀 1. Configuración Inicial

### 1.1 Variables de Entorno
```bash
# .env
VITE_AUTH_SERVER_URL=https://auth.grupoflesan.com
VITE_GOOGLE_CLIENT_ID=tu-google-client-id.apps.googleusercontent.com
VITE_API_BASE_URL=https://api.grupoflesan.com
```

### 1.2 Dependencias Requeridas
```bash
npm install axios vue-google-signin-button-directive pinia
# o
yarn add axios vue-google-signin-button-directive pinia
```

## 🔐 2. Tipos TypeScript

```typescript
// types/auth.ts
export interface User {
  id: number;
  email: string;
  name: string;
  picture?: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  session_id: string;
  user: User;
}

export interface RefreshResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  session_id: string;
  user: User;
}

export interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  accessToken: string | null;
}
```

## 🏪 3. Store de Autenticación (Pinia)

```typescript
// stores/auth.ts
import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import type { User, LoginResponse, AuthState } from '@/types/auth';
import { authService } from '@/services/authService';

export const useAuthStore = defineStore('auth', () => {
  // Estado
  const user = ref<User | null>(null);
  const accessToken = ref<string | null>(null);
  const isLoading = ref(false);
  const refreshTimer = ref<NodeJS.Timeout | null>(null);

  // Getters
  const isAuthenticated = computed(() => !!user.value && !!accessToken.value);

  // Actions
  const login = async (idToken: string): Promise<void> => {
    isLoading.value = true;
    try {
      const response = await authService.loginWithGoogle(idToken);
      setAuthData(response);
    } catch (error) {
      console.error('Error en login:', error);
      throw error;
    } finally {
      isLoading.value = false;
    }
  };

  const refreshToken = async (): Promise<void> => {
    try {
      const response = await authService.refreshToken();
      setAuthData(response);
    } catch (error) {
      console.error('Error en refresh:', error);
      logout();
      throw error;
    }
  };

  const logout = async (): Promise<void> => {
    isLoading.value = true;
    try {
      await authService.logout();
    } catch (error) {
      console.error('Error en logout:', error);
    } finally {
      clearAuthData();
      isLoading.value = false;
    }
  };

  const setAuthData = (response: LoginResponse): void => {
    user.value = response.user;
    accessToken.value = response.access_token;
    scheduleTokenRefresh(response.expires_in);
  };

  const clearAuthData = (): void => {
    user.value = null;
    accessToken.value = null;
    if (refreshTimer.value) {
      clearTimeout(refreshTimer.value);
      refreshTimer.value = null;
    }
  };

  const scheduleTokenRefresh = (expiresIn: number): void => {
    if (refreshTimer.value) {
      clearTimeout(refreshTimer.value);
    }

    // Refresh 2 minutos antes de que expire
    const refreshTime = (expiresIn - 120) * 1000;
    
    refreshTimer.value = setTimeout(() => {
      refreshToken().catch(console.error);
    }, refreshTime);
  };

  const initializeAuth = async (): Promise<void> => {
    isLoading.value = true;
    try {
      await refreshToken();
    } catch (error) {
      // No hay sesión válida
      clearAuthData();
    } finally {
      isLoading.value = false;
    }
  };

  return {
    // Estado
    user: readonly(user),
    accessToken: readonly(accessToken),
    isLoading: readonly(isLoading),
    
    // Getters
    isAuthenticated,
    
    // Actions
    login,
    logout,
    refreshToken,
    initializeAuth,
  };
});
```

## 🌐 4. Servicio de Autenticación

```typescript
// services/authService.ts
import axios, { type AxiosInstance } from 'axios';
import type { LoginResponse, RefreshResponse } from '@/types/auth';

class AuthService {
  private apiClient: AxiosInstance;

  constructor() {
    this.apiClient = axios.create({
      baseURL: import.meta.env.VITE_AUTH_SERVER_URL,
      withCredentials: true, // Importante para cookies HttpOnly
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
    const response = await this.apiClient.post<RefreshResponse>('/auth/refresh');
    return response.data;
  }

  async logout(): Promise<void> {
    await this.apiClient.post('/auth/logout');
  }

  async introspectToken(token: string): Promise<any> {
    const response = await this.apiClient.post('/auth/introspect', {
      token,
    });
    return response.data;
  }
}

export const authService = new AuthService();
```

## 🔗 5. Cliente HTTP para APIs

```typescript
// services/apiClient.ts
import axios, { type AxiosInstance, type AxiosRequestConfig } from 'axios';
import { useAuthStore } from '@/stores/auth';
import router from '@/router';

class ApiClient {
  private client: AxiosInstance;

  constructor(baseURL: string) {
    this.client = axios.create({
      baseURL,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  private setupInterceptors(): void {
    // Request interceptor - agregar token
    this.client.interceptors.request.use((config) => {
      const authStore = useAuthStore();
      const token = authStore.accessToken;
      
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      
      return config;
    });

    // Response interceptor - manejar errores de auth
    this.client.interceptors.response.use(
      (response) => response,
      async (error) => {
        if (error.response?.status === 401) {
          const authStore = useAuthStore();
          await authStore.logout();
          router.push('/login');
        }
        throw error;
      }
    );
  }

  async get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const response = await this.client.get(url, config);
    return response.data;
  }

  async post<T>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> {
    const response = await this.client.post(url, data, config);
    return response.data;
  }

  async put<T>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> {
    const response = await this.client.put(url, data, config);
    return response.data;
  }

  async delete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const response = await this.client.delete(url, config);
    return response.data;
  }
}

// Instancias para diferentes APIs
export const mainApiClient = new ApiClient(import.meta.env.VITE_API_BASE_URL);
export const eatApiClient = new ApiClient(import.meta.env.VITE_EAT_API_URL);
```

## 🔐 6. Componente de Login con Google

```vue
<!-- components/GoogleLogin.vue -->
<template>
  <div class="google-login">
    <div class="login-container">
      <h2>Iniciar Sesión</h2>
      <p>Accede con tu cuenta corporativa de Google</p>
      
      <div 
        id="google-signin-button"
        class="google-button"
      ></div>
      
      <div v-if="authStore.isLoading" class="loading">
        <p>Iniciando sesión...</p>
      </div>
      
      <div v-if="error" class="error">
        <p>{{ error }}</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '@/stores/auth';

const router = useRouter();
const authStore = useAuthStore();
const error = ref<string>('');

let googleScript: HTMLScriptElement | null = null;

onMounted(() => {
  loadGoogleScript();
});

onUnmounted(() => {
  if (googleScript) {
    document.body.removeChild(googleScript);
  }
});

const loadGoogleScript = (): void => {
  googleScript = document.createElement('script');
  googleScript.src = 'https://accounts.google.com/gsi/client';
  googleScript.async = true;
  googleScript.defer = true;
  
  googleScript.onload = initializeGoogleSignIn;
  
  document.body.appendChild(googleScript);
};

const initializeGoogleSignIn = (): void => {
  if (window.google) {
    window.google.accounts.id.initialize({
      client_id: import.meta.env.VITE_GOOGLE_CLIENT_ID,
      callback: handleGoogleResponse,
    });

    window.google.accounts.id.renderButton(
      document.getElementById('google-signin-button'),
      {
        theme: 'outline',
        size: 'large',
        text: 'signin_with',
        shape: 'rectangular',
      }
    );
  }
};

const handleGoogleResponse = async (response: any): Promise<void> => {
  try {
    error.value = '';
    await authStore.login(response.credential);
    router.push('/dashboard');
  } catch (err) {
    console.error('Error en login con Google:', err);
    error.value = 'Error al iniciar sesión. Intenta nuevamente.';
  }
};

// Declaración global para TypeScript
declare global {
  interface Window {
    google: any;
  }
}
</script>

<style scoped>
.google-login {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background-color: #f5f5f5;
}

.login-container {
  background: white;
  padding: 2rem;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
  text-align: center;
  max-width: 400px;
  width: 100%;
}

.google-button {
  margin: 1rem 0;
  display: flex;
  justify-content: center;
}

.loading {
  margin-top: 1rem;
  color: #666;
}

.error {
  margin-top: 1rem;
  color: #e74c3c;
  background-color: #fdf2f2;
  padding: 0.5rem;
  border-radius: 4px;
}
</style>
```

## 🛡️ 7. Guard de Rutas

```typescript
// router/guards.ts
import type { NavigationGuardNext, RouteLocationNormalized } from 'vue-router';
import { useAuthStore } from '@/stores/auth';

export const authGuard = async (
  to: RouteLocationNormalized,
  from: RouteLocationNormalized,
  next: NavigationGuardNext
): Promise<void> => {
  const authStore = useAuthStore();

  // Si ya está autenticado, continuar
  if (authStore.isAuthenticated) {
    next();
    return;
  }

  // Intentar inicializar autenticación (refresh token)
  try {
    await authStore.initializeAuth();
    
    if (authStore.isAuthenticated) {
      next();
    } else {
      next('/login');
    }
  } catch (error) {
    console.error('Error en guard de autenticación:', error);
    next('/login');
  }
};

export const guestGuard = (
  to: RouteLocationNormalized,
  from: RouteLocationNormalized,
  next: NavigationGuardNext
): void => {
  const authStore = useAuthStore();

  if (authStore.isAuthenticated) {
    next('/dashboard');
  } else {
    next();
  }
};
```

## 🗺️ 8. Configuración del Router

```typescript
// router/index.ts
import { createRouter, createWebHistory } from 'vue-router';
import { authGuard, guestGuard } from './guards';

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      redirect: '/dashboard',
    },
    {
      path: '/login',
      name: 'Login',
      component: () => import('@/views/LoginView.vue'),
      beforeEnter: guestGuard,
    },
    {
      path: '/dashboard',
      name: 'Dashboard',
      component: () => import('@/views/DashboardView.vue'),
      beforeEnter: authGuard,
    },
    {
      path: '/profile',
      name: 'Profile',
      component: () => import('@/views/ProfileView.vue'),
      beforeEnter: authGuard,
    },
  ],
});

export default router;
```

## 📱 9. Componente de Dashboard

```vue
<!-- views/DashboardView.vue -->
<template>
  <div class="dashboard">
    <header class="dashboard-header">
      <h1>Dashboard Corporativo</h1>
      <div class="user-info">
        <img 
          v-if="authStore.user?.picture" 
          :src="authStore.user.picture" 
          :alt="authStore.user.name"
          class="user-avatar"
        >
        <span class="user-name">{{ authStore.user?.name }}</span>
        <button @click="handleLogout" class="logout-btn">
          Cerrar Sesión
        </button>
      </div>
    </header>
    
    <main class="dashboard-content">
      <div v-if="isLoading" class="loading">
        Cargando datos...
      </div>
      
      <div v-else-if="error" class="error">
        {{ error }}
      </div>
      
      <div v-else class="data-grid">
        <!-- Contenido del dashboard -->
        <div class="card">
          <h3>Datos de la API</h3>
          <pre>{{ JSON.stringify(apiData, null, 2) }}</pre>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '@/stores/auth';
import { mainApiClient } from '@/services/apiClient';

const router = useRouter();
const authStore = useAuthStore();

const isLoading = ref(false);
const error = ref<string>('');
const apiData = ref<any>(null);

onMounted(() => {
  loadDashboardData();
});

const loadDashboardData = async (): Promise<void> => {
  isLoading.value = true;
  error.value = '';
  
  try {
    const data = await mainApiClient.get('/api/v1/dashboard');
    apiData.value = data;
  } catch (err) {
    console.error('Error cargando datos:', err);
    error.value = 'Error al cargar los datos del dashboard';
  } finally {
    isLoading.value = false;
  }
};

const handleLogout = async (): Promise<void> => {
  try {
    await authStore.logout();
    router.push('/login');
  } catch (err) {
    console.error('Error en logout:', err);
  }
};
</script>

<style scoped>
.dashboard {
  min-height: 100vh;
  background-color: #f8f9fa;
}

.dashboard-header {
  background: white;
  padding: 1rem 2rem;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.user-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
}

.logout-btn {
  background: #e74c3c;
  color: white;
  border: none;
  padding: 0.5rem 1rem;
  border-radius: 4px;
  cursor: pointer;
}

.dashboard-content {
  padding: 2rem;
}

.card {
  background: white;
  padding: 1.5rem;
  border-radius: 8px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.loading, .error {
  text-align: center;
  padding: 2rem;
}

.error {
  color: #e74c3c;
  background: #fdf2f2;
  border-radius: 4px;
}
</style>
```

## 🔧 10. Configuración Principal de la App

```typescript
// main.ts
import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import router from './router';

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);

app.mount('#app');
```

```vue
<!-- App.vue -->
<template>
  <div id="app">
    <router-view />
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue';
import { useAuthStore } from '@/stores/auth';

const authStore = useAuthStore();

onMounted(() => {
  // Intentar inicializar autenticación al cargar la app
  authStore.initializeAuth().catch(console.error);
});
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

#app {
  min-height: 100vh;
}
</style>
```

## 🔒 11. Composable para Intercambio de Tokens

```typescript
// composables/useTokenExchange.ts
import { ref } from 'vue';
import { authService } from '@/services/authService';

export const useTokenExchange = () => {
  const isLoading = ref(false);
  const error = ref<string>('');

  const exchangeToken = async (targetAudience: string): Promise<string | null> => {
    isLoading.value = true;
    error.value = '';

    try {
      const response = await fetch(`${import.meta.env.VITE_AUTH_SERVER_URL}/auth/token/exchange`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${useAuthStore().accessToken}`,
        },
        body: JSON.stringify({
          access_token: useAuthStore().accessToken,
          target_aud: targetAudience,
        }),
      });

      if (!response.ok) {
        throw new Error('Error en intercambio de token');
      }

      const data = await response.json();
      return data.access_token;
    } catch (err) {
      error.value = err instanceof Error ? err.message : 'Error desconocido';
      return null;
    } finally {
      isLoading.value = false;
    }
  };

  return {
    isLoading: readonly(isLoading),
    error: readonly(error),
    exchangeToken,
  };
};
```

## 📋 12. Lista de Verificación

- [ ] ✅ Configurar variables de entorno
- [ ] ✅ Instalar dependencias necesarias
- [ ] ✅ Implementar tipos TypeScript
- [ ] ✅ Crear store de autenticación con Pinia
- [ ] ✅ Implementar servicio de autenticación
- [ ] ✅ Configurar cliente HTTP con interceptors
- [ ] ✅ Crear componente de login con Google
- [ ] ✅ Implementar guards de rutas
- [ ] ✅ Configurar router con protección
- [ ] ✅ Crear componentes de dashboard
- [ ] ✅ Implementar manejo de errores
- [ ] ✅ Probar flujo completo

## 🎯 Resultado Final

Con esta implementación tendrás:

- ✅ **Login corporativo** con Google OAuth2
- ✅ **Tokens JWT seguros** con refresh automático
- ✅ **Sesiones persistentes** con cookies HttpOnly
- ✅ **Protección de rutas** automática
- ✅ **Estado reactivo** con Pinia
- ✅ **TypeScript** para type safety
- ✅ **Integración transparente** con APIs corporativas

**¡El frontend Vue.js estará completamente integrado con el servidor de autenticación central!** 🚀
