"""Punto de entrada principal de la aplicación FastAPI"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
import time

from app.core.config import settings
from app.core.logger import setup_logging
from app.core.initialization import initialize_auth_system
from app.infrastructure.db import create_tables
from app.interfaces.api import auth_router, health_router, users_router, well_known_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestión del ciclo de vida de la aplicación"""
    # Startup
    setup_logging()
    await create_tables()
    
    # Inicializar sistema de autenticación
    init_result = await initialize_auth_system()
    if init_result["status"] == "error":
        print(f"⚠️  Error inicializando sistema de autenticación: {init_result['message']}")
    else:
        print(f"✅ Sistema de autenticación: {init_result['message']}")
    
    yield
    # Shutdown
    pass


# Crear aplicación FastAPI
app = FastAPI(
    title="Servidor de Autenticación Central - Grupo Flesan",
    version=settings.VERSION,
    description="Servidor de autenticación corporativa con Google OAuth2 y JWT RS256",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

# Configurar CORS para servidor de autenticación
if settings.CORS_ALLOWED_ORIGINS:
    # Normalizar orígenes (eliminar barras al final)
    normalized_origins = [
        origin.rstrip('/') for origin in settings.CORS_ALLOWED_ORIGINS
    ]
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=normalized_origins,
        allow_credentials=True,  # Importante para cookies de refresh token
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        allow_headers=["*"],  # Permitir todos los headers
        expose_headers=["Set-Cookie"],  # Permitir que el frontend vea las cookies
        max_age=3600,  # Cache preflight por 1 hora
    )

# Middleware de seguridad
if settings.ENVIRONMENT == "production":
    # En producción, especificar hosts permitidos
    allowed_hosts = ["auth.grupoflesan.com", "localhost"]
else:
    # En desarrollo, permitir todos los hosts
    allowed_hosts = ["*"]

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=allowed_hosts
)

# Middleware de compresión
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Middleware de seguridad personalizado
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Agregar headers de seguridad a todas las respuestas"""
    response = await call_next(request)
    
    # Headers de seguridad
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    # Content Security Policy para servidor de autenticación
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "connect-src 'self' https://accounts.google.com; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    response.headers["Content-Security-Policy"] = csp
    
    # HSTS en producción
    if settings.ENVIRONMENT == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    return response

# Middleware de logging de requests
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log de requests para auditoría"""
    start_time = time.time()
    
    # Obtener información del cliente
    client_ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")
    user_agent = request.headers.get("User-Agent", "unknown")
    
    # Log del request entrante
    logger.info(
        f"→ {request.method} {request.url.path}",
        extra={
            "method": request.method,
            "path": request.url.path,
            "query": str(request.query_params) if request.query_params else None,
            "ip": client_ip,
            "user_agent": user_agent,
            "has_cookies": bool(request.cookies),
            "cookie_keys": list(request.cookies.keys()) if request.cookies else []
        }
    )
    
    # Debug de cookies para endpoint de refresh
    if request.url.path == "/auth/refresh":
        logger.debug(
            "🍪 Request a /auth/refresh",
            extra={
                "cookies": dict(request.cookies),
                "has_refresh_token": "refresh_token" in request.cookies,
                "origin": request.headers.get("Origin"),
                "referer": request.headers.get("Referer")
            }
        )
    
    response = await call_next(request)
    
    # Calcular tiempo de procesamiento
    process_time = time.time() - start_time
    
    # Log de la respuesta
    log_level = logging.INFO if response.status_code < 400 else logging.WARNING
    logger.log(
        log_level,
        f"← {request.method} {request.url.path} - {response.status_code}",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": round(process_time * 1000, 2),
            "ip": client_ip
        }
    )
    
    return response

# Registrar routers
app.include_router(health_router)
app.include_router(well_known_router)  # Endpoints .well-known sin prefijo
app.include_router(auth_router)  # Endpoints de autenticación sin prefijo
app.include_router(users_router, prefix=settings.API_V1_PREFIX)  # Endpoints de gestión de usuarios con prefijo

# Endpoint raíz
@app.get("/")
async def read_root():
    """Endpoint raíz de la API"""
    return {
        "message": "Servidor de Autenticación Central - Grupo Flesan",
        "version": settings.VERSION,
        "issuer": settings.JWT_ISSUER,
        "docs": "/docs",
        "health": "/healthz",
        "jwks": "/.well-known/jwks.json",
        "openid_configuration": "/.well-known/openid-configuration"
    }
