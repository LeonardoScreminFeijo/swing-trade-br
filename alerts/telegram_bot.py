"""
Módulo de alertas via Telegram.
Envia sinais de trade, relatórios e status.
"""

import asyncio
from datetime import datetime
from loguru import logger

from telegram import Bot, Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

from config.settings import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
)
from data.collector import StockCollector
from strategies.swing_strategy import (
    SwingStrategy,
    SignalType,
)


class TelegramAlert:
    """Gerencia alertas e comandos via Telegram."""

    def __init__(self):
        if not TELEGRAM_BOT_TOKEN:
            raise ValueError(
                "TELEGRAM_BOT_TOKEN não configurado no .env"
            )
        if not TELEGRAM_CHAT_ID:
            raise ValueError(
                "TELEGRAM_CHAT_ID não configurado no .env"
            )

        self.bot = Bot(token=TELEGRAM_BOT_TOKEN)
        self.chat_id = TELEGRAM_CHAT_ID
        self.collector = StockCollector()
        self.strategy = SwingStrategy()
        logger.info("TelegramAlert inicializado")

    # ==================================================
    # ENVIO DE MENSAGENS
    # ==================================================
    async def _send_message(self, text: str):
        try:
            if len(text) > 4096:
                chunks = [
                    text[i:i + 4096]
                    for i in range(0, len(text), 4096)
                ]
                for chunk in chunks:
                    await self.bot.send_message(
                        chat_id=self.chat_id,
                        text=chunk,
                        parse_mode="HTML",
                    )
            else:
                await self.bot.send_message(
                    chat_id=self.chat_id,
                    text=text,
                    parse_mode="HTML",
                )
            logger.info(
                f"Mensagem enviada ({len(text)} chars)"
            )
        except Exception as e:
            logger.error(f"Erro ao enviar mensagem: {e}")

    def send(self, text: str):
        """Envio síncrono (wrapper)."""
        asyncio.run(self._send_message(text))

    # ==================================================
    # FORMATAÇÃO DE SINAIS
    # ==================================================
    def _format_signal_html(self, signal) -> str:
        """Formata sinal para HTML do Telegram."""
        icon = {
            SignalType.BUY: "🟢 COMPRA",
            SignalType.SELL: "🔴 VENDA",
            SignalType.HOLD: "⚪ MANTER",
        }[signal.signal]

        risk = signal.price - signal.stop_loss
        reward = signal.take_profit - signal.price
        rr = round(reward / risk, 1) if risk > 0 else 0

        text = (
            f"<b>{icon} - {signal.ticker}</b>\n"
            f"{'─' * 30}\n"
            f"💰 Preço: <b>R$ {signal.price:.2f}</b>\n"
            f"🛑 Stop Loss: R$ {signal.stop_loss:.2f} "
            f"(-R$ {risk:.2f})\n"
            f"🎯 Take Profit: R$ {signal.take_profit:.2f} "
            f"(+R$ {reward:.2f})\n"
            f"📊 R/R: 1:{rr}\n"
            f"⭐ Score: {signal.score}/100\n\n"
            f"<b>📋 Análise:</b>\n"
        )

        for reason in signal.reasons:
            text += f"  {reason}\n"

        return text

    # ==================================================
    # ALERTA DE SINAIS
    # ==================================================
    def send_signals(self, signals: list):
        """Envia sinais de trade para o Telegram."""
        buys = [
            s for s in signals
            if s.signal == SignalType.BUY
        ]
        sells = [
            s for s in signals
            if s.signal == SignalType.SELL
        ]

        if not buys and not sells:
            now = datetime.now().strftime("%d/%m/%Y %H:%M")
            text = (
                f"📊 <b>Relatório Diário</b> - {now}\n"
                f"{'─' * 30}\n"
                f"⚪ Nenhum sinal de COMPRA ou VENDA hoje.\n"
                f"📈 {len(signals)} ações analisadas.\n"
                f"Tudo em modo MANTER."
            )
            self.send(text)
            return

        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        text = (
            f"🔔 <b>SINAIS DE TRADE</b> - {now}\n"
            f"{'═' * 30}\n\n"
        )

        if buys:
            text += f"🟢 <b>{len(buys)} SINAL(IS) DE COMPRA:</b>\n\n"
            for signal in buys[:5]:
                text += self._format_signal_html(signal)
                text += "\n"

        if sells:
            text += f"🔴 <b>{len(sells)} SINAL(IS) DE VENDA:</b>\n\n"
            for signal in sells[:5]:
                text += self._format_signal_html(signal)
                text += "\n"

        holds = len(signals) - len(buys) - len(sells)
        text += (
            f"{'─' * 30}\n"
            f"📊 Resumo: {len(buys)} compra | "
            f"{len(sells)} venda | {holds} manter"
        )

        self.send(text)

    # ==================================================
    # RELATÓRIO DE STATUS
    # ==================================================
    def send_status(self):
        """Envia status do sistema."""
        summary = self.collector.get_database_summary()

        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        text = (
            f"📊 <b>Status do Sistema</b> - {now}\n"
            f"{'─' * 30}\n"
        )

        if summary:
            text += (
                f"📁 Ações no banco: "
                f"<b>{summary['total_tickers']}</b>\n"
                f"📈 Total de registros: "
                f"<b>{summary['total_records']}</b>\n\n"
                f"<b>Detalhes:</b>\n"
            )
            for item in summary.get("tickers", []):
                text += (
                    f"  {item['ticker']}: "
                    f"{item['records']} candles | "
                    f"Último: {item['last_date']}\n"
                )
        else:
            text += "❌ Banco de dados vazio"

        self.send(text)

    # ==================================================
    # ANÁLISE RÁPIDA DE UMA AÇÃO
    # ==================================================
    def send_analysis(self, ticker: str):
        """Envia análise de uma ação específica."""
        df = self.collector.get_prices(ticker, days=365)

        if df.empty:
            self.send(f"❌ Sem dados para {ticker}")
            return

        signal = self.strategy.analyze(df, ticker)
        text = self._format_signal_html(signal)
        self.send(text)

    # ==================================================
    # SCAN COMPLETO
    # ==================================================
    def send_scan(self):
        """Executa scan completo e envia resultados."""
        logger.info("Executando scan completo...")

        all_prices = self.collector.get_all_prices(days=365)

        if not all_prices:
            self.send("❌ Sem dados no banco. Rode --init")
            return

        signals = self.strategy.scan_all(all_prices)
        self.send_signals(signals)


# ==================================================
# BOT INTERATIVO (comandos do Telegram)
# ==================================================
class TelegramBotInteractive:
    """Bot interativo com comandos."""

    def __init__(self):
        if not TELEGRAM_BOT_TOKEN:
            raise ValueError(
                "TELEGRAM_BOT_TOKEN não configurado"
            )

        self.alert = TelegramAlert()
        self.app = Application.builder().token(
            TELEGRAM_BOT_TOKEN
        ).build()

        # Registra comandos
        self.app.add_handler(
            CommandHandler("start", self.cmd_start)
        )
        self.app.add_handler(
            CommandHandler("scan", self.cmd_scan)
        )
        self.app.add_handler(
            CommandHandler("status", self.cmd_status)
        )
        self.app.add_handler(
            CommandHandler("analyze", self.cmd_analyze)
        )
        self.app.add_handler(
            CommandHandler("help", self.cmd_help)
        )

        logger.info("Bot interativo configurado")

    # ----- COMANDOS -----
    async def cmd_start(
        self, update: Update,
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Comando /start."""
        text = (
            "🤖 <b>Swing Trade BR Bot</b>\n\n"
            "Comandos disponíveis:\n"
            "/scan - Scanner de oportunidades\n"
            "/status - Status do sistema\n"
            "/analyze TICKER - Análise de ação\n"
            "/help - Ajuda\n\n"
            f"Chat ID: <code>{update.effective_chat.id}</code>"
        )
        await update.message.reply_text(
            text, parse_mode="HTML"
        )

    async def cmd_scan(
        self, update: Update,
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Comando /scan - executa scanner."""
        await update.message.reply_text(
            "🔍 Executando scanner... aguarde"
        )

        all_prices = self.alert.collector.get_all_prices(
            days=365
        )

        if not all_prices:
            await update.message.reply_text(
                "❌ Sem dados no banco"
            )
            return

        signals = self.alert.strategy.scan_all(all_prices)

        buys = [
            s for s in signals
            if s.signal == SignalType.BUY
        ]
        sells = [
            s for s in signals
            if s.signal == SignalType.SELL
        ]

        if not buys and not sells:
            text = (
                "⚪ Nenhum sinal de COMPRA ou VENDA.\n"
                f"📈 {len(signals)} ações em MANTER."
            )
            await update.message.reply_text(text)
            return

        text = "🔔 <b>SINAIS ENCONTRADOS:</b>\n\n"

        for signal in buys[:5]:
            text += self.alert._format_signal_html(signal)
            text += "\n"

        for signal in sells[:3]:
            text += self.alert._format_signal_html(signal)
            text += "\n"

        await update.message.reply_text(
            text, parse_mode="HTML"
        )

    async def cmd_status(
        self, update: Update,
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Comando /status."""
        summary = self.alert.collector.get_database_summary()

        text = "📊 <b>Status do Sistema</b>\n\n"

        if summary:
            text += (
                f"📁 Ações: {summary['total_tickers']}\n"
                f"📈 Registros: {summary['total_records']}\n"
            )
        else:
            text += "❌ Banco vazio"

        await update.message.reply_text(
            text, parse_mode="HTML"
        )

    async def cmd_analyze(
        self, update: Update,
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Comando /analyze TICKER."""
        if not context.args:
            await update.message.reply_text(
                "Uso: /analyze PETR4.SA"
            )
            return

        ticker = context.args[0].upper()
        if not ticker.endswith(".SA"):
            ticker += ".SA"

        df = self.alert.collector.get_prices(
            ticker, days=365
        )

        if df.empty:
            await update.message.reply_text(
                f"❌ Sem dados para {ticker}"
            )
            return

        signal = self.alert.strategy.analyze(df, ticker)
        text = self.alert._format_signal_html(signal)

        await update.message.reply_text(
            text, parse_mode="HTML"
        )

    async def cmd_help(
        self, update: Update,
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Comando /help."""
        text = (
            "🤖 <b>Comandos:</b>\n\n"
            "/scan - Scanner completo\n"
            "/status - Status do banco\n"
            "/analyze PETR4 - Análise de ação\n"
            "/help - Esta mensagem"
        )
        await update.message.reply_text(
            text, parse_mode="HTML"
        )

    # ----- INICIAR BOT -----
    def run(self):
        logger.info("Iniciando bot Telegram...")
        print("🤖 Bot Telegram rodando!")
        print("   Envie /start no Telegram")
        print("   Ctrl+C para parar")
        self.app.run_polling()