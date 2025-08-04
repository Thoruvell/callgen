"""
Модуль аутентификации с улучшенной обработкой истекших токенов
"""
import os
import jwt
from datetime import datetime, timedelta
from fastapi import HTTPException, Cookie, Request
from fastapi.responses import RedirectResponse
from typing import Optional
import hashlib

# Конфигурация
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24

# Простая аутентификация (в продакшене использовать БД)
USERS = {
    "admin": hashlib.sha256("admin123".encode()).hexdigest(),
    "operator": hashlib.sha256("operator123".encode()).hexdigest()
}

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверка пароля"""
    return hashlib.sha256(plain_password.encode()).hexdigest() == hashed_password

def authenticate_user(username: str, password: str) -> bool:
    """Аутентификация пользователя"""
    if username not in USERS:
        return False
    return verify_password(password, USERS[username])

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Создание JWT токена"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str):
    """Декодирование JWT токена"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None  # Вместо исключения возвращаем None
    except jwt.JWTError:
        return None

def get_current_user(request: Request, access_token: Optional[str] = Cookie(None)):
    """Получение текущего пользователя из токена с обработкой истекших токенов"""
    if not access_token:
        # Если нет токена, перенаправляем на страницу входа
        raise HTTPException(
            status_code=303,
            detail="Not authenticated",
            headers={"Location": "/login"}
        )
    
    # Декодируем токен
    payload = decode_access_token(access_token)
    
    if payload is None:
        # Токен недействителен или истек
        # Создаем response с удалением cookie и перенаправлением
        response = RedirectResponse(url="/login", status_code=303)
        response.delete_cookie("access_token")
        # Для API endpoints возвращаем JSON ошибку
        if request.url.path.startswith("/api/"):
            raise HTTPException(
                status_code=401,
                detail="Token expired or invalid"
            )
        # Для обычных страниц делаем редирект
        raise HTTPException(
            status_code=303,
            detail="Session expired",
            headers={
                "Location": "/login?message=Session expired. Please login again.",
                "Set-Cookie": "access_token=; Max-Age=0; Path=/; HttpOnly"
            }
        )
    
    username = payload.get("sub")
    if username is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )
    
    return username

def get_current_user_optional(access_token: Optional[str] = Cookie(None)) -> Optional[str]:
    """Получение текущего пользователя без обязательной авторизации"""
    if not access_token:
        return None
    
    payload = decode_access_token(access_token)
    if payload is None:
        return None
    
    return payload.get("sub")
