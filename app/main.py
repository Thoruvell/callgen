#!/usr/bin/env python3
"""
CallGen - Веб-сервис для управления кампаниями дозвона
"""
import os
import logging
from fastapi import FastAPI, Depends, HTTPException, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from math import ceil
import csv as csv_module
import csv
import io
import urllib.parse
from typing import Optional, List
from fastapi.responses import StreamingResponse

from db import get_db, init_db
from models import Campaign, Number, NumberStatus
from auth import authenticate_user, create_access_token, get_current_user
from scheduler import CallScheduler

# Добавлено для нормальной работы с COCKIE
from middleware import AuthMiddleware, SecurityHeadersMiddleware

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация приложения
app = FastAPI(title="CallGen", version="1.0.0")

# Статические файлы и шаблоны
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Инициализация планировщика
scheduler = CallScheduler()

# После создания app добавьте:
app.add_middleware(AuthMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

@app.on_event("startup")
async def startup_event():
    """Инициализация при запуске"""
    init_db()
    scheduler.start()
    logger.info("CallGen service started")

@app.on_event("shutdown")
async def shutdown_event():
    """Остановка планировщика при завершении"""
    scheduler.stop()
    logger.info("CallGen service stopped")

# Маршруты аутентификации
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Страница входа"""
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    remember: bool = Form(False)
):
    """Обработка входа"""
    if authenticate_user(username, password):
        # Устанавливаем время жизни токена
        if remember:
            expires_delta = timedelta(days=30)  # 30 дней
        else:
            expires_delta = timedelta(hours=24)  # 24 часа

        token = create_access_token({"sub": username}, expires_delta)
        response = RedirectResponse(url="/", status_code=302)
        response = RedirectResponse(url="/", status_code=302)
        #return RedirectResponse(
        #url=f"/campaigns/{campaign_id}/numbers?page=1&message={message}",
        #url=f"/campaigns/1/numbers?page=1&message={1}",
        #status_code=302
    #)

        # Устанавливаем cookie с соответствующим временем жизни
        max_age = int(expires_delta.total_seconds()) if remember else None
        response.set_cookie(
            key="access_token",
            value=token,
            httponly=True,
            max_age=max_age,
            secure=False,  # Установите True для HTTPS
            samesite="lax"
        )
        return response

    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": "Неверный логин или пароль"
    })
@app.get("/logout")
async def logout():
    """Выход из системы"""
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("access_token")
    return response

# Главная страница - список кампаний
@app.get("/", response_class=HTMLResponse)
async def index(request: Request, current_user: str = Depends(get_current_user), db: Session = Depends(get_db)):
    """Главная страница со списком кампаний"""
    campaigns = db.query(Campaign).all()
    for campaign in campaigns:
        campaign.total_numbers = db.query(Number).filter(Number.campaign_id == campaign.id).count()
        campaign.sent_numbers = db.query(Number).filter(
            Number.campaign_id == campaign.id,
            Number.status.in_([NumberStatus.SENT, NumberStatus.DONE])
        ).count()

    return templates.TemplateResponse("index.html", {
        "request": request,
        "campaigns": campaigns,
        "user": current_user
    })

# Создание кампании
@app.get("/campaigns/create", response_class=HTMLResponse)
async def create_campaign_page(request: Request, current_user: str = Depends(get_current_user)):
    """Страница создания кампании"""
    return templates.TemplateResponse("campaign_form.html", {
        "request": request,
        "user": current_user,
        "campaign": None
    })

@app.post("/campaigns/create")
async def create_campaign(
    request: Request,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    name: str = Form(...),
    context: str = Form(...),
    extension: str = Form(...),
    caller_id: str = Form(...),
    channel_prefix: str = Form(...),
    wait_time: int = Form(...),
    retry_time: int = Form(...),
    max_retries: int = Form(...),
    call_rate: int = Form(...),
    time_window_start: str = Form(...),
    time_window_end: str = Form(...)
):
    """Создание новой кампании"""
    campaign = Campaign(
        name=name,
        context=context,
        extension=extension,
        caller_id=caller_id,
        channel_prefix=channel_prefix,
        wait_time=wait_time,
        retry_time=retry_time,
        max_retries=max_retries,
        call_rate=call_rate,
        time_window_start=datetime.strptime(time_window_start, "%H:%M").time(),
        time_window_end=datetime.strptime(time_window_end, "%H:%M").time(),
        active=False
    )
    db.add(campaign)
    db.commit()

    return RedirectResponse(url="/", status_code=302)

# Редактирование кампании
@app.get("/campaigns/{campaign_id}/edit", response_class=HTMLResponse)
async def edit_campaign_page(
    request: Request,
    campaign_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Страница редактирования кампании"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    return templates.TemplateResponse("campaign_form.html", {
        "request": request,
        "user": current_user,
        "campaign": campaign
    })

@app.post("/campaigns/{campaign_id}/edit")
async def update_campaign(
    campaign_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    name: str = Form(...),
    context: str = Form(...),
    extension: str = Form(...),
    caller_id: str = Form(...),
    channel_prefix: str = Form(...),
    wait_time: int = Form(...),
    retry_time: int = Form(...),
    max_retries: int = Form(...),
    call_rate: int = Form(...),
    time_window_start: str = Form(...),
    time_window_end: str = Form(...)
):
    """Обновление кампании"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    campaign.name = name
    campaign.context = context
    campaign.extension = extension
    campaign.caller_id = caller_id
    campaign.channel_prefix = channel_prefix
    campaign.wait_time = wait_time
    campaign.retry_time = retry_time
    campaign.max_retries = max_retries
    campaign.call_rate = call_rate
    campaign.time_window_start = datetime.strptime(time_window_start, "%H:%M").time()
    campaign.time_window_end = datetime.strptime(time_window_end, "%H:%M").time()

    db.commit()

    return RedirectResponse(url="/", status_code=302)

# Управление статусом кампании
@app.post("/campaigns/{campaign_id}/toggle")
async def toggle_campaign(
    campaign_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Включение/выключение кампании"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    campaign.active = not campaign.active
    db.commit()

    return RedirectResponse(url="/", status_code=302)

# Удаление кампании
@app.post("/campaigns/{campaign_id}/delete")
async def delete_campaign(
    campaign_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удаление кампании"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    # Удаляем связанные номера
    db.query(Number).filter(Number.campaign_id == campaign_id).delete()
    db.delete(campaign)
    db.commit()

    return RedirectResponse(url="/", status_code=302)

# Загрузка номеров с пагинацией
@app.get("/campaigns/{campaign_id}/numbers", response_class=HTMLResponse)
async def numbers_page(
    request: Request,
    campaign_id: int,
    page: int = 1,
    per_page: int = 20,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = 'id',
    sort_order: str = 'desc',
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Страница управления номерами с пагинацией, поиском и сортировкой"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")
    
    # Базовый запрос
    query = db.query(Number).filter(Number.campaign_id == campaign_id)
    
    # Фильтрация по статусу если указан
    if status_filter and status_filter in ['new', 'sent', 'done', 'error']:
        query = query.filter(Number.status == NumberStatus(status_filter))
    
    # Поиск по номеру
    if search:
        # Очищаем поисковый запрос от нецифровых символов для поиска по номеру
        search_digits = re.sub(r'\D', '', search)
        if search_digits:
            query = query.filter(Number.phone_number.like(f'%{search_digits}%'))
    
    # Сортировка
    if sort_by == 'phone':
        order_column = Number.phone_number
    elif sort_by == 'status':
        order_column = Number.status
    elif sort_by == 'created':
        order_column = Number.created_at
    elif sort_by == 'sent':
        order_column = Number.sent_at
    else:
        order_column = Number.id
    
    if sort_order == 'asc':
        query = query.order_by(order_column.asc())
    else:
        query = query.order_by(order_column.desc())
    
    # Подсчет общего количества записей после фильтрации
    total_count = query.count()
    
    # Расчет пагинации
    total_pages = ceil(total_count / per_page) if total_count > 0 else 1
    page = max(1, min(page, total_pages))
    
    # Получение записей для текущей страницы
    offset = (page - 1) * per_page
    numbers = query.offset(offset).limit(per_page).all()
    
    # Статистика по всем номерам кампании
    stats = {
        'total': db.query(Number).filter(Number.campaign_id == campaign_id).count(),
        'new': db.query(Number).filter(
            Number.campaign_id == campaign_id,
            Number.status == NumberStatus.NEW
        ).count(),
        'sent': db.query(Number).filter(
            Number.campaign_id == campaign_id,
            Number.status == NumberStatus.SENT
        ).count(),
        'done': db.query(Number).filter(
            Number.campaign_id == campaign_id,
            Number.status == NumberStatus.DONE
        ).count(),
        'error': db.query(Number).filter(
            Number.campaign_id == campaign_id,
            Number.status == NumberStatus.ERROR
        ).count()
    }
    
    # Генерация диапазона страниц для отображения
    page_range = []
    if total_pages <= 7:
        page_range = list(range(1, total_pages + 1))
    else:
        if page <= 3:
            page_range = list(range(1, 5)) + ['...', total_pages]
        elif page >= total_pages - 2:
            page_range = [1, '...'] + list(range(total_pages - 3, total_pages + 1))
        else:
            page_range = [1, '...', page - 1, page, page + 1, '...', total_pages]
    
    return templates.TemplateResponse("numbers.html", {
        "request": request,
        "user": current_user,
        "campaign": campaign,
        "numbers": numbers,
        "stats": stats,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "total_count": total_count,
        "page_range": page_range,
        "status_filter": status_filter,
        "search": search,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "start_index": offset + 1 if numbers else 0,
        "end_index": min(offset + per_page, total_count)
    })

# Добавьте новую функцию для экспорта номеров:
@app.get("/campaigns/{campaign_id}/numbers/export")
async def export_numbers(
    campaign_id: int,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    format: str = 'csv',  # csv или txt
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Экспорт номеров в CSV или TXT"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")
    
    # Базовый запрос
    query = db.query(Number).filter(Number.campaign_id == campaign_id)
    
    # Применяем фильтры
    if status_filter and status_filter in ['new', 'sent', 'done', 'error']:
        query = query.filter(Number.status == NumberStatus(status_filter))
    
    if search:
        search_digits = re.sub(r'\D', '', search)
        if search_digits:
            query = query.filter(Number.phone_number.like(f'%{search_digits}%'))
    
    # Получаем все номера
    numbers = query.order_by(Number.id).all()
    
    # Создаем файл в памяти
    output = io.StringIO()
    
    if format == 'csv':
        # CSV формат с заголовками
        writer = csv_module.writer(output)
        writer.writerow(['ID', 'Номер телефона', 'Статус', 'Дата загрузки', 'Дата отправки'])
        
        for number in numbers:
            writer.writerow([
                number.id,
                number.phone_number,
                number.status.value,
                number.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                number.sent_at.strftime('%Y-%m-%d %H:%M:%S') if number.sent_at else ''
            ])
        
        filename = f"numbers_campaign_{campaign_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        media_type = 'text/csv'
    else:
        # TXT формат - только номера
        for number in numbers:
            output.write(f"{number.phone_number}\n")
        
        filename = f"numbers_campaign_{campaign_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        media_type = 'text/plain'
    
    # Возвращаем файл
    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode('utf-8')),
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )

# Добавьте функцию массового удаления номеров:
@app.post("/campaigns/{campaign_id}/numbers/delete")
async def delete_numbers(
    campaign_id: int,
    status: str = Form(...),
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удаление номеров по статусу"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")
    
    # Проверяем, что кампания не активна
    if campaign.active and status in ['new', 'sent']:
        raise HTTPException(status_code=400, detail="Нельзя удалять номера активной кампании")
    
    # Удаляем номера с указанным статусом
    if status == 'all':
        deleted = db.query(Number).filter(Number.campaign_id == campaign_id).delete()
    elif status in ['new', 'sent', 'done', 'error']:
        deleted = db.query(Number).filter(
            Number.campaign_id == campaign_id,
            Number.status == NumberStatus(status)
        ).delete()
    else:
        raise HTTPException(status_code=400, detail="Неверный статус")
    
    db.commit()
    
    return RedirectResponse(
        url=f"/campaigns/{campaign_id}/numbers?message=Удалено {deleted} номеров",
        status_code=302
    )

@app.post("/campaigns/{campaign_id}/numbers/upload")
async def upload_numbers(
    campaign_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    numbers_text: str = Form(None),
    numbers_file: UploadFile = File(None)
):
    """Загрузка номеров в кампанию"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    numbers_list = []

    # Обработка текстового поля
    if numbers_text:
        numbers_list.extend([n.strip() for n in numbers_text.split('\n') if n.strip()])

    # Обработка CSV файла
    if numbers_file and numbers_file.filename.endswith('.csv'):
        content = await numbers_file.read()
        decoded = content.decode('utf-8')
        csv_reader = csv.reader(io.StringIO(decoded))
        for row in csv_reader:
            if row and row[0].strip():
                numbers_list.append(row[0].strip())

    # Добавление номеров в БД
    for phone in numbers_list:
        if phone:  # Проверка на пустоту
            number = Number(
                campaign_id=campaign_id,
                phone_number=phone,
                status=NumberStatus.NEW
            )
            db.add(number)

    db.commit()

    return RedirectResponse(url=f"/campaigns/{campaign_id}/numbers", status_code=302)
    #return RedirectResponse(
    #  url=f"/campaigns/{campaign_id}/numbers?page=1&message={urllib.parse.quote(message)}",
    #  status_code=302
    #)

# Статистика
@app.get("/campaigns/{campaign_id}/stats", response_class=HTMLResponse)
async def stats_page(
    request: Request,
    campaign_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Страница статистики кампании"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Кампания не найдена")

    total = db.query(Number).filter(Number.campaign_id == campaign_id).count()
    new = db.query(Number).filter(
        Number.campaign_id == campaign_id,
        Number.status == NumberStatus.NEW
    ).count()
    sent = db.query(Number).filter(
        Number.campaign_id == campaign_id,
        Number.status == NumberStatus.SENT
    ).count()
    done = db.query(Number).filter(
        Number.campaign_id == campaign_id,
        Number.status == NumberStatus.DONE
    ).count()
    error = db.query(Number).filter(
        Number.campaign_id == campaign_id,
        Number.status == NumberStatus.ERROR
    ).count()

    stats = {
        "total": total,
        "new": new,
        "sent": sent,
        "done": done,
        "error": error
    }

    return templates.TemplateResponse("stats.html", {
        "request": request,
        "user": current_user,
        "campaign": campaign,
        "stats": stats
    })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
