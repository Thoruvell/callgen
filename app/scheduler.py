"""
Планировщик для обработки кампаний дозвона
"""
import threading
import time
import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from db import SessionLocal
from models import Campaign, Number, NumberStatus
from callfile_generator import CallFileGenerator

logger = logging.getLogger(__name__)

class CallScheduler:
    """Планировщик звонков"""
    
    def __init__(self, check_interval=1):
        """
        Инициализация планировщика
        
        Args:
            check_interval: интервал проверки в секундах
        """
        self.check_interval = check_interval
        self.running = False
        self.thread = None
        self.generator = CallFileGenerator()
        self.last_call_times = {}  # Словарь для отслеживания времени последнего звонка по кампании
    
    def start(self):
        """Запуск планировщика"""
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
            logger.info("Scheduler started")
    
    def stop(self):
        """Остановка планировщика"""
        self.running = False
        if self.thread:
            self.thread.join()
        logger.info("Scheduler stopped")
    
    def _run(self):
        """Основной цикл планировщика"""
        while self.running:
            try:
                self._process_campaigns()
                
                # Периодическая очистка старых файлов
                if int(time.time()) % 3600 == 0:  # каждый час
                    self.generator.cleanup_old_files()
                
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")
            
            time.sleep(self.check_interval)
    
    def _process_campaigns(self):
        """Обработка активных кампаний"""
        db = SessionLocal()
        try:
            # Получаем активные кампании
            active_campaigns = db.query(Campaign).filter(Campaign.active == True).all()
            
            for campaign in active_campaigns:
                # Проверяем временное окно
                if not self._is_in_time_window(campaign):
                    continue
                
                # Проверяем интервал между звонками
                if not self._can_make_call(campaign):
                    continue
                
                # Получаем следующий номер для обзвона
                next_number = db.query(Number).filter(
                    Number.campaign_id == campaign.id,
                    Number.status == NumberStatus.NEW
                ).first()
                
                if next_number:
                    # Генерируем и отправляем .call файл
                    if self._process_number(campaign, next_number):
                        # Обновляем статус номера
                        next_number.status = NumberStatus.SENT
                        next_number.sent_at = datetime.utcnow()
                        db.commit()
                        
                        # Обновляем время последнего звонка
                        self.last_call_times[campaign.id] = time.time()
                        
                        logger.info(f"Processed number {next_number.phone_number} for campaign {campaign.name}")
                    else:
                        # В случае ошибки помечаем номер
                        next_number.status = NumberStatus.ERROR
                        db.commit()
        
        finally:
            db.close()
    
    def _is_in_time_window(self, campaign):
        """Проверка, находимся ли в разрешенном временном окне"""
        now = datetime.now().time()
        return campaign.time_window_start <= now <= campaign.time_window_end
    
    def _can_make_call(self, campaign):
        """Проверка, можно ли сделать звонок согласно ограничению скорости"""
        if campaign.id not in self.last_call_times:
            return True
        
        # Расчет минимального интервала между звонками
        min_interval = 60.0 / campaign.call_rate  # секунд между звонками
        time_since_last = time.time() - self.last_call_times[campaign.id]
        
        return time_since_last >= min_interval
    
    def _process_number(self, campaign, number):
        """
        Обработка конкретного номера
        
        Args:
            campaign: объект кампании
            number: объект номера
            
        Returns:
            True в случае успеха, False в случае ошибки
        """
        try:
            # Генерация .call файла
            tmp_path = self.generator.generate_call_file(campaign, number.phone_number)
            if not tmp_path:
                return False
            
            # Развертывание файла в Asterisk
            return self.generator.deploy_call_file(tmp_path)
            
        except Exception as e:
            logger.error(f"Error processing number {number.phone_number}: {e}")
            return False
