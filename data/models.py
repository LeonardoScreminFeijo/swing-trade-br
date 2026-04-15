# Modelos/tabelas do banco

# data/models.py

from sqlalchemy import (
    Column,
    Integer,
    Float,
    String,
    Date,
    DateTime,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime

Base = declarative_base()


class StockPrice(Base):
    """
    Tabela principal: preços diários das ações (OHLCV)
    Cada linha = 1 candle diário de 1 ação
    """
    __tablename__ = "stock_prices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String(15), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Integer)
    updated_at = Column(DateTime, default=datetime.now)

    # Impede duplicatas: mesmo ticker + mesma data
    __table_args__ = (
        UniqueConstraint("ticker", "date", name="uq_ticker_date"),
    )

    def __repr__(self):
        return (
            f"<StockPrice(ticker={self.ticker}, "
            f"date={self.date}, close={self.close})>"
        )


class CollectionLog(Base):
    """
    Tabela de log: registra cada coleta realizada
    Útil para saber quando foi a última atualização
    """
    __tablename__ = "collection_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticker = Column(String(15), nullable=False)
    records_collected = Column(Integer, default=0)
    status = Column(String(20))  # "success" ou "error"
    message = Column(String(500))
    collected_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return (
            f"<CollectionLog(ticker={self.ticker}, "
            f"status={self.status})>"
        )