# Gerenciamento do banco

# data/database.py

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from contextlib import contextmanager
from loguru import logger

from config.settings import DATABASE_URL, DATABASE_PATH
from data.models import Base


class DatabaseManager:
    """Gerencia conexão e operações com o banco de dados."""

    def __init__(self):
        # Garante que a pasta do banco existe
        os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

        # Cria o engine (conexão com o banco)
        self.engine = create_engine(DATABASE_URL, echo=False)

        # Cria as tabelas se não existirem
        Base.metadata.create_all(self.engine)

        # Fábrica de sessões
        self.SessionLocal = sessionmaker(bind=self.engine)

        logger.info(f"Banco de dados inicializado: {DATABASE_PATH}")

    @contextmanager
    def get_session(self):
        """
        Context manager para sessões seguras.
        """
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Erro na sessão do banco: {e}")
            raise
        finally:
            session.close()

    def clear_table(self, model):
        """Limpa todos os registros de uma tabela."""
        with self.get_session() as session:
            deleted = session.query(model).delete()
            logger.warning(
                f"Tabela {model.__tablename__} limpa: "
                f"{deleted} registros removidos"
            )
            return deleted


# Instância global (singleton)
db = DatabaseManager()