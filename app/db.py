"""
Модуль работы с базой данных
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import NullPool
import logging
import constants
from models import Base

logger = logging.getLogger(__name__)

# Строка подключения
DATABASE_URL = f"""mysql+mysqlconnector://{constants.DB_USER}:{constants.DB_PASSWORD}
    @{constants.DB_HOST}:{constants.DB_PORT}/{constants.DB_NAME}"""

# Создание движка
engine = create_engine(
    DATABASE_URL,
    poolclass=NullPool,  # Для избежания проблем с потоками
    echo=False  # Отключить логирование SQL запросов
)

# Создание фабрики сессий
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Инициализация базы данных (создание таблиц)"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")
        raise

def get_db() -> Session:
    """Получение сессии БД для использования в зависимостях FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
