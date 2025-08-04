"""
Модели базы данных для CallGen
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Time, Enum, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

Base = declarative_base()

class NumberStatus(enum.Enum):
    """Статусы номеров"""
    NEW = "new"
    SENT = "sent"
    DONE = "done"
    ERROR = "error"

class Campaign(Base):
    """Модель кампании дозвона"""
    __tablename__ = "campaigns"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    context = Column(String(100), nullable=False)
    extension = Column(String(50), nullable=False)
    caller_id = Column(String(50), nullable=False)
    channel_prefix = Column(String(100), nullable=False)
    wait_time = Column(Integer, default=30)
    retry_time = Column(Integer, default=300)
    max_retries = Column(Integer, default=3)
    call_rate = Column(Integer, default=10)  # звонков в минуту
    time_window_start = Column(Time, nullable=False)
    time_window_end = Column(Time, nullable=False)
    active = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Отношения
    numbers = relationship("Number", back_populates="campaign", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Campaign(id={self.id}, name='{self.name}', active={self.active})>"

class Number(Base):
    """Модель телефонного номера"""
    __tablename__ = "numbers"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False)
    phone_number = Column(String(50), nullable=False)
    status = Column(Enum(NumberStatus), default=NumberStatus.NEW)
    created_at = Column(DateTime, default=datetime.utcnow)
    sent_at = Column(DateTime, nullable=True)
    
    # Отношения
    campaign = relationship("Campaign", back_populates="numbers")
    
    def __repr__(self):
        return f"<Number(id={self.id}, phone='{self.phone_number}', status={self.status.value})>"
