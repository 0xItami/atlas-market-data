from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from atlas.db.models import MarketEventRecord
from atlas.domain.market_data import MarketEvent


class SQLAlchemyMarketEventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, event: MarketEvent) -> bool:
        statement = (
            insert(MarketEventRecord)
            .values(**event.model_dump(mode="python"))
            .on_conflict_do_nothing()
            .returning(MarketEventRecord.event_id)
        )
        result = await self._session.execute(statement)
        await self._session.commit()
        return result.scalar_one_or_none() is not None

    async def recent(self, symbol: str, *, limit: int) -> list[MarketEvent]:
        statement = (
            select(MarketEventRecord)
            .where(MarketEventRecord.symbol == symbol)
            .order_by(MarketEventRecord.occurred_at.desc())
            .limit(limit)
        )
        records = (await self._session.scalars(statement)).all()
        return [self._to_domain(record) for record in records]

    async def latest(self, *, limit: int) -> list[MarketEvent]:
        statement = (
            select(MarketEventRecord).order_by(MarketEventRecord.occurred_at.desc()).limit(limit)
        )
        records = (await self._session.scalars(statement)).all()
        return [self._to_domain(record) for record in records]

    @staticmethod
    def _to_domain(record: MarketEventRecord) -> MarketEvent:
        return MarketEvent.model_validate(
            {
                column.name: getattr(record, column.name)
                for column in MarketEventRecord.__table__.columns
            }
        )
