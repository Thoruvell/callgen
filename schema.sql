-- CallGen Database Schema
-- Схема базы данных для системы управления кампаниями дозвона

-- Создание базы данных
CREATE DATABASE IF NOT EXISTS callgen CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE callgen;

-- Таблица кампаний
CREATE TABLE IF NOT EXISTS campaigns (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(255) NOT NULL,
    context VARCHAR(100) NOT NULL,
    extension VARCHAR(50) NOT NULL,
    caller_id VARCHAR(50) NOT NULL,
    channel_prefix VARCHAR(100) NOT NULL,
    wait_time INT DEFAULT 30,
    retry_time INT DEFAULT 300,
    max_retries INT DEFAULT 3,
    call_rate INT DEFAULT 10,
    time_window_start TIME NOT NULL,
    time_window_end TIME NOT NULL,
    active BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_active (active),
    INDEX idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Таблица номеров
CREATE TABLE IF NOT EXISTS numbers (
    id INT PRIMARY KEY AUTO_INCREMENT,
    campaign_id INT NOT NULL,
    phone_number VARCHAR(50) NOT NULL,
    status ENUM('new', 'sent', 'done', 'error') DEFAULT 'new',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    sent_at DATETIME DEFAULT NULL,
    FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE,
    INDEX idx_campaign_status (campaign_id, status),
    INDEX idx_created (created_at),
    INDEX idx_sent (sent_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Создание пользователя для приложения
CREATE USER IF NOT EXISTS 'callgen'@'localhost' IDENTIFIED BY 'callgen123';
GRANT ALL PRIVILEGES ON callgen.* TO 'callgen'@'localhost';
FLUSH PRIVILEGES;

-- Примеры данных для тестирования (опционально)
/*
INSERT INTO campaigns (name, context, extension, caller_id, channel_prefix, time_window_start, time_window_end) 
VALUES 
    ('Тестовая кампания', 'default', 's', 'Company', 'SIP/trunk/', '09:00:00', '18:00:00'),
    ('Информационная рассылка', 'campaign', '100', 'Info Service', 'SIP/gw/', '10:00:00', '17:00:00');

INSERT INTO numbers (campaign_id, phone_number) 
VALUES 
    (1, '79001234567'),
    (1, '79009876543'),
    (1, '79005555555');
*/
