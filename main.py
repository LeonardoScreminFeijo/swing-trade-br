import schedule
import time
from loguru import logger

from config.settings import LOG_PATH
from data.collector import StockCollector


# ============================================
# CONFIGURAÇÃO DE LOGS
# ============================================
logger.add(
    LOG_PATH,
    rotation="1 MB",
    retention="30 days",
    level="INFO",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
)


# ============================================
# FUNÇÕES DO SISTEMA
# ============================================
def first_run():
    """
    Primeira execução: coleta todo o histórico.
    Rode apenas 1 vez.
    """
    logger.info("🚀 PRIMEIRA EXECUÇÃO - Coletando histórico completo")

    collector = StockCollector()
    results = collector.collect_all()

    # Mostra resumo
    print("\n" + "=" * 60)
    print("📊 RESUMO DA COLETA INICIAL")
    print("=" * 60)

    for ticker, result in results.items():
        status = result.get("status", "unknown")
        if status == "success":
            print(
                f"  ✅ {ticker}: "
                f"{result['new_records']} registros salvos"
            )
        else:
            print(
                f"  ❌ {ticker}: "
                f"{result.get('message', 'Erro desconhecido')}"
            )

    # Mostra resumo do banco
    summary = collector.get_database_summary()
    if not summary.empty:
        print("\n" + "=" * 60)
        print("🗄️  RESUMO DO BANCO DE DADOS")
        print("=" * 60)
        print(summary.to_string(index=False))

    print("\n✅ Coleta inicial finalizada!")


def daily_update():
    """
    Atualização diária: coleta apenas dados novos.
    Configurada para rodar automaticamente.
    """
    logger.info("📡 ATUALIZAÇÃO DIÁRIA INICIADA")

    collector = StockCollector()
    results = collector.update_all()

    success = sum(
        1 for r in results.values() if r.get("status") == "success"
    )
    errors = sum(
        1 for r in results.values() if r.get("status") == "error"
    )
    total_new = sum(
        r.get("new_records", 0) for r in results.values()
    )

    logger.info(
        f"📊 Resumo: {success} OK | {errors} erros | "
        f"{total_new} novos registros"
    )


def show_status():
    """Mostra o status atual do banco de dados."""
    collector = StockCollector()

    print("\n" + "=" * 60)
    print("📊 STATUS DO SISTEMA")
    print("=" * 60)

    summary = collector.get_database_summary()
    if summary.empty:
        print("  ⚠️  Banco de dados vazio! Rode: python main.py --init")
    else:
        print(summary.to_string(index=False))

    print("\n📈 ÚLTIMOS PREÇOS:")
    print("-" * 60)
    for ticker in collector.watchlist:
        price = collector.get_latest_price(ticker)
        if price:
            print(
                f"  {price['ticker']:10s} | "
                f"{price['date']} | "
                f"R$ {price['close']:.2f} | "
                f"Vol: {price['volume']:>12,}"
            )


def run_scheduler():
    """
    Roda o agendador automático.
    Atualiza os dados todo dia às 18:30
    (após o fechamento do mercado B3).
    """
    logger.info("⏰ Agendador iniciado")
    print("⏰ Agendador automático ativo!")
    print("   📅 Atualização diária às 18:30")
    print("   Pressione Ctrl+C para parar\n")

    # Agenda a atualização diária
    schedule.every().monday.at("18:30").do(daily_update)
    schedule.every().tuesday.at("18:30").do(daily_update)
    schedule.every().wednesday.at("18:30").do(daily_update)
    schedule.every().thursday.at("18:30").do(daily_update)
    schedule.every().friday.at("18:30").do(daily_update)

    # Loop principal
    while True:
        schedule.run_pending()
        next_run = schedule.next_run()
        if next_run:
            print(
                f"\r⏳ Próxima execução: {next_run:%d/%m/%Y %H:%M:%S}",
                end="",
                flush=True,
            )
        time.sleep(60)  # Verifica a cada 1 minuto


# ============================================
# PONTO DE ENTRADA
# ============================================
if __name__ == "__main__":
    import sys

    print("=" * 60)
    print("🏠 SWING TRADE BR - Sistema de Análise")
    print("=" * 60)

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "--init":
            first_run()

        elif command == "--update":
            daily_update()

        elif command == "--status":
            show_status()

        elif command == "--scheduler":
            run_scheduler()

        elif command == "--help":
            print("""
Comandos disponíveis:

  python main.py --init        Primeira execução (coleta histórico)
  python main.py --update      Atualização manual (dados novos)
  python main.py --status      Mostra status do banco de dados
  python main.py --scheduler   Inicia agendador automático
  python main.py --help        Mostra esta ajuda
            """)
        else:
            print(f"❌ Comando desconhecido: {command}")
            print("   Use: python main.py --help")

    else:
        print("Use: python main.py --help")