"""
Testa APIs alternativas para coleta de dados da B3.
"""

import subprocess
import sys


def install(package):
    """Instala um pacote se necessário."""
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", package],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


# ============================================
# ALTERNATIVA 1: yfinance com fix de headers
# ============================================
def test_yfinance_fix():
    print("=" * 60)
    print("ALTERNATIVA 1: yfinance com headers corrigidos")
    print("=" * 60)

    try:
        import yfinance as yf
        import json

        # Fix: forçar headers de navegador
        yf.utils.USER_AGENT_HEADERS = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            )
        }

        # Tenta com session customizada
        import requests

        session = requests.Session()
        session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36"
            )
        })

        ticker = yf.Ticker("PETR4.SA", session=session)
        df = ticker.history(period="5d")

        if not df.empty:
            print(f"✅ FUNCIONOU! {len(df)} registros")
            print(df)
            return "yfinance_fix"
        else:
            print("❌ Ainda vazio")
            return None

    except Exception as e:
        print(f"❌ Erro: {e}")
        return None


# ============================================
# ALTERNATIVA 2: investpy / investiny
# ============================================
def test_investiny():
    print()
    print("=" * 60)
    print("ALTERNATIVA 2: investiny (Investing.com)")
    print("=" * 60)

    try:
        install("investiny")
        from investiny import historical_data

        data = historical_data(
            investing_id=345,  # PETR4
            from_date="01/01/2025",
            to_date="15/04/2025",
        )

        if data:
            import pandas as pd
            df = pd.DataFrame(data)
            print(f"✅ FUNCIONOU! {len(df)} registros")
            print(df.tail())
            return "investiny"
        else:
            print("❌ Sem dados")
            return None

    except Exception as e:
        print(f"❌ Erro: {e}")
        return None


# ============================================
# ALTERNATIVA 3: brapi.dev (API brasileira!)
# ============================================
def test_brapi():
    print()
    print("=" * 60)
    print("ALTERNATIVA 3: BRAPI (API brasileira gratuita)")
    print("=" * 60)

    try:
        import requests
        import pandas as pd

        # BRAPI - API gratuita para ações BR
        url = "https://brapi.dev/api/quote/PETR4"
        params = {
            "range": "1mo",
            "interval": "1d",
            "fundamental": "false",
        }

        response = requests.get(url, params=params, timeout=10)

        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])

            if results:
                stock = results[0]
                prices = stock.get("historicalDataPrice", [])

                if prices:
                    df = pd.DataFrame(prices)
                    print(f"✅ FUNCIONOU! {len(df)} registros")
                    print(f"   Colunas: {list(df.columns)}")
                    print(df.tail())
                    return "brapi"

        print(f"❌ Status: {response.status_code}")
        print(f"   Resposta: {response.text[:200]}")
        return None

    except Exception as e:
        print(f"❌ Erro: {e}")
        return None


# ============================================
# ALTERNATIVA 4: Yahoo Finance via query direto
# ============================================
def test_yahoo_direct():
    print()
    print("=" * 60)
    print("ALTERNATIVA 4: Yahoo Finance (requisição direta)")
    print("=" * 60)

    try:
        import requests
        import pandas as pd
        from datetime import datetime, timedelta

        # Calcula timestamps
        end = int(datetime.now().timestamp())
        start = int(
            (datetime.now() - timedelta(days=30)).timestamp()
        )

        url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/"
            f"PETR4.SA"
        )
        params = {
            "period1": start,
            "period2": end,
            "interval": "1d",
        }
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36"
            )
        }

        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=10,
        )

        if response.status_code == 200:
            data = response.json()
            chart = data["chart"]["result"][0]
            timestamps = chart["timestamp"]
            quotes = chart["indicators"]["quote"][0]

            df = pd.DataFrame({
                "date": pd.to_datetime(timestamps, unit="s"),
                "open": quotes["open"],
                "high": quotes["high"],
                "low": quotes["low"],
                "close": quotes["close"],
                "volume": quotes["volume"],
            })

            print(f"✅ FUNCIONOU! {len(df)} registros")
            print(df.tail())
            return "yahoo_direct"

        print(f"❌ Status: {response.status_code}")
        return None

    except Exception as e:
        print(f"❌ Erro: {e}")
        return None


# ============================================
# ALTERNATIVA 5: Yahoo Finance v2 endpoint
# ============================================
def test_yahoo_v2():
    print()
    print("=" * 60)
    print("ALTERNATIVA 5: Yahoo Finance (endpoint v2)")
    print("=" * 60)

    try:
        import requests
        import pandas as pd

        url = (
            "https://query2.finance.yahoo.com/v8/finance/chart/"
            "PETR4.SA"
        )
        params = {
            "range": "1mo",
            "interval": "1d",
        }
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            )
        }

        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=10,
        )

        if response.status_code == 200:
            data = response.json()
            chart = data["chart"]["result"][0]
            timestamps = chart["timestamp"]
            quotes = chart["indicators"]["quote"][0]

            df = pd.DataFrame({
                "date": pd.to_datetime(timestamps, unit="s"),
                "open": quotes["open"],
                "high": quotes["high"],
                "low": quotes["low"],
                "close": quotes["close"],
                "volume": quotes["volume"],
            })

            print(f"✅ FUNCIONOU! {len(df)} registros")
            print(df.tail())
            return "yahoo_v2"

        print(f"❌ Status: {response.status_code}")
        return None

    except Exception as e:
        print(f"❌ Erro: {e}")
        return None


# ============================================
# RODA TODOS OS TESTES
# ============================================
if __name__ == "__main__":
    print("🔍 TESTANDO ALTERNATIVAS DE COLETA DE DADOS")
    print("   Isso pode demorar alguns segundos...\n")

    results = []

    tests = [
        ("yfinance_fix", test_yfinance_fix),
        ("investiny", test_investiny),
        ("brapi", test_brapi),
        ("yahoo_direct", test_yahoo_direct),
        ("yahoo_v2", test_yahoo_v2),
    ]

    for name, func in tests:
        try:
            result = func()
            results.append((name, result is not None))
        except Exception as e:
            print(f"❌ {name}: Erro fatal - {e}")
            results.append((name, False))

    # Resumo
    print()
    print("=" * 60)
    print("📋 RESULTADO - QUAL API FUNCIONA?")
    print("=" * 60)

    working = []
    for name, passed in results:
        status = "✅ FUNCIONA" if passed else "❌ NÃO FUNCIONA"
        print(f"  {status} - {name}")
        if passed:
            working.append(name)

    print()
    if working:
        print(f"🎯 USAR: {working[0]}")
        print(
            f"   Me envie esta saída que eu ajusto o "
            f"collector para usar '{working[0]}'"
        )
    else:
        print("⚠️  Nenhuma alternativa funcionou!")
        print("   Possíveis causas:")
        print("   - Firewall/antivírus bloqueando")
        print("   - Rede corporativa com proxy")
        print("   - VPN necessária")
        print()
        print("   Tente:")
        print("   1. Desativar antivírus temporariamente")
        print("   2. Usar outra rede (ex: hotspot do celular)")
        print("   3. Usar VPN")