# config/settings.py

import os
from dotenv import load_dotenv

load_dotenv()

# ============================================
# LISTA DE AÇÕES PARA MONITORAR
# ============================================
# As mais líquidas da B3

WATCHLIST = [
    "PETR4.SA",   # Petrobras
    "VALE3.SA",   # Vale
    "ITUB4.SA",   # Itaú
    "BBDC4.SA",   # Bradesco
    "ABEV3.SA",   # Ambev
    "WEGE3.SA",   # WEG
    "RENT3.SA",   # Localiza
    "BBAS3.SA",   # Banco do Brasil
    "PRIO3.SA",   # PetroRio
    "MGLU3.SA",   # Magazine Luiza
    "GGBR4.SA",   # Gerdau
    "SUZB3.SA",   # Suzano
    "RADL3.SA",   # Raia Drogasil
    "EQTL3.SA",   # Equatorial
    "B3SA3.SA",   # B3
]

# ============================================
# BANCO DE DADOS
# ============================================

DATABASE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "database",
    "swing_trade.db"
)
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# ============================================
# COLETA DE DADOS
# ============================================
# Período padrão para dados históricos (em dias)

HISTORICAL_PERIOD_DAYS = 365 

# Intervalo dos candles
CANDLE_INTERVAL = "1d"  # Diário

# ============================================
# LOGS
# ============================================

LOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "logs",
    "app.log"
)

# ============================================
# TELEGRAM (TODO)
# ============================================

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")