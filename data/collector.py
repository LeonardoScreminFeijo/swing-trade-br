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
    # FONTE 1: YAHOO FINANCE API (direta)
    # ==================================================
    def _fetch_yahoo(
        self, ticker: str, start_date: str, end_date: str
    ) -> pd.DataFrame:
        try:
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
                url, params=params, headers=self.HEADERS, timeout=15
            )

            if response.status_code != 200:
                logger.warning(f"{ticker} Yahoo: HTTP {response.status_code}")
                return pd.DataFrame()

            data = response.json()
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

            df["date"] = df["date"].dt.date
            df = df.dropna()

            for col in ["open", "high", "low", "close"]:
                df[col] = df[col].round(2)

            df["volume"] = df["volume"].astype(int)
            df["ticker"] = ticker

            logger.info(f"{ticker} Yahoo: ✅ {len(df)} registros")
            return df

        except Exception as e:
            logger.warning(f"{ticker} Yahoo: ❌ {e}")
            return pd.DataFrame()

    # ==================================================
    # FONTE 2: BRAPI (backup)
    # ==================================================
    def _fetch_brapi(self, ticker: str, days: int = 365) -> pd.DataFrame:
        try:
            clean_ticker = ticker.replace(".SA", "")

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

            response = requests.get(url, params=params, timeout=15)

            if response.status_code != 200:
                logger.warning(f"{ticker} BRAPI: HTTP {response.status_code}")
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
            df["date"] = pd.to_datetime(df["date"], unit="s").dt.date

            required = ["date", "open", "high", "low", "close", "volume"]
            for col in required:
                if col not in df.columns:
                    logger.warning(f"{ticker} BRAPI: Coluna '{col}' faltando")
                    return pd.DataFrame()

            df = df[required].copy()
            df = df.dropna()

            for col in ["open", "high", "low", "close"]:
                df[col] = df[col].round(2)

            df["volume"] = df["volume"].astype(int)
            df["ticker"] = ticker

            logger.info(f"{ticker} BRAPI: ✅ {len(df)} registros")
            return df

        except Exception as e:
            logger.warning(f"{ticker} BRAPI: ❌ {e}")
            return pd.DataFrame()

    # ==================================================
    # MÉTODO PRINCIPAL
    # ==================================================
    def fetch_ticker(
        self, ticker: str, start_date: str = None, end_date: str = None
    ) -> pd.DataFrame:
        if not start_date:
            start_date = (
                datetime.now() - timedelta(days=HISTORICAL_PERIOD_DAYS)
            ).strftime("%Y-%m-%d")

        if not end_date:
            end_date = datetime.now().strftime("%Y-%m-%d")

        logger.info(f"Buscando {ticker}: {start_date} até {end_date}")

        df = self._fetch_yahoo(ticker, start_date, end_date)

        if df.empty:
            logger.info(f"{ticker}: Yahoo falhou, tentando BRAPI...")
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            days = (datetime.now() - start_dt).days
            df = self._fetch_brapi(ticker, days=days)

        if df.empty:
            logger.error(f"{ticker}: ❌ Todas as fontes falharam!")

        return df

    # ==================================================
    # SALVAR NO BANCO
    # ==================================================
    def save_to_db(self, df: pd.DataFrame, ticker: str) -> int:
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

        logger.info(f"{ticker}: {new_records} novos registros salvos")
        return new_records

    # ==================================================
    # COLETA COMPLETA
    # ==================================================
    def collect_all(
        self, start_date: str = None, end_date: str = None
    ) -> dict:
        logger.info("=" * 50)
        logger.info("INICIANDO COLETA COMPLETA")
        logger.info(f"Ações: {len(self.watchlist)}")
        logger.info("=" * 50)

        results = {}
        total_new = 0

        for ticker in self.watchlist:
            try:
                df = self.fetch_ticker(ticker, start_date, end_date)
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
            logger.info(f"{ticker}: Atualizando desde {start_date}")
        else:
            start_date = (
                datetime.now() - timedelta(days=HISTORICAL_PERIOD_DAYS)
            ).strftime("%Y-%m-%d")
            logger.info(
                f"{ticker}: Sem dados, coletando desde {start_date}"
            )

        df = self.fetch_ticker(ticker, start_date=start_date)
        return self.save_to_db(df, ticker)

    def update_all(self) -> dict:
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
    def get_prices(self, ticker: str, days: int = 90) -> pd.DataFrame:
        start_date = (datetime.now() - timedelta(days=days)).date()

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
        all_data = {}
        for ticker in self.watchlist:
            df = self.get_prices(ticker, days)
            if not df.empty:
                all_data[ticker] = df
        return all_data

    def get_latest_price(self, ticker: str) -> dict:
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

    def get_database_summary(self) -> dict:
        from sqlalchemy import func

        try:
            with db.get_session() as session:
                tickers = session.query(
                    StockPrice.ticker
                ).distinct().all()
                ticker_list = [t[0] for t in tickers]

                total = session.query(
                    func.count(StockPrice.id)
                ).scalar()

                details = []
                for ticker in ticker_list:
                    count = session.query(
                        func.count(StockPrice.id)
                    ).filter(
                        StockPrice.ticker == ticker
                    ).scalar()

                    last = session.query(
                        func.max(StockPrice.date)
                    ).filter(
                        StockPrice.ticker == ticker
                    ).scalar()

                    last_str = (
                        last.strftime("%d/%m/%Y") if last else "N/A"
                    )

                    details.append({
                        "ticker": ticker,
                        "records": count,
                        "last_date": last_str,
                    })

                return {
                    "total_tickers": len(ticker_list),
                    "total_records": total or 0,
                    "tickers": details,
                }

        except Exception as e:
            logger.error(f"Erro no summary: {e}")
            return {
                "total_tickers": 0,
                "total_records": 0,
                "tickers": [],
            }

    # ==================================================
    # SHOW STATUS
    # ==================================================
    def show_status(self):
        summary = self.get_database_summary()

        print("\n📊 STATUS DO BANCO DE DADOS")
        print("=" * 50)
        print(f"   Ações: {summary['total_tickers']}")
        print(f"   Registros: {summary['total_records']}")
        print("-" * 50)

        for item in summary["tickers"]:
            print(
                f"   {item['ticker']:12s} | "
                f"{item['records']:4d} candles | "
                f"Último: {item['last_date']}"
            )

        print("=" * 50)