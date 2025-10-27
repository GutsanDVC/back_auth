"""Repositorio para AuditLog utilizando SQL crudo"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.users.entities import AuditLog, AuditAction


class AuditLogRepository:
    """Repositorio para operaciones de AuditLog con SQL crudo"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.schema = settings.DB_ESQUEMA
    
    async def create(self, audit_log: AuditLog) -> AuditLog:
        """Crea un nuevo log de auditoría"""
        query = text(
            f"""
            INSERT INTO {self.schema}.audit_logs (
                id, user_id, action, ip, user_agent, meta, created_at
            )
            VALUES (
                :id, :user_id, :action, :ip, :user_agent, :meta, :created_at
            )
            RETURNING
                id, user_id, action, ip, user_agent, meta, created_at
            """
        )

        params = {
            "id": audit_log.id,
            "user_id": audit_log.user_id,
            "action": audit_log.action.name,
            "ip": audit_log.ip,
            "user_agent": audit_log.user_agent,
            "meta": audit_log.meta,
            "created_at": audit_log.created_at,
        }

        result = await self.session.execute(query, params)
        row = result.mappings().one()
        return self._row_to_entity(row)
    
    async def get_by_id(self, log_id: UUID) -> Optional[AuditLog]:
        """Obtiene un log de auditoría por ID"""
        query = text(
            f"""
            SELECT id, user_id, action, ip, user_agent, meta, created_at
            FROM {self.schema}.audit_logs
            WHERE id = :log_id
            """
        )

        result = await self.session.execute(query, {"log_id": log_id})
        row = result.mappings().one_or_none()
        return self._row_to_entity(row) if row else None
    
    async def get_by_user_id(
        self, 
        user_id: UUID, 
        limit: int = 100, 
        offset: int = 0,
        action_filter: Optional[AuditAction] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[AuditLog]:
        """Obtiene logs de auditoría por usuario con filtros"""
        conditions = ["user_id = :user_id"]
        params = {
            "user_id": user_id,
            "limit": limit,
            "offset": offset,
        }

        if action_filter:
            conditions.append("action = :action")
            params["action"] = action_filter.name

        if start_date:
            conditions.append("created_at >= :start_date")
            params["start_date"] = start_date

        if end_date:
            conditions.append("created_at <= :end_date")
            params["end_date"] = end_date

        where_clause = " AND ".join(conditions)

        query = text(
            f"""
            SELECT id, user_id, action, ip, user_agent, meta, created_at
            FROM {self.schema}.audit_logs
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT :limit
            OFFSET :offset
            """
        )

        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def get_recent_logs(
        self, 
        limit: int = 100,
        action_filter: Optional[AuditAction] = None,
        hours_back: int = 24
    ) -> List[AuditLog]:
        """Obtiene logs recientes del sistema"""
        start_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        
        conditions = ["created_at >= :start_time"]
        params = {
            "start_time": start_time,
            "limit": limit,
        }

        if action_filter:
            conditions.append("action = :action")
            params["action"] = action_filter.value

        where_clause = " AND ".join(conditions)

        query = text(
            f"""
            SELECT id, user_id, action, ip, user_agent, meta, created_at
            FROM {self.schema}.audit_logs
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT :limit
            """
        )

        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def get_failed_login_attempts(
        self, 
        ip: str, 
        hours_back: int = 1
    ) -> int:
        """Cuenta intentos de login fallidos desde una IP en las últimas horas"""
        start_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        
        # Nota: Esto requeriría un campo adicional para distinguir éxito/fallo
        # Por ahora, contamos todos los intentos de login
        query = text(
            f"""
            SELECT COUNT(id) AS total
            FROM {self.schema}.audit_logs
            WHERE action = :action
              AND ip = :ip
              AND created_at >= :start_time
            """
        )

        params = {
            "action": AuditAction.LOGIN.name,
            "ip": ip,
            "start_time": start_time,
        }

        result = await self.session.execute(query, params)
        return result.scalar_one() or 0
    
    async def get_user_login_history(
        self, 
        user_id: UUID, 
        limit: int = 50
    ) -> List[AuditLog]:
        """Obtiene el historial de logins de un usuario"""
        query = text(
            f"""
            SELECT id, user_id, action, ip, user_agent, meta, created_at
            FROM {self.schema}.audit_logs
            WHERE user_id = :user_id
              AND action = :action
            ORDER BY created_at DESC
            LIMIT :limit
            """
        )

        params = {
            "user_id": user_id,
            "action": AuditAction.LOGIN.name,
            "limit": limit,
        }

        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def get_security_events(
        self, 
        start_date: datetime,
        end_date: datetime,
        limit: int = 1000
    ) -> List[AuditLog]:
        """Obtiene eventos de seguridad en un rango de fechas"""
        security_actions = [
            AuditAction.LOGIN,
            AuditAction.LOGOUT,
            AuditAction.REVOKE
        ]
        
        actions_values = [action.name for action in security_actions]

        placeholders = ", ".join(
            f":action_{index}" for index in range(len(actions_values))
        ) or "NULL"

        query = text(
            f"""
            SELECT id, user_id, action, ip, user_agent, meta, created_at
            FROM {self.schema}.audit_logs
            WHERE action IN ({placeholders})
              AND created_at >= :start_date
              AND created_at <= :end_date
            ORDER BY created_at DESC
            LIMIT :limit
            """
        )

        params = {
            **{f"action_{index}": value for index, value in enumerate(actions_values)},
            "start_date": start_date,
            "end_date": end_date,
            "limit": limit,
        }

        result = await self.session.execute(query, params)
        rows = result.mappings().all()
        return [self._row_to_entity(row) for row in rows]
    
    async def cleanup_old_logs(self, days_to_keep: int = 90) -> int:
        """Elimina logs antiguos para mantener la base de datos limpia"""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        
        # En lugar de eliminar, podríamos archivar en otra tabla
        # Por ahora, mantenemos todos los logs de seguridad críticos
        critical_actions = [AuditAction.LOGIN, AuditAction.LOGOUT]
        
        actions_values = [action.name for action in critical_actions]
        placeholders = ", ".join(
            f":critical_{index}" for index in range(len(actions_values))
        ) or "NULL"

        query = text(
            f"""
            DELETE FROM {self.schema}.audit_logs
            WHERE created_at < :cutoff_date
              AND action NOT IN ({placeholders})
            """
        )

        params = {
            "cutoff_date": cutoff_date,
            **{f"critical_{index}": value for index, value in enumerate(actions_values)},
        }

        result = await self.session.execute(query, params)
        return result.rowcount
    
    async def get_action_statistics(
        self, 
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """Obtiene estadísticas de acciones en un período"""
        query = text(
            f"""
            SELECT action, COUNT(id) AS count
            FROM {self.schema}.audit_logs
            WHERE created_at >= :start_date
              AND created_at <= :end_date
            GROUP BY action
            """
        )

        result = await self.session.execute(query, {
            "start_date": start_date,
            "end_date": end_date,
        })
        rows = result.mappings().all()

        return {row["action"]: row["count"] for row in rows}
    
    def _row_to_entity(self, row) -> AuditLog:
        """Convierte un registro SQL a entidad de dominio"""
        raw_action = row["action"]
        if isinstance(raw_action, str) and raw_action in AuditAction.__members__:
            action = AuditAction[raw_action]
        elif isinstance(raw_action, str):
            action = AuditAction(raw_action.lower())
        else:
            action = AuditAction(raw_action)

        return AuditLog(
            id=row["id"],
            user_id=row["user_id"],
            action=action,
            ip=row["ip"],
            user_agent=row["user_agent"],
            meta=row["meta"],
            created_at=row["created_at"],
        )
