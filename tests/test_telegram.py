"""
Testes do módulo Telegram.
"""

import asyncio
from config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from alerts.telegram_bot import TelegramAlert, TelegramBotInteractive


def test_config():
    """Testa se as variáveis estão configuradas."""
    print("🧪 Teste 1: Configuração")
    print("-" * 40)

    if not TELEGRAM_BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN não configurado no .env")
        return False

    if not TELEGRAM_CHAT_ID:
        print("❌ TELEGRAM_CHAT_ID não configurado no .env")
        return False

    print(f"   Token: {TELEGRAM_BOT_TOKEN[:10]}...{TELEGRAM_BOT_TOKEN[-5:]}")
    print(f"   Chat ID: {TELEGRAM_CHAT_ID}")
    print("✅ Configuração OK")
    return True


def test_connection():
    """Testa conexão com o bot."""
    print("\n🧪 Teste 2: Conexão com Bot")
    print("-" * 40)

    try:
        alert = TelegramAlert()

        async def check():
            me = await alert.bot.get_me()
            return me

        bot_info = asyncio.run(check())
        print(f"   Bot: @{bot_info.username}")
        print(f"   Nome: {bot_info.first_name}")
        print(f"   ID: {bot_info.id}")
        print("✅ Conexão OK")
        return True

    except Exception as e:
        print(f"❌ Erro na conexão: {e}")
        return False


def test_send_message():
    """Testa envio de mensagem simples."""
    print("\n🧪 Teste 3: Envio de Mensagem")
    print("-" * 40)

    try:
        alert = TelegramAlert()
        alert.send(
            "🧪 <b>Teste do Swing Trade BR</b>\n\n"
            "Se você recebeu esta mensagem, o bot está funcionando!\n"
            "✅ Conexão OK"
        )
        print("   Mensagem enviada!")
        print("   Verifique seu Telegram")
        print("✅ Envio OK")
        return True

    except Exception as e:
        print(f"❌ Erro no envio: {e}")
        return False


def test_send_status():
    """Testa envio de status."""
    print("\n🧪 Teste 4: Envio de Status")
    print("-" * 40)

    try:
        alert = TelegramAlert()
        alert.send_status()
        print("   Status enviado!")
        print("✅ Status OK")
        return True

    except Exception as e:
        print(f"❌ Erro: {e}")
        return False


def test_send_analysis():
    """Testa envio de análise individual."""
    print("\n🧪 Teste 5: Envio de Análise")
    print("-" * 40)

    try:
        alert = TelegramAlert()
        alert.send_analysis("PETR4.SA")
        print("   Análise de PETR4.SA enviada!")
        print("✅ Análise OK")
        return True

    except Exception as e:
        print(f"❌ Erro: {e}")
        return False


def test_send_scan():
    """Testa envio de scan completo."""
    print("\n🧪 Teste 6: Envio de Scan Completo")
    print("-" * 40)

    try:
        alert = TelegramAlert()
        alert.send_scan()
        print("   Scan enviado!")
        print("✅ Scan OK")
        return True

    except Exception as e:
        print(f"❌ Erro: {e}")
        return False


def test_format_html():
    """Testa formatação HTML dos sinais."""
    print("\n🧪 Teste 7: Formatação HTML")
    print("-" * 40)

    from strategies.swing_strategy import SignalType

    # Cria sinal fake
    signal = type("TradeSignal", (), {
        "ticker": "TESTE3.SA",
        "signal": SignalType.BUY,
        "price": 25.50,
        "date": "2025-01-01",
        "stop_loss": 23.50,
        "take_profit": 28.50,
        "score": 75,
        "reasons": [
            "✅ Tendência de ALTA",
            "✅ EMA 9 cruzou EMA 21",
            "🔶 RSI 55 (aceitável)",
        ],
    })()

    try:
        alert = TelegramAlert()
        html = alert._format_signal_html(signal)

        assert "<b>" in html
        assert "TESTE3.SA" in html
        assert "COMPRA" in html
        assert "25.50" in html

        print(f"   HTML gerado ({len(html)} chars)")
        print("✅ Formatação OK")
        return True

    except Exception as e:
        print(f"❌ Erro: {e}")
        return False


def test_long_message():
    """Testa envio de mensagem longa (>4096 chars)."""
    print("\n🧪 Teste 8: Mensagem Longa")
    print("-" * 40)

    try:
        alert = TelegramAlert()

        # Cria mensagem com mais de 4096 caracteres
        text = "📊 <b>Teste de Mensagem Longa</b>\n\n"
        for i in range(200):
            text += f"Linha {i+1}: {'=' * 30}\n"

        print(f"   Tamanho: {len(text)} chars")
        alert.send(text)
        print("   Mensagem longa enviada (em partes)!")
        print("✅ Mensagem longa OK")
        return True

    except Exception as e:
        print(f"❌ Erro: {e}")
        return False


# ==================================================
# EXECUÇÃO
# ==================================================
if __name__ == "__main__":
    print("=" * 50)
    print("🧪 TESTES DO MÓDULO 3 - TELEGRAM")
    print("=" * 50)

    tests = [
        ("Configuração", test_config),
        ("Conexão", test_connection),
        ("Envio Mensagem", test_send_message),
        ("Envio Status", test_send_status),
        ("Envio Análise", test_send_analysis),
        ("Envio Scan", test_send_scan),
        ("Formatação HTML", test_format_html),
        ("Mensagem Longa", test_long_message),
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

        # Se config falhou, não roda os outros
        if name == "Configuração" and not results[-1][1]:
            print("\n⚠️ Configure o .env primeiro!")
            print("   TELEGRAM_BOT_TOKEN=seu_token")
            print("   TELEGRAM_CHAT_ID=seu_chat_id")
            break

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
        print("\n🎉 MÓDULO 3 COMPLETO!")
        print("   Para rodar o bot interativo:")
        print("   python -c \"from alerts.telegram_bot import TelegramBotInteractive; TelegramBotInteractive().run()\"")
        print("\n   Próximo: Módulo 4 - Dashboard Web")
    else:
        print("\n⚠️ Alguns testes falharam.")
        print("   Verifique seu .env e conexão")