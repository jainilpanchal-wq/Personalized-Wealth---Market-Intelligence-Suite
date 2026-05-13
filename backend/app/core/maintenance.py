"""
Database maintenance tasks for log retention and partition management.

This module provides utilities for:
1. Dropping old table partitions (log retention)
2. Creating new partitions ahead of time
3. Monitoring partition health

Scheduled via Celery Beat to run daily at midnight UTC.
"""
import re
from datetime import datetime, timedelta
from typing import List

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db

logger = structlog.get_logger(__name__)


# ============================================================
# Partition Management
# ============================================================

async def drop_old_partitions(
    days: int = 7,
    dry_run: bool = False,
) -> List[str]:
    """
    Drop table partitions older than the specified number of days.
    
    This implements log retention by removing old weekly partitions from
    analysis_sessions and agent_executions tables.
    
    Args:
        days: Drop partitions with data older than this many days (default: 7)
        dry_run: If True, only log what would be dropped without actually dropping
    
    Returns:
        List of partition names that were dropped (or would be dropped in dry_run mode)
    
    Example:
        >>> await drop_old_partitions(days=7, dry_run=False)
        ['analysis_sessions_y2026w18', 'agent_executions_y2026w18']
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    dropped_partitions: List[str] = []
    
    logger.info(
        "Starting partition cleanup",
        cutoff_date=cutoff_date.isoformat(),
        retention_days=days,
        dry_run=dry_run,
    )
    
    async for db in get_db():
        try:
            # Get list of all partitions for our tables
            partitions = await _list_partitions(db, [
                'analysis_sessions',
                'agent_executions',
            ])
            
            for partition in partitions:
                # Parse partition name to extract date range
                # Format: {table}_y{year}w{week}
                # Example: analysis_sessions_y2026w18
                match = re.match(r'(.+)_y(\d{4})w(\d{2})$', partition['partition_name'])
                if not match:
                    logger.warning(
                        "Skipping partition with unexpected name format",
                        partition_name=partition['partition_name'],
                    )
                    continue
                
                table_name, year_str, week_str = match.groups()
                year = int(year_str)
                week = int(week_str)
                
                # Calculate the start date of this partition's week
                # ISO week date: year, week number, day of week (1=Monday, 7=Sunday)
                # We use day 7 (Sunday) as the start of our weeks
                partition_start = datetime.strptime(
                    f'{year}-W{week:02d}-7',
                    '%Y-W%W-%w'
                )
                
                # Check if partition is older than cutoff
                if partition_start < cutoff_date:
                    if dry_run:
                        logger.info(
                            "Would drop partition (dry run)",
                            partition_name=partition['partition_name'],
                            partition_start=partition_start.isoformat(),
                            age_days=(datetime.utcnow() - partition_start).days,
                        )
                    else:
                        await _drop_partition(db, partition['partition_name'])
                        logger.info(
                            "Dropped old partition",
                            partition_name=partition['partition_name'],
                            partition_start=partition_start.isoformat(),
                            age_days=(datetime.utcnow() - partition_start).days,
                        )
                    
                    dropped_partitions.append(partition['partition_name'])
            
            await db.commit()
            
        except Exception as exc:
            logger.error(
                "Partition cleanup failed",
                error=str(exc),
            )
            await db.rollback()
            raise
        
        break  # Only need one db session
    
    logger.info(
        "Partition cleanup completed",
        dropped_count=len(dropped_partitions),
        dropped_partitions=dropped_partitions,
    )
    
    return dropped_partitions


async def create_future_partitions(
    weeks_ahead: int = 4,
) -> List[str]:
    """
    Create partitions for future weeks to ensure data can be inserted.
    
    This should be run periodically (e.g., weekly) to ensure partitions
    exist for upcoming data.
    
    Args:
        weeks_ahead: Number of weeks ahead to create partitions for (default: 4)
    
    Returns:
        List of partition names that were created
    
    Example:
        >>> await create_future_partitions(weeks_ahead=4)
        ['analysis_sessions_y2026w23', 'agent_executions_y2026w23']
    """
    created_partitions: List[str] = []
    
    logger.info(
        "Creating future partitions",
        weeks_ahead=weeks_ahead,
    )
    
    async for db in get_db():
        try:
            now = datetime.utcnow()
            
            for table_name in ['analysis_sessions', 'agent_executions']:
                for week_offset in range(weeks_ahead + 1):
                    week_start = _get_week_start(now + timedelta(weeks=week_offset))
                    week_end = week_start + timedelta(days=7)
                    
                    partition_name = f"{table_name}_y{week_start.year}w{week_start.isocalendar()[1]:02d}"
                    
                    # Check if partition already exists
                    exists = await _partition_exists(db, partition_name)
                    if exists:
                        continue
                    
                    # Create partition
                    await db.execute(text(f"""
                        CREATE TABLE IF NOT EXISTS {partition_name}
                        PARTITION OF {table_name}
                        FOR VALUES FROM ('{week_start.isoformat()}') TO ('{week_end.isoformat()}')
                    """))
                    
                    created_partitions.append(partition_name)
                    logger.info(
                        "Created future partition",
                        partition_name=partition_name,
                        week_start=week_start.isoformat(),
                        week_end=week_end.isoformat(),
                    )
            
            await db.commit()
            
        except Exception as exc:
            logger.error(
                "Future partition creation failed",
                error=str(exc),
            )
            await db.rollback()
            raise
        
        break  # Only need one db session
    
    logger.info(
        "Future partition creation completed",
        created_count=len(created_partitions),
        created_partitions=created_partitions,
    )
    
    return created_partitions


async def get_partition_stats() -> dict:
    """
    Get statistics about current partitions.
    
    Returns a dict with partition counts, sizes, and age information.
    Useful for monitoring and alerting.
    
    Returns:
        Dict with keys: total_partitions, oldest_partition_age_days,
        newest_partition_age_days, total_size_mb
    """
    async for db in get_db():
        try:
            # Get partition count
            result = await db.execute(text("""
                SELECT 
                    COUNT(*) as partition_count,
                    pg_size_pretty(SUM(pg_total_relation_size(inhrelid::regclass))) as total_size
                FROM pg_inherits
                WHERE inhparent IN (
                    'analysis_sessions'::regclass,
                    'agent_executions'::regclass
                )
            """))
            row = result.fetchone()
            
            stats = {
                "total_partitions": row[0] if row else 0,
                "total_size": row[1] if row else "0 bytes",
            }
            
            logger.info("Partition stats retrieved", **stats)
            return stats
            
        except Exception as exc:
            logger.error("Failed to get partition stats", error=str(exc))
            return {
                "total_partitions": 0,
                "total_size": "unknown",
                "error": str(exc),
            }
        
        break  # Only need one db session


# ============================================================
# Helper Functions
# ============================================================

def _get_week_start(dt: datetime) -> datetime:
    """Get the Sunday (start of week) for a given datetime."""
    days_since_sunday = dt.weekday() + 1  # Monday=0, Sunday=6 -> +1 makes Sunday=0
    if days_since_sunday == 7:
        days_since_sunday = 0
    return (dt - timedelta(days=days_since_sunday)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


async def _list_partitions(
    db: AsyncSession,
    parent_tables: List[str],
) -> List[dict]:
    """
    List all partitions for the specified parent tables.
    
    Returns a list of dicts with keys: partition_name, parent_table
    """
    parent_table_list = ', '.join(f"'{t}'" for t in parent_tables)
    
    result = await db.execute(text(f"""
        SELECT 
            c.relname as partition_name,
            p.relname as parent_table
        FROM pg_inherits i
        JOIN pg_class c ON i.inhrelid = c.oid
        JOIN pg_class p ON i.inhparent = p.oid
        WHERE p.relname IN ({parent_table_list})
        ORDER BY c.relname
    """))
    
    return [
        {"partition_name": row[0], "parent_table": row[1]}
        for row in result.fetchall()
    ]


async def _partition_exists(
    db: AsyncSession,
    partition_name: str,
) -> bool:
    """Check if a partition with the given name exists."""
    result = await db.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM pg_class WHERE relname = :partition_name
        )
    """), {"partition_name": partition_name})
    
    row = result.fetchone()
    return row[0] if row else False


async def _drop_partition(
    db: AsyncSession,
    partition_name: str,
) -> None:
    """Drop a partition table."""
    await db.execute(text(f"DROP TABLE IF EXISTS {partition_name}"))
    logger.debug("Partition dropped", partition_name=partition_name)
