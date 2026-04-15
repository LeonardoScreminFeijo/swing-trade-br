"""
Testes da análise técnica e estratégia.
Rode: python -m tests.test_strategy
"""

from data.collector import StockCollector
from strategies.indicators import TechnicalIndicators
from strategies.swing_strategy import SwingStrategy, SignalType


def test_indicators():
    """Testa cálculo de indicadores."""
    print("🧪 Teste 1: Indicadores Técnicos")
    print("-" * 40)

    collector = StockCollector()
    df = collector.get_prices("PETR4.SA", days=365)

    if df.empty:
        print("❌ Sem dados no banco")
        print("   Rode: python main.py --init")
        return False

    indicators = TechnicalIndicators()
    df = indicators.calculate(df)

    expected_cols = [
        "ema_9", "ema_21", "ema_50", "ema_200",
        "rsi", "macd", "macd_signal", "macd_histogram",
        "bb_lower", "bb_middle", "bb_upper",
        "atr", "volume_sma_20", "volume_ratio",
    ]

    missing = [c for c in expected_cols if c not in df.columns]

    if missing:
        print(f"❌ Colunas faltando: {missing}")
        return False

    # Verifica se os valores não são todos NaN
    last = df.iloc[-1]
    nulls = [c for c in expected_cols if pd.isna(last[c])]

    if nulls:
        print(f"⚠️ Colunas com NaN no último candle: {nulls}")

    print(f"✅ {len(expected_cols)} indicadores calculados")
    print(f"   Total de candles: {len(df)}")
    print(f"   Último fechamento: R$ {last['close']:.2f}")
    print(f"   RSI: {last['rsi']:.1f}")
    print(f"   EMA 9: {last['ema_9']:.2f}")
    print(f"   ATR: {last['atr']:.2f}")
    return True


def test_indicator_summary():
    """Testa resumo dos indicadores."""
    print("\n🧪 Teste 2: Resumo de Indicadores")
    print("-" * 40)

    collector = StockCollector()
    df = collector.get_prices("VALE3.SA", days=365)

    if df.empty:
        print("❌ Sem dados no banco")
        return False

    indicators = TechnicalIndicators()
    df = indicators.calculate(df)
    summary = indicators.get_indicator_summary(df)

    if not summary:
        print("❌ Resumo vazio")
        return False

    print(f"✅ Resumo gerado com {len(summary)} campos")
    for key, value in summary.items():
        print(f"   {key:20s}: {value}")
    return True


def test_single_analysis():
    """Testa análise de uma ação."""
    print("\n🧪 Teste 3: Análise Individual")
    print("-" * 40)

    collector = StockCollector()
    df = collector.get_prices("PETR4.SA", days=365)

    if df.empty:
        print("❌ Sem dados no banco")
        return False

    strategy = SwingStrategy()
    signal = strategy.analyze(df, "PETR4.SA")

    if signal is None:
        print("❌ Sinal retornou None")
        return False

    # Verifica campos do sinal
    assert signal.ticker == "PETR4.SA"
    assert signal.signal in SignalType
    assert signal.price > 0
    assert signal.stop_loss > 0
    assert signal.take_profit > 0
    assert signal.stop_loss < signal.price
    assert signal.take_profit > signal.price
    assert 0 <= signal.score <= 100
    assert len(signal.reasons) > 0

    print(SwingStrategy.format_signal(signal))
    print("✅ Análise individual OK")
    return True


def test_sell_conditions():
    """Testa se condições de venda funcionam."""
    print("\n🧪 Teste 4: Condições de Venda")
    print("-" * 40)

    strategy = SwingStrategy()
    collector = StockCollector()

    # Testa com algumas ações
    tickers = ["PETR4.SA", "VALE3.SA", "ITUB4.SA"]
    results = []

    for ticker in tickers:
        df = collector.get_prices(ticker, days=365)
        if df.empty:
            continue

        df = strategy.indicators.calculate(df)
        should_sell, reasons = strategy._check_sell_conditions(df)

        icon = "🔴" if should_sell else "🟢"
        print(f"   {icon} {ticker}: sell={should_sell}")
        for r in reasons:
            print(f"      {r}")

        results.append(True)

    if not results:
        print("❌ Sem dados para testar")
        return False

    print(f"✅ Condições de venda testadas em {len(results)} ações")
    return True


def test_buy_conditions():
    """Testa se condições de compra funcionam."""
    print("\n🧪 Teste 5: Condições de Compra")
    print("-" * 40)

    strategy = SwingStrategy()
    collector = StockCollector()

    tickers = ["PETR4.SA", "VALE3.SA", "BBDC4.SA"]
    results = []

    for ticker in tickers:
        df = collector.get_prices(ticker, days=365)
        if df.empty:
            continue

        df = strategy.indicators.calculate(df)
        score, reasons = strategy._check_buy_conditions(df)

        icon = "🟢" if score >= strategy.MIN_BUY_SCORE else "⚪"
        print(f"   {icon} {ticker}: score={score}/100")
        for r in reasons:
            print(f"      {r}")

        results.append(True)

    if not results:
        print("❌ Sem dados para testar")
        return False

    print(f"✅ Condições de compra testadas em {len(results)} ações")
    return True


def test_stop_take_profit():
    """Testa cálculo de Stop Loss e Take Profit."""
    print("\n🧪 Teste 6: Stop Loss e Take Profit")
    print("-" * 40)

    strategy = SwingStrategy()
    collector = StockCollector()

    df = collector.get_prices("PETR4.SA", days=365)
    if df.empty:
        print("❌ Sem dados no banco")
        return False

    df = strategy.indicators.calculate(df)
    stop, target = strategy._calculate_levels(df)

    last_price = df.iloc[-1]["close"]
    atr = df.iloc[-1]["atr"]
    risk = last_price - stop
    reward = target - last_price

    print(f"   Preço:       R$ {last_price:.2f}")
    print(f"   ATR:         R$ {atr:.2f}")
    print(f"   Stop Loss:   R$ {stop:.2f} (risco: R$ {risk:.2f})")
    print(f"   Take Profit: R$ {target:.2f} (ganho: R$ {reward:.2f})")
    print(f"   R/R:         1:{reward/risk:.1f}")

    assert stop < last_price, "Stop deve ser menor que preço"
    assert target > last_price, "Target deve ser maior que preço"
    assert stop > 0, "Stop deve ser positivo"

    print("✅ Stop Loss e Take Profit OK")
    return True


def test_scanner():
    """Testa scanner de todas as ações."""
    print("\n🧪 Teste 7: Scanner de Oportunidades")
    print("-" * 40)

    collector = StockCollector()
    strategy = SwingStrategy()

    # Pega todas as ações do banco
    all_prices = collector.get_all_prices(days=365)

    if not all_prices:
        print("❌ Sem dados no banco")
        print("   Rode: python main.py --init")
        return False

    signals = strategy.scan_all(all_prices)

    if not signals:
        print("❌ Nenhum sinal gerado")
        return False

    # Mostra sinais de COMPRA detalhados
    buys = [s for s in signals if s.signal == SignalType.BUY]
    sells = [s for s in signals if s.signal == SignalType.SELL]
    holds = [s for s in signals if s.signal == SignalType.HOLD]

    print(f"\n📊 RESULTADO DO SCANNER:")
    print(f"   🟢 Compra: {len(buys)}")
    print(f"   🔴 Venda:  {len(sells)}")
    print(f"   ⚪ Manter: {len(holds)}")

    # Detalha os sinais de compra
    if buys:
        print(f"\n🟢 MELHORES OPORTUNIDADES DE COMPRA:")
        for signal in buys[:5]:  # Top 5
            print(SwingStrategy.format_signal(signal))

    # Detalha os sinais de venda
    if sells:
        print(f"\n🔴 SINAIS DE VENDA:")
        for signal in sells[:3]:  # Top 3
            print(SwingStrategy.format_signal(signal))

    print("✅ Scanner OK")
    return True


def test_signal_format():
    """Testa formatação do sinal."""
    print("\n🧪 Teste 8: Formatação do Sinal")
    print("-" * 40)

    # Cria sinal manual para testar formatação
    signal = type("TradeSignal", (), {
        "ticker": "TESTE3.SA",
        "signal": SignalType.BUY,
        "price": 25.50,
        "date": "2025-01-01",
        "stop_loss": 23.50,
        "take_profit": 28.50,
        "score": 75,
        "reasons": [
            "✅ Tendência de ALTA (acima EMA 200)",
            "✅ EMA 9 CRUZOU acima da EMA 21",
            "🔶 RSI 55 (aceitável)",
            "✅ MACD histograma positivo",
        ],
    })()

    text = SwingStrategy.format_signal(signal)

    assert "TESTE3.SA" in text
    assert "COMPRA" in text
    assert "25.50" in text
    assert "23.50" in text
    assert "28.50" in text

    print(text)
    print("✅ Formatação OK")
    return True


# ==================================================
# EXECUÇÃO
# ==================================================
if __name__ == "__main__":
    import pandas as pd

    print("=" * 50)
    print("🧪 TESTES DO MÓDULO 2 - ESTRATÉGIA")
    print("=" * 50)

    tests = [
        ("Indicadores Técnicos", test_indicators),
        ("Resumo Indicadores", test_indicator_summary),
        ("Análise Individual", test_single_analysis),
        ("Condições de Venda", test_sell_conditions),
        ("Condições de Compra", test_buy_conditions),
        ("Stop/Take Profit", test_stop_take_profit),
        ("Scanner", test_scanner),
        ("Formatação", test_signal_format),
    ]

    results = []
    for name, func in tests:
        try:
            ok = func()
            results.append((name, ok))
        except Exception as e:
            print(f"❌ ERRO em {name}: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Resumo final
    print("\n" + "=" * 50)
    print("📋 RESUMO DOS TESTES")
    print("=" * 50)

    passed = 0
    for name, ok in results:
        icon = "✅" if ok else "❌"
        print(f"   {icon} {name}")
        if ok:
            passed += 1

    total = len(results)
    print(f"\n   Resultado: {passed}/{total} testes passaram")

    if passed == total:
        print("\nP2 Completa")
    else:
        print("\n⚠️ Alguns testes falharam.")
        print("   Verifique se rodou: python main.py --init")