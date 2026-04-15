import requests
import pandas as pd
from datetime import datetime, timedelta
from loguru import logger
from sqlalchemy import and_

from data.database import db
from data.models import StockPrice, CollectionLog
from config.settings import (
    WATCHLIST,
    HISTORICAL_PERIOD_DAYS,
    CANDLE_INTERVAL,
)


class StockCollector:
    """Coleta dados de ações da B3 via Yahoo Direct + BRAPI backup."""

    # Headers de navegador para não ser bloqueado
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )
    }

    def __init__(self):
        self.watchlist = WATCHLIST
        logger.info(
            f"Coletor inicializado com {len(self.watchlist)} ações"
        )

    # ==================================================
    # FONTE 1: YAHOO FINANCE API (direta, sem yfinance)
    # ==================================================

    def _fetch_yahoo(
        self,
        ticker: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """
        Busca dados via Yahoo Finance API direta.
        """
        try:
            # Converte datas para timestamp Unix
            start_ts = int(
                datetime.strptime(start_date, "%Y-%m-%d").timestamp()
            )
            end_ts = int(
                datetime.strptime(end_date, "%Y-%m-%d").timestamp()
            )

            url = (
                f"https://query1.finance.yahoo.com"
                f"/v8/finance/chart/{ticker}"
            )
            params = {
                "period1": start_ts,
                "period2": end_ts,
                "interval": "1d",
            }

            response = requests.get(
                url,
                params=params,
                headers=self.HEADERS,
                timeout=15,
            )

            if response.status_code != 200:
                logger.warning(
                    f"{ticker} Yahoo: HTTP {response.status_code}"
                )
                return pd.DataFrame()

            data = response.json()

            # Valida resposta
            chart = data.get("chart", {})
            result = chart.get("result")

            if not result:
                error = chart.get("error", {})
                logger.warning(
                    f"{ticker} Yahoo: {error.get('description', 'Sem dados')}"
                )
                return pd.DataFrame()

            result = result[0]
            timestamps = result.get("timestamp")
            quotes = result.get("indicators", {}).get("quote", [{}])[0]

            if not timestamps:
                return pd.DataFrame()

            df = pd.DataFrame({
                "date": pd.to_datetime(timestamps, unit="s"),
                "open": quotes.get("open"),
                "high": quotes.get("high"),
                "low": quotes.get("low"),
                "close": quotes.get("close"),
                "volume": quotes.get("volume"),
            })

            # Limpa
            df["date"] = df["date"].dt.date
            df = df.dropna()

            # Arredonda valores
            for col in ["open", "high", "low", "close"]:
                df[col] = df[col].round(2)

            df["volume"] = df["volume"].astype(int)
            df["ticker"] = ticker

            logger.info(
                f"{ticker} Yahoo: ✅ {len(df)} registros"
            )
            return df

        except Exception as e:
            logger.warning(f"{ticker} Yahoo: ❌ {e}")
            return pd.DataFrame()

    # ==================================================
    # FONTE 2: BRAPI (backup - API brasileira)
    # ==================================================
    def _fetch_brapi(
        self,
        ticker: str,
        days: int = 365,
    ) -> pd.DataFrame:
        """
        Busca dados via BRAPI (API brasileira gratuita).
        Usado como backup se Yahoo falhar.
        """
        try:
            # Remove o .SA do ticker para a BRAPI
            clean_ticker = ticker.replace(".SA", "")

            # Define range baseado nos dias
            if days <= 5:
                range_str = "5d"
            elif days <= 30:
                range_str = "1mo"
            elif days <= 90:
                range_str = "3mo"
            elif days <= 180:
                range_str = "6mo"
            elif days <= 365:
                range_str = "1y"
            else:
                range_str = "2y"

            url = f"https://brapi.dev/api/quote/{clean_ticker}"
            params = {
                "range": range_str,
                "interval": "1d",
                "fundamental": "false",
            }

            response = requests.get(
                url,
                params=params,
                timeout=15,
            )

            if response.status_code != 200:
                logger.warning(
                    f"{ticker} BRAPI: HTTP {response.status_code}"
                )
                return pd.DataFrame()

            data = response.json()
            results = data.get("results", [])

            if not results:
                logger.warning(f"{ticker} BRAPI: Sem resultados")
                return pd.DataFrame()

            prices = results[0].get("historicalDataPrice", [])

            if not prices:
                logger.warning(f"{ticker} BRAPI: Sem histórico")
                return pd.DataFrame()

            df = pd.DataFrame(prices)

            # Converte timestamp para date
            df["date"] = pd.to_datetime(
                df["date"], unit="s"
            ).dt.date

            # Garante colunas corretas
            required = ["date", "open", "high", "low", "close", "volume"]
            for col in required:
                if col not in df.columns:
                    logger.warning(
                        f"{ticker} BRAPI: Coluna '{col}' faltando"
                    )
                    return pd.DataFrame()

            df = df[required].copy()
            df = df.dropna()

            # Arredonda
            for col in ["open", "high", "low", "close"]:
                df[col] = df[col].round(2)

            df["volume"] = df["volume"].astype(int)
            df["ticker"] = ticker

            logger.info(
                f"{ticker} BRAPI: ✅ {len(df)} registros"
            )
            return df

        except Exception as e:
            logger.warning(f"{ticker} BRAPI: ❌ {e}")
            return pd.DataFrame()

    # ==================================================
    # MÉTODO PRINCIPAL: tenta Yahoo, depois BRAPI
    # ==================================================
    def fetch_ticker(
        self,
        ticker: str,
        start_date: str = None,
        end_date: str = None,
    ) -> pd.DataFrame:
        """
        Busca dados de UMA ação.
        Tenta Yahoo primeiro, BRAPI como fallback.
        """
        if not start_date:
            start_date = (
                datetime.now() - timedelta(days=HISTORICAL_PERIOD_DAYS)
            ).strftime("%Y-%m-%d")

        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        logger.info(
            f"Buscando {ticker}: {start_date} até {end_date}"
        )

        # Tenta Yahoo primeiro (sem limite de requisições)
        df = self._fetch_yahoo(ticker, start_date, end_date)

        # Se falhou, tenta BRAPI como backup
        if df.empty:
            logger.info(
                f"{ticker}: Yahoo falhou, tentando BRAPI..."
            )
            # Calcula dias para a BRAPI
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            days = (datetime.now() - start_dt).days
            df = self._fetch_brapi(ticker, days=days)

        # Se ambos falharam
        if df.empty:
            logger.error(
                f"{ticker}: ❌ Todas as fontes falharam!"
            )

        return df

    # ==================================================
    # SALVAR NO BANCO
    # ==================================================
    def save_to_db(self, df: pd.DataFrame, ticker: str) -> int:
        """Salva DataFrame no banco, evitando duplicatas."""
        if df.empty:
            return 0

        new_records = 0

        with db.get_session() as session:
            for _, row in df.iterrows():
                exists = session.query(StockPrice).filter(
                    and_(
                        StockPrice.ticker == ticker,
                        StockPrice.date == row["date"],
                    )
                ).first()

                if not exists:
                    price = StockPrice(
                        ticker=ticker,
                        date=row["date"],
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=int(row["volume"]),
                    )
                    session.add(price)
                    new_records += 1

            log = CollectionLog(
                ticker=ticker,
                records_collected=new_records,
                status="success",
                message=f"{new_records} novos registros",
            )
            session.add(log)

        logger.info(
            f"{ticker}: {new_records} novos registros salvos"
        )
        return new_records

    # ==================================================
    # COLETA COMPLETA (TODAS AS AÇÕES)
    # ==================================================
    def collect_all(
        self,
        start_date: str = None,
        end_date: str = None,
    ) -> dict:
        """Coleta dados de TODAS as ações da watchlist."""
        logger.info("=" * 50)
        logger.info("INICIANDO COLETA COMPLETA")
        logger.info(f"Ações: {len(self.watchlist)}")
        logger.info("=" * 50)

        results = {}
        total_new = 0

        for ticker in self.watchlist:
            try:
                df = self.fetch_ticker(
                    ticker, start_date, end_date
                )
                new_records = self.save_to_db(df, ticker)

                results[ticker] = {
                    "status": "success",
                    "fetched": len(df),
                    "new_records": new_records,
                }
                total_new += new_records

            except Exception as e:
                results[ticker] = {
                    "status": "error",
                    "message": str(e),
                }

                with db.get_session() as session:
                    log = CollectionLog(
                        ticker=ticker,
                        records_collected=0,
                        status="error",
                        message=str(e),
                    )
                    session.add(log)

                logger.error(f"{ticker}: FALHA - {e}")

        logger.info("=" * 50)
        logger.info("COLETA FINALIZADA")
        logger.info(f"Total de novos registros: {total_new}")
        logger.info("=" * 50)

        return results

    # ==================================================
    # ATUALIZAÇÃO INCREMENTAL
    # ==================================================

    def update_ticker(self, ticker: str) -> int:
        """Busca apenas dados NOVOS desde a última coleta."""
        with db.get_session() as session:
            latest = (
                session.query(StockPrice.date)
                .filter(StockPrice.ticker == ticker)
                .order_by(StockPrice.date.desc())
                .first()
            )

        if latest:
            start_date = (
                latest[0] + timedelta(days=1)
            ).strftime("%Y-%m-%d")
            logger.info(
                f"{ticker}: Atualizando desde {start_date}"
            )
        else:
            start_date = (
                datetime.now() - timedelta(
                    days=HISTORICAL_PERIOD_DAYS
                )
            ).strftime("%Y-%m-%d")
            logger.info(
                f"{ticker}: Sem dados, coletando desde {start_date}"
            )

        df = self.fetch_ticker(ticker, start_date=start_date)
        return self.save_to_db(df, ticker)

    def update_all(self) -> dict:
        """Atualização incremental de TODAS as ações."""
        logger.info("=" * 50)
        logger.info("ATUALIZAÇÃO INCREMENTAL")
        logger.info("=" * 50)

        results = {}
        total_new = 0

        for ticker in self.watchlist:
            try:
                new_records = self.update_ticker(ticker)
                results[ticker] = {
                    "status": "success",
                    "new_records": new_records,
                }
                total_new += new_records

            except Exception as e:
                results[ticker] = {
                    "status": "error",
                    "message": str(e),
                }
                logger.error(f"{ticker}: FALHA - {e}")

        logger.info(f"Total novos: {total_new}")
        return results

    # ==================================================
    # CONSULTAS
    # ==================================================
    def get_prices(
        self,
        ticker: str,
        days: int = 90,
    ) -> pd.DataFrame:
        """Retorna os últimos N dias de preços."""
        start_date = (
            datetime.now() - timedelta(days=days)
        ).date()

        with db.get_session() as session:
            records = (
                session.query(StockPrice)
                .filter(
                    and_(
                        StockPrice.ticker == ticker,
                        StockPrice.date >= start_date,
                    )
                )
                .order_by(StockPrice.date.asc())
                .all()
            )

            if not records:
                return pd.DataFrame()

            data = [
                {
                    "date": r.date,
                    "open": r.open,
                    "high": r.high,
                    "low": r.low,
                    "close": r.close,
                    "volume": r.volume,
                    "ticker": r.ticker,
                }
                for r in records
            ]

        df = pd.DataFrame(data)
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        return df

    def get_all_prices(self, days: int = 90) -> dict:
        """Retorna preços de TODAS as ações."""
        all_data = {}
        for ticker in self.watchlist:
            df = self.get_prices(ticker, days)
            if not df.empty:
                all_data[ticker] = df
        return all_data

    def get_latest_price(self, ticker: str) -> dict:
        """Retorna o último preço disponível."""
        with db.get_session() as session:
            record = (
                session.query(StockPrice)
                .filter(StockPrice.ticker == ticker)
                .order_by(StockPrice.date.desc())
                .first()
            )

            if not record:
                return {}

            return {
                "ticker": record.ticker,
                "date": record.date,
                "open": record.open,
                "high": record.high,
                "low": record.low,
                "close": record.close,
                "volume": record.volume,
            }

    def get_database_summary(self) -> pd.DataFrame:
        """Resumo do banco de dados."""
        from sqlalchemy import func

        with db.get_session() as session:
            summary = (
                session.query(
                    StockPrice.ticker,
                    func.count(StockPrice.id).label("total_records"),
                    func.min(StockPrice.date).label("first_date"),
                    func.max(StockPrice.date).label("last_date"),
                    func.max(StockPrice.close).label("max_close"),
                    func.min(StockPrice.close).label("min_close"),
                )
                .group_by(StockPrice.ticker)
                .order_by(StockPrice.ticker)
                .all()
            )

            data = [
                {
                    "ticker": s.ticker,
                    "total_records": s.total_records,
                    "first_date": s.first_date,
                    "last_date": s.last_date,
                    "max_close": s.max_close,
                    "min_close": s.min_close,
                }
                for s in summary
            ]

        return pd.DataFrame(data)