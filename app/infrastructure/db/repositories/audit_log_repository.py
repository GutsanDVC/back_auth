"""Repositorio para AuditLog"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.users.entities import AuditLog, AuditAction
from app.infrastructure.db.models import AuditLogModel


class AuditLogRepository:
    """Repositorio para operaciones de AuditLog"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, audit_log: AuditLog) -> AuditLog:
        """Crea un nuevo log de auditoría"""
        model = AuditLogModel(
            id=audit_log.id,
            user_id=audit_log.user_id,
            action=audit_log.action,
            ip=audit_log.ip,
            user_agent=audit_log.user_agent,
            meta=audit_log.meta,
            created_at=audit_log.created_at
        )
        
        self.session.add(model)
        await self.session.flush()
        
        return self._model_to_entity(model)
    
    async def get_by_id(self, log_id: UUID) -> Optional[AuditLog]:
        """Obtiene un log de auditoría por ID"""
        stmt = select(AuditLogModel).where(AuditLogModel.id == log_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()
        
        return self._model_to_entity(model) if model else None
    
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
        stmt = select(AuditLogModel).where(AuditLogModel.user_id == user_id)
        
        if action_filter:
            stmt = stmt.where(AuditLogModel.action == action_filter)
        
        if start_date:
            stmt = stmt.where(AuditLogModel.created_at >= start_date)
        
        if end_date:
            stmt = stmt.where(AuditLogModel.created_at <= end_date)
        
        stmt = stmt.order_by(desc(AuditLogModel.created_at)).limit(limit).offset(offset)
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def get_recent_logs(
        self, 
        limit: int = 100,
        action_filter: Optional[AuditAction] = None,
        hours_back: int = 24
    ) -> List[AuditLog]:
        """Obtiene logs recientes del sistema"""
        start_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        
        stmt = select(AuditLogModel).where(AuditLogModel.created_at >= start_time)
        
        if action_filter:
            stmt = stmt.where(AuditLogModel.action == action_filter)
        
        stmt = stmt.order_by(desc(AuditLogModel.created_at)).limit(limit)
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def get_failed_login_attempts(
        self, 
        ip: str, 
        hours_back: int = 1
    ) -> int:
        """Cuenta intentos de login fallidos desde una IP en las últimas horas"""
        start_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        
        # Nota: Esto requeriría un campo adicional para distinguir éxito/fallo
        # Por ahora, contamos todos los intentos de login
        stmt = select(func.count(AuditLogModel.id)).where(
            AuditLogModel.action == AuditAction.LOGIN,
            AuditLogModel.ip == ip,
            AuditLogModel.created_at >= start_time
        )
        
        result = await self.session.execute(stmt)
        return result.scalar() or 0
    
    async def get_user_login_history(
        self, 
        user_id: UUID, 
        limit: int = 50
    ) -> List[AuditLog]:
        """Obtiene el historial de logins de un usuario"""
        stmt = select(AuditLogModel).where(
            AuditLogModel.user_id == user_id,
            AuditLogModel.action == AuditAction.LOGIN
        ).order_by(desc(AuditLogModel.created_at)).limit(limit)
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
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
        
        stmt = select(AuditLogModel).where(
            AuditLogModel.action.in_(security_actions),
            AuditLogModel.created_at >= start_date,
            AuditLogModel.created_at <= end_date
        ).order_by(desc(AuditLogModel.created_at)).limit(limit)
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        return [self._model_to_entity(model) for model in models]
    
    async def cleanup_old_logs(self, days_to_keep: int = 90) -> int:
        """Elimina logs antiguos para mantener la base de datos limpia"""
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        
        # En lugar de eliminar, podríamos archivar en otra tabla
        # Por ahora, mantenemos todos los logs de seguridad críticos
        critical_actions = [AuditAction.LOGIN, AuditAction.LOGOUT]
        
        stmt = select(AuditLogModel).where(
            AuditLogModel.created_at < cutoff_date,
            ~AuditLogModel.action.in_(critical_actions)
        )
        
        result = await self.session.execute(stmt)
        models = result.scalars().all()
        
        count = len(models)
        for model in models:
            await self.session.delete(model)
        
        return count
    
    async def get_action_statistics(
        self, 
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """Obtiene estadísticas de acciones en un período"""
        stmt = select(
            AuditLogModel.action,
            func.count(AuditLogModel.id).label('count')
        ).where(
            AuditLogModel.created_at >= start_date,
            AuditLogModel.created_at <= end_date
        ).group_by(AuditLogModel.action)
        
        result = await self.session.execute(stmt)
        rows = result.all()
        
        return {row.action.value: row.count for row in rows}
    
    def _model_to_entity(self, model: AuditLogModel) -> AuditLog:
        """Convierte un modelo SQLAlchemy a entidad de dominio"""
        return AuditLog(
            id=model.id,
            user_id=model.user_id,
            action=model.action,
            ip=model.ip,
            user_agent=model.user_agent,
            meta=model.meta,
            created_at=model.created_at
        )
