"""
Генератор .call файлов для Asterisk
"""
import os
import shutil
import time
from datetime import datetime
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Пути
TMP_DIR = "/tmp/callgen"
ASTERISK_SPOOL_DIR = "/var/spool/asterisk/outgoing"

# Создание директории для временных файлов
Path(TMP_DIR).mkdir(parents=True, exist_ok=True)

class CallFileGenerator:
    """Генератор .call файлов"""
    
    @staticmethod
    def generate_call_file(campaign, phone_number):
        """
        Генерация .call файла для конкретного номера
        
        Args:
            campaign: объект кампании
            phone_number: телефонный номер
            
        Returns:
            путь к созданному файлу или None в случае ошибки
        """
        try:
            # Формирование имени файла
            timestamp = int(time.time() * 1000000)  # микросекунды для уникальности
            filename = f"campaign_{campaign.id}_{phone_number}_{timestamp}.call"
            tmp_path = os.path.join(TMP_DIR, filename)

            # Формирование содержимого .call файла
            content = f"""Channel: {campaign.channel_prefix}/{phone_number}@{campaign.context}
MaxRetries: {campaign.max_retries}
RetryTime: {campaign.retry_time}
WaitTime: {campaign.wait_time}
Context: {campaign.context}
Extension: {campaign.extension}
Priority: 1
CallerID: "{campaign.caller_id}"
"""
            
            # Запись файла
            with open(tmp_path, 'w') as f:
                f.write(content)
            
            # Установка прав доступа
            os.chmod(tmp_path, 0o666)
            
            logger.info(f"Generated call file: {filename}")
            return tmp_path
            
        except Exception as e:
            logger.error(f"Error generating call file for {phone_number}: {e}")
            return None
    
    @staticmethod
    def deploy_call_file(tmp_path):
        """
        Перемещение .call файла в каталог Asterisk
        
        Args:
            tmp_path: путь к временному файлу
            
        Returns:
            True в случае успеха, False в случае ошибки
        """
        try:
            if not os.path.exists(tmp_path):
                logger.error(f"Temporary file not found: {tmp_path}")
                return False
            
            # Имя файла
            filename = os.path.basename(tmp_path)
            spool_path = os.path.join(ASTERISK_SPOOL_DIR, filename)
            
            # Атомарное перемещение файла
            shutil.move(tmp_path, spool_path)
            
            logger.info(f"Deployed call file to Asterisk: {filename}")
            return True
            
        except PermissionError:
            logger.error(f"Permission denied when deploying to {ASTERISK_SPOOL_DIR}")
            return False
        except Exception as e:
            logger.error(f"Error deploying call file: {e}")
            return False
    
    @staticmethod
    def cleanup_old_files():
        """Очистка старых временных файлов (старше 1 часа)"""
        try:
            current_time = time.time()
            for filename in os.listdir(TMP_DIR):
                filepath = os.path.join(TMP_DIR, filename)
                if os.path.isfile(filepath):
                    file_age = current_time - os.path.getmtime(filepath)
                    if file_age > 3600:  # 1 час
                        os.remove(filepath)
                        logger.debug(f"Cleaned up old file: {filename}")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
