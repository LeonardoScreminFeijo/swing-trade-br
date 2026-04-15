import pandas as pd
import ta as ta_lib
from loguru import logger


class TechnicalIndicators:

    @staticmethod
    def calculate(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            logger.warning("DataFrame vazio")
            return df

        df = df.copy()

        # EMAs
        df["ema_9"] = ta_lib.trend.ema_indicator(df["close"], window=9)
        df["ema_21"] = ta_lib.trend.ema_indicator(df["close"], window=21)
        df["ema_50"] = ta_lib.trend.ema_indicator(df["close"], window=50)
        df["ema_200"] = ta_lib.trend.ema_indicator(df["close"], window=200)

        # RSI
        df["rsi"] = ta_lib.momentum.rsi(df["close"], window=14)

        # MACD
        macd = ta_lib.trend.MACD(df["close"], window_slow=26, window_fast=12, window_sign=9)
        df["macd"] = macd.macd()
        df["macd_signal"] = macd.macd_signal()
        df["macd_histogram"] = macd.macd_diff()

        # Bollinger
        bb = ta_lib.volatility.BollingerBands(df["close"], window=20, window_dev=2)
        df["bb_lower"] = bb.bollinger_lband()
        df["bb_middle"] = bb.bollinger_mavg()
        df["bb_upper"] = bb.bollinger_hband()
        df["bb_width"] = bb.bollinger_wband()

        # ATR
        df["atr"] = ta_lib.volatility.average_true_range(df["high"], df["low"], df["close"], window=14)

        # Volume
        df["volume_sma_20"] = df["volume"].rolling(window=20).mean()
        df["volume_ratio"] = df["volume"] / df["volume_sma_20"]

        # Sinais auxiliares
        df["above_ema200"] = df["close"] > df["ema_200"]
        df["ema_9_above_21"] = df["ema_9"] > df["ema_21"]
        df["macd_positive"] = df["macd_histogram"] > 0

        logger.info(f"Indicadores calculados: {len(df)} candles, {len(df.columns)} colunas")
        return df

    @staticmethod
    def get_indicator_summary(df: pd.DataFrame) -> dict:
        if df.empty:
            return {}

        last = df.iloc[-1]
        return {
            "close": round(last["close"], 2),
            "ema_9": round(last.get("ema_9", 0), 2),
            "ema_21": round(last.get("ema_21", 0), 2),
            "ema_50": round(last.get("ema_50", 0), 2),
            "ema_200": round(last.get("ema_200", 0), 2),
            "rsi": round(last.get("rsi", 0), 2),
            "macd": round(last.get("macd", 0), 4),
            "macd_signal": round(last.get("macd_signal", 0), 4),
            "macd_histogram": round(last.get("macd_histogram", 0), 4),
            "bb_upper": round(last.get("bb_upper", 0), 2),
            "bb_lower": round(last.get("bb_lower", 0), 2),
            "atr": round(last.get("atr", 0), 2),
            "volume": int(last.get("volume", 0)),
            "volume_ratio": round(last.get("volume_ratio", 0), 2),
            "above_ema200": bool(last.get("above_ema200", False)),
            "trend": "ALTA" if last.get("above_ema200", False) else "BAIXA",
        }