# 📝 Sistema de Logs - Servidor de Autenticación

## 📂 Ubicación de los Logs

Los logs se guardan en el directorio `logs/` en la raíz del proyecto:

```
back_auth/
├── logs/
│   ├── app.log          # Logs generales de la aplicación
│   ├── app.log.1        # Archivo rotado anterior
│   ├── app.log.2        # Archivo rotado anterior
│   ├── error.log        # Solo errores (ERROR y CRITICAL)
│   ├── error.log.1      # Errores rotados
│   ├── security.log     # Logs de seguridad y autenticación
│   └── security.log.YYYY-MM-DD  # Archivos de seguridad por día
```

## 📋 Tipos de Archivos de Log

### 1. **app.log** - Logs Generales
- **Contenido**: Todos los eventos de la aplicación (INFO, WARNING, ERROR)
- **Rotación**: Por tamaño (cada 10 MB)
- **Retención**: Últimos 5 archivos
- **Formato**: JSON estructurado

**Ejemplo de entrada:**
```json
{
  "timestamp": "2025-01-20T15:30:45.123456Z",
  "level": "INFO",
  "logger": "app.application.auth",
  "message": "Usuario autenticado exitosamente",
  "trace_id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "123",
  "path": "/auth/login/google",
  "method": "POST",
  "status_code": 200,
  "latency": 0.245
}
```

### 2. **error.log** - Solo Errores
- **Contenido**: Solo eventos de ERROR y CRITICAL
- **Rotación**: Por tamaño (cada 10 MB)
- **Retención**: Últimos 5 archivos
- **Uso**: Monitoreo rápido de problemas críticos

**Ejemplo de entrada:**
```json
{
  "timestamp": "2025-01-20T15:35:12.789012Z",
  "level": "ERROR",
  "logger": "app.infrastructure.db",
  "message": "Error de conexión a base de datos",
  "trace_id": "660e8400-e29b-41d4-a716-446655440001",
  "exception": "sqlalchemy.exc.OperationalError: could not connect to server"
}
```

### 3. **security.log** - Eventos de Seguridad
- **Contenido**: Eventos de autenticación, autorización y seguridad
- **Rotación**: Diaria (a medianoche)
- **Retención**: Últimos 30 días
- **Uso**: Auditoría de seguridad y cumplimiento

**Eventos registrados:**
- ✅ Login exitoso
- ❌ Login fallido
- 🔄 Refresh de tokens
- 🚪 Logout
- 🔑 Rotación de claves JWKS
- ⚠️ Intentos de acceso no autorizado

**Ejemplo de entrada:**
```json
{
  "timestamp": "2025-01-20T15:30:45.123456Z",
  "level": "INFO",
  "logger": "security",
  "message": "Login exitoso: usuario@grupoflesan.com",
  "trace_id": "550e8400-e29b-41d4-a716-446655440000",
  "event": "login_success",
  "user_id": "123e4567-e89b-12d3-a456-426614174000",
  "email": "usuario@grupoflesan.com",
  "session_id": "abc123-session-id",
  "ip": "192.168.1.100",
  "user_agent": "Mozilla/5.0 ...",
  "provider": "google"
}
```

## 🔍 Consultar Logs

### Logs en Tiempo Real
```bash
# Ver logs generales en tiempo real
tail -f logs/app.log

# Ver solo errores
tail -f logs/error.log

# Ver logs de seguridad
tail -f logs/security.log
```

### Filtrar Logs por Evento

```bash
# Buscar todos los logins exitosos
grep "login_success" logs/security.log

# Buscar logins fallidos
grep "login_failed" logs/security.log

# Buscar por usuario específico
grep "usuario@grupoflesan.com" logs/security.log

# Buscar por IP
grep "192.168.1.100" logs/security.log

# Buscar errores en un rango de tiempo
grep "2025-01-20T15:" logs/error.log
```

### Analizar Logs con jq (JSON Query)

```bash
# Ver solo mensajes de error
cat logs/error.log | jq -r '.message'

# Contar logins por usuario
cat logs/security.log | jq -r 'select(.event=="login_success") | .email' | sort | uniq -c

# Ver últimos 10 eventos de seguridad
tail -n 10 logs/security.log | jq '.'

# Filtrar por nivel de log
cat logs/app.log | jq 'select(.level=="ERROR")'

# Ver latencias mayores a 1 segundo
cat logs/app.log | jq 'select(.latency > 1.0)'
```

## 📊 Eventos de Seguridad Registrados

### Login
- **Evento**: `login_success` / `login_failed`
- **Campos**: email, user_id, session_id, ip, user_agent, provider

### Refresh Token
- **Evento**: `token_refresh`
- **Campos**: user_id, session_id, ip

### Logout
- **Evento**: `logout`
- **Campos**: user_id, session_id, ip

### Acceso Denegado
- **Evento**: `access_denied`
- **Campos**: resource, reason, ip

## 🔐 Logs para Auditoría y Cumplimiento

Los logs de seguridad (`security.log`) están diseñados para cumplir con requisitos de auditoría:

- ✅ **Retención de 30 días** - Cumple con requisitos mínimos de auditoría
- ✅ **Formato JSON estructurado** - Fácil de procesar y analizar
- ✅ **Información completa** - Usuario, IP, timestamp, acción
- ✅ **Inmutabilidad** - Los logs no se modifican, solo rotan
- ✅ **Trazabilidad** - Cada evento tiene trace_id único

## 🛠️ Configuración

### Modificar Nivel de Log

Edita el archivo `.env`:

```env
# Niveles: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL=INFO
```

### Cambiar Parámetros de Rotación

Edita `app/core/logger.py`:

```python
# Rotación por tamaño (logs generales)
file_handler = RotatingFileHandler(
    logs_dir / "app.log",
    maxBytes=10 * 1024 * 1024,  # 10 MB - puedes cambiar esto
    backupCount=5,               # Número de archivos a mantener
    encoding="utf-8"
)

# Rotación por tiempo (logs de seguridad)
security_handler = TimedRotatingFileHandler(
    logs_dir / "security.log",
    when="midnight",             # Puede ser: S, M, H, D, W0-W6, midnight
    interval=1,
    backupCount=30,              # Días a mantener
    encoding="utf-8"
)
```

## 📈 Monitoreo y Alertas

### Monitoreo Manual

```bash
# Contar errores en la última hora
grep "$(date -u +%Y-%m-%dT%H)" logs/error.log | wc -l

# Ver IPs con intentos fallidos de login
grep "login_failed" logs/security.log | jq -r '.ip' | sort | uniq -c | sort -rn
```

### Integración con Herramientas

Los logs en formato JSON se pueden integrar fácilmente con:

- **ELK Stack** (Elasticsearch, Logstash, Kibana)
- **Grafana Loki**
- **Datadog**
- **Splunk**
- **CloudWatch** (AWS)
- **Application Insights** (Azure)

### Ejemplo de Configuración con Filebeat (ELK)

```yaml
# filebeat.yml
filebeat.inputs:
- type: log
  enabled: true
  paths:
    - /path/to/logs/security.log
  json.keys_under_root: true
  json.add_error_key: true
  fields:
    service: auth-server
    environment: production
```

## ⚠️ Importante

- ❌ **NO subir logs al repositorio** - Ya están en `.gitignore`
- ✅ **Rotar logs regularmente** - Configurado automáticamente
- ✅ **Monitorear espacio en disco** - Los logs pueden crecer rápido
- ✅ **Backup de logs de seguridad** - Considerar backup externo para auditoría
- ✅ **Proteger archivos de logs** - Configurar permisos apropiados en producción

## 🔧 Solución de Problemas

### Los logs no se están guardando

1. Verificar que el directorio `logs/` existe y tiene permisos de escritura
2. Verificar que `setup_logging()` se llama en `main.py`
3. Revisar permisos del usuario que ejecuta la aplicación

### Los logs ocupan mucho espacio

1. Reducir el número de archivos de backup en `backupCount`
2. Reducir el tamaño máximo en `maxBytes`
3. Implementar un script de limpieza automática

### No veo logs de seguridad

1. Verificar que estás usando el logger correcto: `logging.getLogger("security")`
2. Verificar el nivel de log en `.env`
3. Comprobar que hay eventos de seguridad ocurriendo

## 📚 Recursos Adicionales

- [Documentación oficial de logging de Python](https://docs.python.org/3/library/logging.html)
- [Logging Handlers](https://docs.python.org/3/library/logging.handlers.html)
- [jq Manual](https://stedolan.github.io/jq/manual/)
