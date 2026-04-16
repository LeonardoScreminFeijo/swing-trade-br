import sys
import schedule
import time
from datetime import datetime
from loguru import logger

from config.settings import LOG_PATH
from data.collector import StockCollector
from strategies.swing_strategy import SwingStrategy, SignalType

# Configura log
logger.add(LOG_PATH, rotation="1 MB", retention="30 days")


def first_run():
    """Coleta histórica inicial."""
    print("=" * 50)
    print("📥 COLETA HISTÓRICA INICIAL")
    print("=" * 50)

    collector = StockCollector()
    collector.collect_all()
    collector.show_status()


def daily_update():
    """Atualização diária."""
    print("=" * 50)
    print(f"🔄 ATUALIZAÇÃO DIÁRIA - {datetime.now():%d/%m/%Y %H:%M}")
    print("=" * 50)

    collector = StockCollector()
    collector.update_all()


def show_status():
    """Status do banco."""
    collector = StockCollector()
    collector.show_status()


def run_scan():
    """Scanner de oportunidades."""
    collector = StockCollector()
    strategy = SwingStrategy()

    all_prices = collector.get_all_prices(days=365)

    if not all_prices:
        print("❌ Sem dados. Rode: python main.py --init")
        return

    signals = strategy.scan_all(all_prices)

    buys = [s for s in signals if s.signal == SignalType.BUY]
    sells = [s for s in signals if s.signal == SignalType.SELL]

    if buys:
        print(f"\n🟢 SINAIS DE COMPRA ({len(buys)}):")
        for signal in buys:
            print(SwingStrategy.format_signal(signal))

    if sells:
        print(f"\n🔴 SINAIS DE VENDA ({len(sells)}):")
        for signal in sells:
            print(SwingStrategy.format_signal(signal))

    if not buys and not sells:
        print("\n⚪ Nenhum sinal de COMPRA ou VENDA hoje.")


def send_telegram():
    """Envia scan via Telegram."""
    try:
        from alerts.telegram_bot import TelegramAlert
        alert = TelegramAlert()
        alert.send_scan()
        print("✅ Scan enviado via Telegram!")
    except Exception as e:
        print(f"❌ Erro: {e}")
        print("   Verifique seu .env")


def run_bot():
    """Inicia bot interativo do Telegram."""
    try:
        from alerts.telegram_bot import TelegramBotInteractive
        bot = TelegramBotInteractive()
        bot.run()
    except Exception as e:
        print(f"❌ Erro: {e}")
        print("   Verifique seu .env")


def run_scheduler():
    """Agendador automático."""
    print("=" * 50)
    print("⏰ AGENDADOR AUTOMÁTICO")
    print("=" * 50)
    print("   18:30 - Atualização diária + Scan + Telegram")
    print("   Ctrl+C para parar")
    print("=" * 50)

    def daily_job():
        """Job diário completo."""
        logger.info("Executando job diário...")
        daily_update()
        run_scan()
        try:
            send_telegram()
        except Exception as e:
            logger.error(f"Erro no Telegram: {e}")

    schedule.every().day.at("18:30").do(daily_job)

    while True:
        schedule.run_pending()
        time.sleep(60)


def show_help():
    """Mostra ajuda."""
    print(__doc__)


# ==================================================
# MAIN
# ==================================================
if __name__ == "__main__":
    commands = {
        "--init": first_run,
        "--update": daily_update,
        "--status": show_status,
        "--scan": run_scan,
        "--telegram": send_telegram,
        "--bot": run_bot,
        "--scheduler": run_scheduler,
        "--help": show_help,
    }

    if len(sys.argv) < 2:
        show_help()
        sys.exit(0)

    cmd = sys.argv[1].lower()

    if cmd in commands:
        commands[cmd]()
    else:
        print(f"❌ Comando desconhecido: {cmd}")
        show_help()