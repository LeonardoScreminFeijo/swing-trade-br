"""
Testes do coletor corrigido.
"""

from data.collector import StockCollector


def test_yahoo_direct():
    """Testa coleta via Yahoo direto."""
    print("🧪 Teste 1: Yahoo Finance (direto)")
    print("-" * 40)

    collector = StockCollector()
    df = collector._fetch_yahoo(
        "PETR4.SA",
        "2026-03-01",
        "2026-04-15",
    )

    if df.empty:
        print("❌ Yahoo falhou")
        return False

    print(f"✅ {len(df)} registros via Yahoo")
    print(f"   Primeiro: {df.iloc[0]['date']}")
    print(f"   Último:   {df.iloc[-1]['date']}")
    print(f"   Close:    R$ {df.iloc[-1]['close']:.2f}")
    print()
    return True


def test_brapi():
    """Testa coleta via BRAPI."""
    print("🧪 Teste 2: BRAPI (backup)")
    print("-" * 40)

    collector = StockCollector()
    df = collector._fetch_brapi("PETR4.SA", days=30)

    if df.empty:
        print("❌ BRAPI falhou")
        return False

    print(f"✅ {len(df)} registros via BRAPI")
    print(f"   Primeiro: {df.iloc[0]['date']}")
    print(f"   Último:   {df.iloc[-1]['date']}")
    print(f"   Close:    R$ {df.iloc[-1]['close']:.2f}")
    print()
    return True


def test_fetch_with_fallback():
    """Testa coleta com fallback automático."""
    print("🧪 Teste 3: Coleta com fallback")
    print("-" * 40)

    collector = StockCollector()
    df = collector.fetch_ticker("VALE3.SA")

    if df.empty:
        print("❌ Todas as fontes falharam")
        return False

    print(f"✅ {len(df)} registros coletados")
    print(f"   Ticker:   {df.iloc[-1]['ticker']}")
    print(f"   Último:   {df.iloc[-1]['date']}")
    print(f"   Close:    R$ {df.iloc[-1]['close']:.2f}")
    print()
    return True


def test_save_to_db():
    """Testa salvar no banco."""
    print("🧪 Teste 4: Salvar no banco")
    print("-" * 40)

    collector = StockCollector()
    df = collector.fetch_ticker("PETR4.SA")

    if df.empty:
        print("⚠️  Sem dados para salvar")
        return False

    new = collector.save_to_db(df, "PETR4.SA")
    print(f"✅ {new} registros novos salvos")
    print()
    return True


def test_read_from_db():
    """Testa leitura do banco."""
    print("🧪 Teste 5: Leitura do banco")
    print("-" * 40)

    collector = StockCollector()
    df = collector.get_prices("PETR4.SA", days=30)

    if df.empty:
        print("❌ Sem dados no banco")
        return False

    print(f"✅ {len(df)} registros lidos do banco")
    print(df.tail(3))
    print()
    return True


def test_latest_price():
    """Testa último preço."""
    print("🧪 Teste 6: Último preço")
    print("-" * 40)

    collector = StockCollector()
    price = collector.get_latest_price("PETR4.SA")

    if not price:
        print("❌ Sem preço disponível")
        return False

    print(f"✅ Último preço:")
    print(f"   Ticker: {price['ticker']}")
    print(f"   Data:   {price['date']}")
    print(f"   Open:   R$ {price['open']:.2f}")
    print(f"   High:   R$ {price['high']:.2f}")
    print(f"   Low:    R$ {price['low']:.2f}")
    print(f"   Close:  R$ {price['close']:.2f}")
    print(f"   Volume: {price['volume']:,}")
    print()
    return True


def test_summary():
    """Testa resumo do banco."""
    print("🧪 Teste 7: Resumo do banco")
    print("-" * 40)

    collector = StockCollector()
    summary = collector.get_database_summary()

    if summary.empty:
        print("⚠️  Banco vazio")
        print()
        return True

    print(f"✅ {len(summary)} ações no banco:")
    print(summary.to_string(index=False))
    print()
    return True


def test_multiple_tickers():
    """Testa coleta de 3 ações."""
    print("🧪 Teste 8: Múltiplas ações")
    print("-" * 40)

    collector = StockCollector()
    tickers = ["PETR4.SA", "VALE3.SA", "ITUB4.SA"]

    success = 0
    for ticker in tickers:
        df = collector.fetch_ticker(ticker)
        if not df.empty:
            collector.save_to_db(df, ticker)
            print(f"  ✅ {ticker}: {len(df)} registros")
            success += 1
        else:
            print(f"  ❌ {ticker}: falhou")

    print(f"\n  Resultado: {success}/{len(tickers)} OK")
    print()
    return success > 0


def run_all_tests():
    """Executa todos os testes."""
    print("=" * 60)
    print("🧪 TESTES DO COLETOR DE DADOS")
    print("=" * 60)
    print()

    tests = [
        ("Yahoo Finance direto", test_yahoo_direct),
        ("BRAPI backup", test_brapi),
        ("Coleta com fallback", test_fetch_with_fallback),
        ("Salvar no banco", test_save_to_db),
        ("Leitura do banco", test_read_from_db),
        ("Último preço", test_latest_price),
        ("Resumo do banco", test_summary),
        ("Múltiplas ações", test_multiple_tickers),
    ]

    results = []
    for name, func in tests:
        try:
            passed = func()
            results.append((name, passed))
        except Exception as e:
            print(f"❌ {name}: ERRO - {e}\n")
            results.append((name, False))

    # Resumo
    print("=" * 60)
    print("📋 RESULTADO FINAL")
    print("=" * 60)

    passed = 0
    failed = 0
    for name, result in results:
        icon = "✅" if result else "❌"
        status = "PASSOU" if result else "FALHOU"
        print(f"  {icon} {status} - {name}")
        if result:
            passed += 1
        else:
            failed += 1

    print(f"\n  Total: {passed} ✅ | {failed} ❌")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()