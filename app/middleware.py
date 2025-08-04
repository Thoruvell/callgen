"""
Middleware для обработки аутентификации и истекших токенов
"""
from fastapi import Request
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
import logging

from auth import decode_access_token

logger = logging.getLogger(__name__)

class AuthMiddleware(BaseHTTPMiddleware):
    """Middleware для проверки токенов"""
    
    # Пути, которые не требуют аутентификации
    PUBLIC_PATHS = [
        "/login",
        "/logout",
        "/static",
        "/favicon.ico",
        "/docs",
        "/redoc",
        "/openapi.json"
    ]
    
    async def dispatch(self, request: Request, call_next):
        # Проверяем, требует ли путь аутентификации
        path = request.url.path
        
        # Пропускаем публичные пути
        if any(path.startswith(public_path) for public_path in self.PUBLIC_PATHS):
            response = await call_next(request)
            return response
        
        # Получаем токен из cookies
        access_token = request.cookies.get("access_token")
        
        if access_token:
            # Проверяем валидность токена
            payload = decode_access_token(access_token)
            
            if payload is None:
                # Токен истек или невалидный
                logger.info(f"Invalid or expired token for path: {path}")
                
                # Для API запросов возвращаем 401
                if path.startswith("/api/") or request.headers.get("accept", "").startswith("application/json"):
                    from fastapi.responses import JSONResponse
                    return JSONResponse(
                        status_code=401,
                        content={"detail": "Token expired or invalid"}
                    )
                
                # Для обычных страниц перенаправляем на login
                response = RedirectResponse(
                    url="/login?message=Сессия истекла. Пожалуйста, войдите снова.",
                    status_code=303
                )
                response.delete_cookie("access_token")
                return response
        
        # Продолжаем обработку запроса
        response = await call_next(request)
        return response

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware для добавления заголовков безопасности"""
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Добавляем заголовки безопасности
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        return response
