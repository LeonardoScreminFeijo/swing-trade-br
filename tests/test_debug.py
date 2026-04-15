"""
Teste de diagnóstico para entender o problema.
Rode: python -m tests.test_debug
"""

import yfinance as yf
import pandas as pd


def test_methods():
    """Testa diferentes formas de buscar dados."""

    ticker = "PETR4.SA"

    # ============================================
    # MÉTODO 1: yf.Ticker().history()
    # ============================================
    print("=" * 60)
    print("MÉTODO 1: yf.Ticker().history()")
    print("=" * 60)
    try:
        stock = yf.Ticker(ticker)
        df = stock.history(period="1mo")
        print(f"Resultado: {len(df)} registros")
        if not df.empty:
            print(df.tail(3))
        else:
            print("❌ Vazio")
    except Exception as e:
        print(f"❌ Erro: {e}")

    print()

    # ============================================
    # MÉTODO 2: yf.download()
    # ============================================
    print("=" * 60)
    print("MÉTODO 2: yf.download()")
    print("=" * 60)
    try:
        df = yf.download(ticker, period="1mo")
        print(f"Resultado: {len(df)} registros")
        if not df.empty:
            print(f"Colunas: {list(df.columns)}")
            print(df.tail(3))
        else:
            print("❌ Vazio")
    except Exception as e:
        print(f"❌ Erro: {e}")

    print()

    # ============================================
    # MÉTODO 3: yf.download() com datas explícitas
    # ============================================
    print("=" * 60)
    print("MÉTODO 3: yf.download() com datas")
    print("=" * 60)
    try:
        df = yf.download(
            ticker,
            start="2025-03-01",
            end="2025-04-15",
            auto_adjust=True,
        )
        print(f"Resultado: {len(df)} registros")
        if not df.empty:
            print(f"Colunas: {list(df.columns)}")
            print(f"Index type: {type(df.index)}")
            print(df.tail(3))
        else:
            print("❌ Vazio")
    except Exception as e:
        print(f"❌ Erro: {e}")

    print()

    # ============================================
    # MÉTODO 4: Múltiplos tickers de uma vez
    # ============================================
    print("=" * 60)
    print("MÉTODO 4: Múltiplos tickers")
    print("=" * 60)
    try:
        tickers = ["PETR4.SA", "VALE3.SA", "ITUB4.SA"]
        df = yf.download(tickers, period="5d")
        print(f"Resultado: {len(df)} registros")
        if not df.empty:
            print(f"Colunas: {list(df.columns)}")
            print(df)
        else:
            print("❌ Vazio")
    except Exception as e:
        print(f"❌ Erro: {e}")

    print()

    # ============================================
    # INFO DA VERSÃO
    # ============================================
    print("=" * 60)
    print(f"Versão yfinance: {yf.__version__}")
    print("=" * 60)


if __name__ == "__main__":
    test_methods()