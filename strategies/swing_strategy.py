import pandas as pd
from loguru import logger
from dataclasses import dataclass
from enum import Enum

from strategies.indicators import TechnicalIndicators


class SignalType(Enum):
    """Tipos de sinal."""
    BUY = "COMPRA"
    SELL = "VENDA"
    HOLD = "MANTER"


@dataclass
class TradeSignal:
    """Representa um sinal de trade."""
    ticker: str
    signal: SignalType
    price: float
    date: object
    stop_loss: float
    take_profit: float
    score: int           # 0-100 (força do sinal)
    reasons: list        # Motivos da decisão


class SwingStrategy:
    """
    Estratégia combinada para Swing Trade na B3.

    LÓGICA DE COMPRA (precisa de pelo menos 4 de 6):
    ✅ 1. Preço acima da EMA 200 (tendência de alta)
    ✅ 2. EMA 9 cruzou acima da EMA 21 (momentum)
    ✅ 3. RSI entre 30-65 (não sobrecomprado)
    ✅ 4. MACD histograma positivo (momentum confirmado)
    ✅ 5. Preço próximo da banda inferior de Bollinger
    ✅ 6. Volume acima da média (confirmação)

    LÓGICA DE VENDA:
    ❌ 1. RSI > 75 (sobrecomprado)
    ❌ 2. EMA 9 cruzou abaixo da EMA 21
    ❌ 3. MACD histograma virou negativo
    ❌ 4. Preço bateu no Stop Loss
    ❌ 5. Preço atingiu Take Profit

    STOP LOSS: 2x ATR abaixo do preço de entrada
    TAKE PROFIT: 3x ATR acima (risco/retorno 1:1.5)
    """

    # Pesos de cada condição (somam 100)
    BUY_WEIGHTS = {
        "trend_ema200": 25,       # Tendência principal
        "ema_crossover": 20,      # Cruzamento de médias
        "rsi_zone": 15,           # RSI favorável
        "macd_positive": 20,      # MACD confirmando
        "bollinger_low": 10,      # Perto da banda inferior
        "volume_confirm": 10,     # Volume confirmando
    }

    # Score mínimo para gerar sinal de compra
    MIN_BUY_SCORE = 60

    # Multiplicadores do ATR
    STOP_LOSS_ATR_MULT = 2.0     # Stop = 2x ATR
    TAKE_PROFIT_ATR_MULT = 3.0   # Target = 3x ATR

    def __init__(self):
        self.indicators = TechnicalIndicators()

    # ==================================================
    # ANÁLISE DE COMPRA
    # ==================================================
    def _check_buy_conditions(
        self, df: pd.DataFrame
    ) -> tuple:
        """
        Verifica todas as condições de compra.

        Returns:
            (score, reasons) - pontuação e motivos
        """
        if len(df) < 2:
            return 0, ["Dados insuficientes"]

        last = df.iloc[-1]
        prev = df.iloc[-2]
        score = 0
        reasons = []

        # ----- 1. TENDÊNCIA (EMA 200) -----
        if pd.notna(last.get("ema_200")):
            if last["close"] > last["ema_200"]:
                score += self.BUY_WEIGHTS["trend_ema200"]
                reasons.append(
                    "✅ Tendência de ALTA (acima EMA 200)"
                )
            else:
                reasons.append(
                    "❌ Tendência de BAIXA (abaixo EMA 200)"
                )

        # ----- 2. CRUZAMENTO EMA 9 x 21 -----
        if (
            pd.notna(last.get("ema_9"))
            and pd.notna(last.get("ema_21"))
        ):
            # Cruzou agora OU já está acima
            ema9_above = last["ema_9"] > last["ema_21"]
            ema9_was_below = prev["ema_9"] <= prev["ema_21"]

            if ema9_above and ema9_was_below:
                # Cruzamento fresco (melhor sinal!)
                score += self.BUY_WEIGHTS["ema_crossover"]
                reasons.append(
                    "✅ EMA 9 CRUZOU acima da EMA 21 (forte!)"
                )
            elif ema9_above:
                # Já estava acima (sinal moderado)
                score += self.BUY_WEIGHTS["ema_crossover"] // 2
                reasons.append(
                    "🔶 EMA 9 acima da EMA 21 (tendência OK)"
                )
            else:
                reasons.append(
                    "❌ EMA 9 abaixo da EMA 21"
                )

        # ----- 3. RSI -----
        if pd.notna(last.get("rsi")):
            rsi = last["rsi"]
            if 30 <= rsi <= 50:
                # Zona ideal: saindo de sobrevenda
                score += self.BUY_WEIGHTS["rsi_zone"]
                reasons.append(
                    f"✅ RSI {rsi:.0f} (zona ideal de compra)"
                )
            elif 50 < rsi <= 65:
                # Aceitável
                score += self.BUY_WEIGHTS["rsi_zone"] // 2
                reasons.append(
                    f"🔶 RSI {rsi:.0f} (aceitável)"
                )
            elif rsi > 70:
                reasons.append(
                    f"❌ RSI {rsi:.0f} (SOBRECOMPRADO!)"
                )
            elif rsi < 30:
                reasons.append(
                    f"⚠️ RSI {rsi:.0f} (sobrevendido - "
                    f"pode ser oportunidade ou queda)"
                )

                # ----- 4. MACD -----
        if pd.notna(last.get("macd_histogram")):
            hist = last["macd_histogram"]
            prev_hist = prev.get("macd_histogram", 0)

            if hist > 0 and prev_hist <= 0:
                # Histograma virou positivo agora (forte!)
                score += self.BUY_WEIGHTS["macd_positive"]
                reasons.append(
                    "✅ MACD histograma VIROU positivo (forte!)"
                )
            elif hist > 0:
                # Já positivo
                score += self.BUY_WEIGHTS["macd_positive"] // 2
                reasons.append(
                    "🔶 MACD histograma positivo"
                )
            else:
                reasons.append(
                    "❌ MACD histograma negativo"
                )

        # ----- 5. BOLLINGER -----
        if (
            pd.notna(last.get("bb_lower"))
            and pd.notna(last.get("bb_upper"))
        ):
            bb_range = last["bb_upper"] - last["bb_lower"]

            if bb_range > 0:
                # Posição do preço dentro das bandas (0 a 1)
                bb_position = (
                    (last["close"] - last["bb_lower"]) / bb_range
                )

                if bb_position <= 0.3:
                    # Perto da banda inferior (bom para compra)
                    score += self.BUY_WEIGHTS["bollinger_low"]
                    reasons.append(
                        f"✅ Preço na parte inferior do "
                        f"Bollinger ({bb_position:.0%})"
                    )
                elif bb_position >= 0.8:
                    reasons.append(
                        f"❌ Preço na parte superior do "
                        f"Bollinger ({bb_position:.0%})"
                    )
                else:
                    reasons.append(
                        f"🔶 Preço no meio do "
                        f"Bollinger ({bb_position:.0%})"
                    )

        # ----- 6. VOLUME -----
        if pd.notna(last.get("volume_ratio")):
            vol_ratio = last["volume_ratio"]

            if vol_ratio >= 1.5:
                # Volume forte (boa confirmação)
                score += self.BUY_WEIGHTS["volume_confirm"]
                reasons.append(
                    f"✅ Volume {vol_ratio:.1f}x "
                    f"acima da média (forte!)"
                )
            elif vol_ratio >= 1.0:
                score += self.BUY_WEIGHTS["volume_confirm"] // 2
                reasons.append(
                    f"🔶 Volume {vol_ratio:.1f}x da média"
                )
            else:
                reasons.append(
                    f"❌ Volume {vol_ratio:.1f}x "
                    f"abaixo da média (fraco)"
                )

        return score, reasons

    # ==================================================
    # ANÁLISE DE VENDA
    # ==================================================
    def _check_sell_conditions(
        self, df: pd.DataFrame
    ) -> tuple:
        """
        Verifica condições de venda.

        Returns:
            (should_sell, reasons)
        """
        if len(df) < 2:
            return False, ["Dados insuficientes"]

        last = df.iloc[-1]
        prev = df.iloc[-2]
        reasons = []
        sell_signals = 0

        # ----- 1. RSI SOBRECOMPRADO -----
        if pd.notna(last.get("rsi")):
            if last["rsi"] > 75:
                sell_signals += 1
                reasons.append(
                    f"🔴 RSI {last['rsi']:.0f} "
                    f"(SOBRECOMPRADO!)"
                )

        # ----- 2. EMA 9 CRUZOU ABAIXO DA 21 -----
        if (
            pd.notna(last.get("ema_9"))
            and pd.notna(last.get("ema_21"))
        ):
            ema9_below = last["ema_9"] < last["ema_21"]
            ema9_was_above = prev["ema_9"] >= prev["ema_21"]

            if ema9_below and ema9_was_above:
                sell_signals += 1
                reasons.append(
                    "🔴 EMA 9 CRUZOU abaixo da EMA 21"
                )

        # ----- 3. MACD VIROU NEGATIVO -----
        if pd.notna(last.get("macd_histogram")):
            hist = last["macd_histogram"]
            prev_hist = prev.get("macd_histogram", 0)

            if hist < 0 and prev_hist >= 0:
                sell_signals += 1
                reasons.append(
                    "🔴 MACD histograma VIROU negativo"
                )

        # ----- 4. PREÇO ABAIXO DA EMA 200 -----
        if pd.notna(last.get("ema_200")):
            if last["close"] < last["ema_200"]:
                sell_signals += 1
                reasons.append(
                    "🔴 Preço abaixo da EMA 200 "
                    "(tendência de baixa)"
                )

        # Vende se 2+ sinais de venda
        should_sell = sell_signals >= 2

        return should_sell, reasons

    # ==================================================
    # CÁLCULO DE STOP LOSS E TAKE PROFIT
    # ==================================================
    def _calculate_levels(
        self, df: pd.DataFrame
    ) -> tuple:
        """
        Calcula Stop Loss e Take Profit baseados no ATR.

        Returns:
            (stop_loss, take_profit)
        """
        last = df.iloc[-1]
        price = last["close"]
        atr = last.get("atr", 0)

        if pd.isna(atr) or atr == 0:
            # Fallback: 5% de stop, 7.5% de target
            stop_loss = round(price * 0.95, 2)
            take_profit = round(price * 1.075, 2)
        else:
            stop_loss = round(
                price - (atr * self.STOP_LOSS_ATR_MULT), 2
            )
            take_profit = round(
                price + (atr * self.TAKE_PROFIT_ATR_MULT), 2
            )

        return stop_loss, take_profit

    # ==================================================
    # ANÁLISE COMPLETA DE UMA AÇÃO
    # ==================================================
    def analyze(self, df: pd.DataFrame, ticker: str) -> TradeSignal:
        """
        Analisa uma ação e retorna o sinal de trade.

        Args:
            df: DataFrame com OHLCV (do banco)
            ticker: código da ação

        Returns:
            TradeSignal com decisão, score e motivos
        """
        # Calcula indicadores
        df = self.indicators.calculate(df)

        if df.empty or len(df) < 50:
            return TradeSignal(
                ticker=ticker,
                signal=SignalType.HOLD,
                price=0,
                date=None,
                stop_loss=0,
                take_profit=0,
                score=0,
                reasons=["Dados insuficientes (mín 50 candles)"],
            )

        last = df.iloc[-1]
        price = round(last["close"], 2)
        date = df.index[-1]

        # Calcula níveis
        stop_loss, take_profit = self._calculate_levels(df)

        # Verifica condições de VENDA primeiro
        should_sell, sell_reasons = (
            self._check_sell_conditions(df)
        )

        if should_sell:
            return TradeSignal(
                ticker=ticker,
                signal=SignalType.SELL,
                price=price,
                date=date,
                stop_loss=stop_loss,
                take_profit=take_profit,
                score=0,
                reasons=sell_reasons,
            )

        # Verifica condições de COMPRA
        buy_score, buy_reasons = (
            self._check_buy_conditions(df)
        )

        if buy_score >= self.MIN_BUY_SCORE:
            return TradeSignal(
                ticker=ticker,
                signal=SignalType.BUY,
                price=price,
                date=date,
                stop_loss=stop_loss,
                take_profit=take_profit,
                score=buy_score,
                reasons=buy_reasons,
            )

        # Sem sinal claro
        return TradeSignal(
            ticker=ticker,
            signal=SignalType.HOLD,
            price=price,
            date=date,
            stop_loss=stop_loss,
            take_profit=take_profit,
            score=buy_score,
            reasons=buy_reasons,
        )

    # ==================================================
    # SCANNER: ANALISA TODAS AS AÇÕES
    # ==================================================
    def scan_all(self, prices: dict) -> list:
        """
        Analisa TODAS as ações e retorna sinais ordenados.

        Args:
            prices: dict {ticker: DataFrame} do collector

        Returns:
            Lista de TradeSignal ordenada por score
        """
        logger.info("=" * 50)
        logger.info("SCANNER DE OPORTUNIDADES")
        logger.info(f"Analisando {len(prices)} ações...")
        logger.info("=" * 50)

        signals = []

        for ticker, df in prices.items():
            try:
                signal = self.analyze(df, ticker)
                signals.append(signal)

                icon = {
                    SignalType.BUY: "🟢",
                    SignalType.SELL: "🔴",
                    SignalType.HOLD: "⚪",
                }[signal.signal]

                logger.info(
                    f"{icon} {ticker:10s} | "
                    f"{signal.signal.value:7s} | "
                    f"Score: {signal.score:3d} | "
                    f"R$ {signal.price:.2f}"
                )

            except Exception as e:
                logger.error(f"{ticker}: Erro na análise - {e}")

        # Ordena: COMPRA primeiro, depois por score
        signals.sort(
            key=lambda s: (
                s.signal != SignalType.BUY,
                -s.score,
            )
        )

        # Resumo
        buys = sum(
            1 for s in signals if s.signal == SignalType.BUY
        )
        sells = sum(
            1 for s in signals if s.signal == SignalType.SELL
        )
        holds = sum(
            1 for s in signals if s.signal == SignalType.HOLD
        )

        logger.info("=" * 50)
        logger.info(
            f"RESULTADO: {buys} 🟢 COMPRA | "
            f"{sells} 🔴 VENDA | {holds} ⚪ MANTER"
        )
        logger.info("=" * 50)

        return signals

    # ==================================================
    # FORMATAÇÃO PARA EXIBIÇÃO
    # ==================================================
    @staticmethod
    def format_signal(signal: TradeSignal) -> str:
        """Formata um sinal para exibição no terminal."""
        icon = {
            SignalType.BUY: "🟢 COMPRA",
            SignalType.SELL: "🔴 VENDA",
            SignalType.HOLD: "⚪ MANTER",
        }[signal.signal]

        risk = signal.price - signal.stop_loss
        reward = signal.take_profit - signal.price
        rr_ratio = (
            round(reward / risk, 1) if risk > 0 else 0
        )

        text = f"""
{'=' * 50}
{icon} - {signal.ticker}
{'=' * 50}
  📅 Data:        {signal.date}
  💰 Preço:       R$ {signal.price:.2f}
  🛑 Stop Loss:   R$ {signal.stop_loss:.2f} ({risk:.2f} de risco)
  🎯 Take Profit: R$ {signal.take_profit:.2f} ({reward:.2f} de ganho)
  📊 Risco/Retorno: 1:{rr_ratio}
  ⭐ Score:        {signal.score}/100

  📋 Análise:"""

        for reason in signal.reasons:
            text += f"\n     {reason}"

        return text