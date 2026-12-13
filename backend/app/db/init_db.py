from sqlalchemy import text

from app.db.session import get_engine
from app.models.entities import Base


async def init_db() -> None:
    """Create the pgvector extension and all SQLAlchemy tables if reachable."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
