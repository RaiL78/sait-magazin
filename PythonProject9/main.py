# ===== ИМПОРТЫ БИБЛИОТЕК =====
# FastAPI - фреймворк для создания веб-приложений
from fastapi import FastAPI, Request, Form, Depends, HTTPException, File, UploadFile
# Ответы: HTML-страницы и перенаправления
from fastapi.responses import HTMLResponse, RedirectResponse
# Раздача статических файлов (CSS, JS, картинки)
from fastapi.staticfiles import StaticFiles
# Шаблоны HTML с поддержкой переменных (Jinja2)
from fastapi.templating import Jinja2Templates

# SQLAlchemy - работа с базой данных
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship

# Типы данных для аннотаций
from typing import Optional, List

# hashlib - хэширование паролей (не шифрование!)
import hashlib
# base64 - кодирование для безопасного хранения в cookie
import base64
# shutil - копирование файлов (для загрузки картинок)
import shutil
# Path - удобная работа с путями к файлам
from pathlib import Path
# datetime - работа с датой и временем
from datetime import datetime

# uvicorn main:app --reload
#запуск сервера
# ===== 📁 НАСТРОЙКИ ПРИЛОЖЕНИЯ =====

# Папка для загрузки изображений товаров
# Path("uploads/products") создаёт путь к папке
UPLOAD_DIR = Path("uploads/products")
# mkdir создаёт папку, если её нет
# parents=True - создаёт промежуточные папки если нужно
# exist_ok=True - не ошибка если папка уже существует
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Подключение к базе данных SQLite
# sqlite:///./baza_dannyh1.db = файл baza_dannyh1.db в текущей папке



# -------------- БАЗА ДАННЫХ -----------------
DATABASE_URL = "sqlite:///./baza_dannyh1.db"




# Создание "движка" базы данных
# check_same_thread=False разрешает доступ из разных потоков (нужно для FastAPI)
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# SessionLocal - фабрика сессий для работы с БД
# autocommit=False - не сохранять автоматически, нужно явно db.commit()
# autoflush=False - не отправлять изменения автоматически
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base - базовый класс для всех моделей БД
Base = declarative_base()


# ===== 🗄️ МОДЕЛИ БАЗЫ ДАННЫХ (Таблицы) =====

# 📦 Таблица товаров
class TovaryDB(Base):
    __tablename__ = "tovary"  # Имя таблицы в БД

    # id: первичный ключ, автоинкремент, индекс для быстрого поиска
    id = Column(Integer, primary_key=True, index=True)
    # name: название товара, индекс для поиска
    name = Column(String, index=True)
    # price: цена, число с плавающей точкой
    price = Column(Float)
    # description: описание, может быть пустым (nullable=True)
    description = Column(String, nullable=True)

    # Связь с изображениями: один товар → много картинок
    # back_populates - двусторонняя связь
    # cascade="all, delete-orphan" - при удалении товара удаляются и его картинки
    images = relationship("ProductImage", back_populates="product", cascade="all, delete-orphan")


# 🖼️ Таблица изображений товаров
class ProductImage(Base):
    __tablename__ = "product_images"

    id = Column(Integer, primary_key=True, index=True)
    # filename: имя файла на диске, обязательно (nullable=False)
    filename = Column(String, nullable=False)
    # product_id: внешний ключ, ссылка на таблицу tovary
    product_id = Column(Integer, ForeignKey("tovary.id"), nullable=False)
    # uploaded_at: дата загрузки, может быть пустой
    uploaded_at = Column(String, nullable=True)

    # Обратная связь: картинка → товар
    product = relationship("TovaryDB", back_populates="images")


# 👤 Таблица пользователей
class UserDB(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    # username: уникальный логин, индекс для быстрого поиска
    username = Column(String, unique=True, index=True)
    # password: хэш пароля (НЕ сам пароль!)
    password = Column(String)


# 📋 Таблица логов действий (упрощённая)
class ActionLog(Base):
    __tablename__ = "action_logs"

    id = Column(Integer, primary_key=True, index=True)
    # username: кто выполнил действие
    username = Column(String, nullable=False)
    # description: что именно произошло (текст)
    description = Column(Text, nullable=False)
    # timestamp: когда произошло (по умолчанию - текущее время)
    # lambda создаёт время в момент добавления записи, а не при запуске
    timestamp = Column(String, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# Создание всех таблиц в БД, если их ещё нет
Base.metadata.create_all(bind=engine)


# ===== ⚙️ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ =====

# 🔁 Получение сессии базы данных (Dependency Injection)
# yield позволяет использовать функцию как контекстный менеджер
# try/finally гарантирует закрытие сессии даже при ошибке
def get_db():
    db = SessionLocal()  # Создаём новую сессию
    try:
        yield db  # Отдаём сессию в роут
    finally:
        db.close()  # Обязательно закрываем!


# 🔐 Хэширование пароля (одностороннее преобразование)
# ❗ Это НЕ шифрование - из хэша нельзя получить исходный пароль!
def hash_password(password: str) -> str:
    # .encode() - превращаем строку в байты (SHA256 работает с байтами)
    # hashlib.sha256() - вычисляем хэш
    # .hexdigest() - превращаем результат в строку из 64 шестнадцатеричных символов
    return hashlib.sha256(password.encode()).hexdigest()


# 🔤 Кодирование имени пользователя для cookie (Base64)
# Нужно чтобы кириллица и спецсимволы корректно сохранялись в cookie
def encode_username(username: str) -> str:
    # .encode('utf-8') - строка → байты
    # base64.b64encode() - кодируем байты в Base64
    # .decode('ascii') - Base64-байты → строка для cookie
    return base64.b64encode(username.encode('utf-8')).decode('ascii')


# 📝 Функция логирования действий (простая версия)
# Записывает в таблицу action_logs: кто и что сделал
def log_action(db: Session, username: str, description: str):
    # Создаём новую запись лога
    log = ActionLog(username=username, description=description)
    db.add(log)  # Добавляем в сессию
    db.commit()  # Сохраняем в базу


# ===== 🚀 СОЗДАНИЕ ПРИЛОЖЕНИЯ FASTAPI =====

# Создаём экземпляр приложения с заголовком
app = FastAPI(title="Система управления товарами")

# Подключаем папку static для раздачи CSS/JS/картинок
# /static/style.css → файл static/style.css на диске
app.mount("/static", StaticFiles(directory="static"), name="static")

# Подключаем папку uploads для раздачи загруженных картинок
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Настраиваем шаблонизатор Jinja2 с папкой templates
templates = Jinja2Templates(directory="templates")


# ===== 🔐 АВТОРИЗАЦИЯ =====

# 📄 Страница входа (GET /)
@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request, error: str = None, success: str = None):
    # Рендерим login.html, передавая переменные:
    # - request: нужен Jinja2 для генерации URL
    # - error/success: сообщения об ошибке или успехе
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": error,
        "success": success
    })


# 🔑 Обработка входа (POST /login)
@app.post("/login")
async def login(request: Request, username: str = Form(...),
                password: str = Form(...), db: Session = Depends(get_db)):
    # Ищем пользователя с таким логином в БД
    user = db.query(UserDB).filter(UserDB.username == username).first()

    # Проверяем: пользователь есть И хэш пароля совпадает
    if user and user.password == hash_password(password):
        # ✅ Успешный вход - записываем в логи
        log_action(db, username, f"🔐 Вход: {username}")

        # Создаём перенаправление на главную
        response = RedirectResponse(url="/home", status_code=303)
        # Устанавливаем cookie с именем пользователя (закодированным)
        # httponly=True - JavaScript не может прочитать cookie (защита от XSS)
        response.set_cookie(key="user", value=encode_username(username), httponly=True)
        return response

    # ❌ Неудачный вход - записываем в логи
    log_action(db, username, f"❌ Неудачный вход: {username}")
    # Перенаправляем обратно на страницу входа с ошибкой
    return RedirectResponse(url="/?error=Неверный+логин+или+пароль", status_code=303)


# 📝 Обработка регистрации (POST /register)
@app.post("/register")
async def register(request: Request, username: str = Form(...),
                   password: str = Form(...), confirm_password: str = Form(...),
                   db: Session = Depends(get_db)):
    # Проверка: пароли совпадают?
    if password != confirm_password:
        return RedirectResponse(url="/?error=Пароли+не+совпадают", status_code=303)

    # Проверка: пользователь с таким логином уже есть?
    if db.query(UserDB).filter(UserDB.username == username).first():
        return RedirectResponse(url="/?error=Пользователь+уже+существует", status_code=303)

    # Проверка: минимальная длина логина (3) и пароля (6)
    if len(username) < 3 or len(password) < 6:
        return RedirectResponse(url="/?error=Логин+мин+3+символа,+пароль+мин+6", status_code=303)

    # Создаём нового пользователя с хэшированным паролем
    new_user = UserDB(username=username, password=hash_password(password))
    db.add(new_user)  # Добавляем в сессию
    db.commit()  # Сохраняем в БД

    # Записываем регистрацию в логи
    log_action(db, username, f"📝 Регистрация: {username}")

    # Перенаправляем на главную с сообщением об успехе
    return RedirectResponse(url="/?success=Регистрация+успешна!+Войдите", status_code=303)


# 🚪 Выход из системы (GET /vyhod)
@app.get("/vyhod")
async def logout(request: Request, db: Session = Depends(get_db)):
    # Получаем имя пользователя из cookie
    user_cookie = request.cookies.get("user")
    username = "unknown"  # По умолчанию "неизвестный"

    # Пытаемся декодировать имя из Base64
    if user_cookie:
        try:
            username = base64.b64decode(user_cookie.encode('ascii')).decode('utf-8')
            # Записываем выход в логи
            log_action(db, username, f"🚪 Выход: {username}")
        except:
            pass  # Если ошибка декодирования - просто игнорируем

    # Создаём перенаправление на страницу входа
    response = RedirectResponse(url="/", status_code=303)
    # Удаляем cookie (браузер удалит её)
    response.delete_cookie("user")
    return response


# ===== 🏠 ГЛАВНАЯ СТРАНИЦА =====

@app.get("/home", response_class=HTMLResponse)
async def home(request: Request):
    # Рендерим index.html - главная панель управления
    return templates.TemplateResponse("index.html", {"request": request})


# ===== ➕ ДОБАВЛЕНИЕ ТОВАРА =====

# 📄 Страница формы добавления (GET /dobavit)
@app.get("/dobavit", response_class=HTMLResponse)
async def add_page(request: Request):
    return templates.TemplateResponse("add.html", {"request": request})


# 💾 Сохранение нового товара (POST /dobavit)
@app.post("/dobavit")
async def add_item(request: Request, name: str = Form(...),
                   price: float = Form(...), description: str = Form(None),
                   db: Session = Depends(get_db)):
    # Создаём объект товара с данными из формы
    item = TovaryDB(name=name, price=price, description=description)
    db.add(item)  # Добавляем в сессию
    db.commit()  # Сохраняем в БД
    db.refresh(item)  # Обновляем объект (чтобы получить авто-сгенерированный id)

    # Получаем имя пользователя из cookie для логирования
    username = request.cookies.get("user", "unknown")
    try:
        username = base64.b64decode(username.encode('ascii')).decode('utf-8')
    except:
        username = "unknown"

    # Записываем создание товара в логи
    log_action(db, username, f"➕ Создан товар: {name} ({price}₽)")

    # Перенаправляем на страницу созданного товара
    return RedirectResponse(url=f"/product/{item.id}?msg=created", status_code=303)


# ===== ✏️ СТРАНИЦА ТОВАРА (редактирование + фото) =====

# 📄 Страница товара (GET /product/{item_id})
@app.get("/product/{item_id}", response_class=HTMLResponse)
async def product_page(request: Request, item_id: int,
                       msg: str = None, db: Session = Depends(get_db)):
    # Ищем товар по ID
    item = db.query(TovaryDB).filter(TovaryDB.id == item_id).first()

    # Если не найден - ошибка 404
    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")

    # Рендерим edit.html с данными товара
    return templates.TemplateResponse("edit.html", {
        "request": request,
        "item": item,
        "msg": msg  # Сообщение: created/updated/uploaded/deleted
    })


# 💾 Обновление данных товара (POST /product/{item_id}/update)
@app.post("/product/{item_id}/update")
async def update_product(request: Request, item_id: int,
                         name: str = Form(...), price: float = Form(...),
                         description: str = Form(None),
                         db: Session = Depends(get_db)):
    # Ищем товар
    product = db.query(TovaryDB).filter(TovaryDB.id == item_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")

    # Обновляем поля
    product.name, product.price, product.description = name, price, description
    db.commit()  # Сохраняем изменения

    # Логирование
    username = request.cookies.get("user", "unknown")
    try:
        username = base64.b64decode(username.encode('ascii')).decode('utf-8')
    except:
        username = "unknown"
    log_action(db, username, f"✏️ Обновлен товар: {name}")

    # Перенаправляем на страницу товара
    return RedirectResponse(url=f"/product/{product.id}?msg=updated", status_code=303)


# ===== 📸 ЗАГРУЗКА ИЗОБРАЖЕНИЙ =====

# 📤 Загрузка файлов (POST /product/{item_id}/upload)
@app.post("/product/{item_id}/upload")
async def upload_images(request: Request, item_id: int,
                        files: List[UploadFile] = File(...),
                        db: Session = Depends(get_db)):
    uploaded_count = 0  # Счётчик загруженных файлов

    for file in files:  # Обрабатываем каждый выбранный файл
        if file.filename:  # Если имя файла не пустое
            # Получаем расширение файла (.jpg, .png и т.д.)
            ext = Path(file.filename).suffix
            # Генерируем уникальное имя: id_дата_время.расширение
            filename = f"{item_id}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}{ext}"
            # Путь для сохранения на диске
            filepath = UPLOAD_DIR / filename

            # Сохраняем файл на диск
            with filepath.open("wb") as buffer:  # Открываем файл для записи байтов
                shutil.copyfileobj(file.file, buffer)  # Копируем содержимое

            # Создаём запись в БД об изображении
            img = ProductImage(
                filename=filename,
                product_id=item_id,
                uploaded_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
            db.add(img)
            uploaded_count += 1

    db.commit()  # Сохраняем все записи в БД

    # Логирование
    username = request.cookies.get("user", "unknown")
    try:
        username = base64.b64decode(username.encode('ascii')).decode('utf-8')
    except:
        username = "unknown"
    log_action(db, username, f"📸 Загружено {uploaded_count} фото для товара #{item_id}")

    # Перенаправляем на страницу товара
    return RedirectResponse(url=f"/product/{item_id}?msg=uploaded", status_code=303)


# ===== 🗑️ УДАЛЕНИЕ ИЗОБРАЖЕНИЯ =====

# 🗑️ Удаление картинки (POST /product/{item_id}/delete-image/{image_id})
@app.post("/product/{item_id}/delete-image/{image_id}")
async def delete_image(request: Request, item_id: int,
                       image_id: int, db: Session = Depends(get_db)):
    # Ищем запись об изображении
    img = db.query(ProductImage).filter(ProductImage.id == image_id).first()

    if img:  # Если найдено
        # Удаляем файл с диска
        filepath = UPLOAD_DIR / img.filename
        if filepath.exists():  # Проверяем что файл существует
            filepath.unlink()  # Удаляем файл

        # Удаляем запись из БД
        db.delete(img)
        db.commit()

        # Логирование
        username = request.cookies.get("user", "unknown")
        try:
            username = base64.b64decode(username.encode('ascii')).decode('utf-8')
        except:
            username = "unknown"
        log_action(db, username, f"🗑️ Удалено фото: {img.filename}")

    # Перенаправляем на страницу товара
    return RedirectResponse(url=f"/product/{item_id}?msg=deleted", status_code=303)


# ===== 📋 СПИСОК ТОВАРОВ (с поиском и фильтром) =====

# 📄 Страница списка (GET /spisok)
@app.get("/spisok", response_class=HTMLResponse)
async def list_page(request: Request, msg: str = None,
                    search: str = None,  # Параметр поиска из URL
                    min_price: float = None,  # Мин. цена из URL
                    max_price: float = None,  # Макс. цена из URL
                    db: Session = Depends(get_db)):
    # Начинаем запрос: выбрать все товары
    query = db.query(TovaryDB)

    # 🔍 Если есть поисковый запрос - фильтруем по названию
    # .contains() делает LIKE '%запрос%' в SQL
    if search:
        query = query.filter(TovaryDB.name.contains(search))

    # 💰 Фильтр по цене
    if min_price is not None:
        query = query.filter(TovaryDB.price >= min_price)
    if max_price is not None:
        query = query.filter(TovaryDB.price <= max_price)

    # Выполняем запрос и получаем список товаров
    items = query.all()

    # 📝 Логирование (только для поиска/фильтра, не для обычного просмотра)
    username = request.cookies.get("user", "unknown")
    try:
        username = base64.b64decode(username.encode('ascii')).decode('utf-8')
    except:
        username = "unknown"

    if search:
        log_action(db, username, f"🔍 Поиск: '{search}' (найдено: {len(items)})")
    elif min_price is not None:
        log_action(db, username, f"💰 Фильтр: {min_price}-{max_price or '∞'}₽ (найдено: {len(items)})")
    # Обычный просмотр списка не логируется (чтобы не засорять базу)

    # Рендерим list.html с товарами и параметрами
    return templates.TemplateResponse("list.html", {
        "request": request,
        "items": items,
        "msg": msg,
        "search": search,  # Чтобы показать "Результаты поиска: ..."
        "min_price": min_price,  # Чтобы показать "Фильтр: ..."
        "max_price": max_price
    })


# ===== 🔍 ПОИСК =====

# 📄 Страница формы поиска (GET /naiti)
@app.get("/naiti", response_class=HTMLResponse)
async def search_page(request: Request):
    return templates.TemplateResponse("search.html", {"request": request})


# 🔎 Обработка поиска (POST /naiti)
@app.post("/naiti")
async def search_item(request: Request, query: str = Form(...)):
    # Перенаправляем на /spisok с параметром search
    # Браузер сделает: /spisok?search=запрос
    return RedirectResponse(url=f"/spisok?search={query}", status_code=303)


# ===== 💰 ФИЛЬТР ПО ЦЕНЕ =====

# 📄 Страница формы фильтра (GET /zaprosit)
@app.get("/zaprosit", response_class=HTMLResponse)
async def filter_page(request: Request):
    return templates.TemplateResponse("filter.html", {"request": request})


# 💵 Обработка фильтра (POST /zaprosit)
@app.post("/zaprosit")
async def filter_price(request: Request, min_price: float = Form(...),
                       max_price: Optional[float] = Form(None)):
    # Формируем URL с параметрами
    url = f"/spisok?min_price={min_price}"
    # Если указана макс. цена - добавляем её
    if max_price is not None and str(max_price).strip() != "":
        url += f"&max_price={max_price}"

    # Перенаправляем на список с фильтром
    return RedirectResponse(url=url, status_code=303)


# ===== 🗑️ УДАЛЕНИЕ ТОВАРА =====

# 📄 Страница списка для удаления (GET /udalit)
@app.get("/udalit", response_class=HTMLResponse)
async def delete_page(request: Request, db: Session = Depends(get_db)):
    # Получаем все товары для отображения в списке удаления
    items = db.query(TovaryDB).all()
    return templates.TemplateResponse("delete.html", {
        "request": request,
        "items": items
    })


# 🗑️ Удаление товара (POST /udalit/{item_id})
@app.post("/udalit/{item_id}")
async def delete_item(request: Request, item_id: int,
                      db: Session = Depends(get_db)):
    # Ищем товар
    item = db.query(TovaryDB).filter(TovaryDB.id == item_id).first()

    if item:  # Если найден
        # 🗑️ Удаляем все связанные изображения
        for img in item.images:
            filepath = UPLOAD_DIR / img.filename
            if filepath.exists():
                filepath.unlink()  # Удаляем файл с диска

        # 🗑️ Удаляем сам товар из БД (каскад удалит записи из product_images)
        db.delete(item)
        db.commit()

        # 📝 Логирование
        username = request.cookies.get("user", "unknown")
        try:
            username = base64.b64decode(username.encode('ascii')).decode('utf-8')
        except:
            username = "unknown"
        log_action(db, username, f"🗑️ Удален товар: {item.name}")

    # Перенаправляем на страницу удаления с сообщением
    return RedirectResponse(url="/udalit?msg=deleted", status_code=303)


# ===== 👥 УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ =====

# 📄 Страница списка пользователей (GET /users)
@app.get("/users", response_class=HTMLResponse)
async def users_page(request: Request, db: Session = Depends(get_db)):
    users = db.query(UserDB).all()
    return templates.TemplateResponse("users.html", {
        "request": request,
        "users": users
    })


# 🗑️ Удаление пользователя (POST /users/delete/{user_id})
@app.post("/users/delete/{user_id}")
async def delete_user(request: Request, user_id: int,
                      db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if user:
        db.delete(user)
        db.commit()

        # Логирование
        username = request.cookies.get("user", "unknown")
        try:
            username = base64.b64decode(username.encode('ascii')).decode('utf-8')
        except:
            username = "unknown"
        log_action(db, username, f"🗑️ Удален пользователь: {user.username}")

    return RedirectResponse(url="/users?msg=deleted", status_code=303)


# ✏️ Страница редактирования пользователя (GET /users/edit/{user_id})
@app.get("/users/edit/{user_id}", response_class=HTMLResponse)
async def edit_user_page(request: Request, user_id: int,
                         db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return templates.TemplateResponse("edit_user.html", {
        "request": request,
        "user": user
    })


# 💾 Сохранение изменений пользователя (POST /users/edit/{user_id})
@app.post("/users/edit/{user_id}")
async def update_user(request: Request, user_id: int,
                      username: str = Form(...),
                      new_password: str = Form(None),
                      db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    # Обновляем логин
    user.username = username

    # Если указан новый пароль и он достаточно длинный - хэшируем и сохраняем
    if new_password and len(new_password) >= 6:
        user.password = hash_password(new_password)

    db.commit()

    # Логирование
    current_user = request.cookies.get("user", "unknown")
    try:
        current_user = base64.b64decode(current_user.encode('ascii')).decode('utf-8')
    except:
        current_user = "unknown"
    log_action(db, current_user, f"✏️ Обновлен пользователь: {username}")

    return RedirectResponse(url="/users?msg=updated", status_code=303)


# ===== 📋 ПРОСМОТР ЛОГОВ =====

# 📄 Страница логов (GET /logs)
@app.get("/logs", response_class=HTMLResponse)
async def logs_page(request: Request, db: Session = Depends(get_db)):
    # Запрашиваем последние 100 записей, сортируем по времени (новые сверху)
    logs = db.query(ActionLog).order_by(ActionLog.timestamp.desc()).limit(100).all()
    return templates.TemplateResponse("logs.html", {
        "request": request,
        "logs": logs
    })


# 🧹 Очистка всех логов (GET /logs/clear)
@app.get("/logs/clear")
async def clear_logs(request: Request, db: Session = Depends(get_db)):
    username = request.cookies.get("user", "unknown")
    try:
        username = base64.b64decode(username.encode('ascii')).decode('utf-8')
    except:
        username = "unknown"

    # Считаем сколько записей будет удалено
    count = db.query(ActionLog).count()
    # Удаляем все записи
    db.query(ActionLog).delete()
    db.commit()

    # Логируем саму очистку (мета-лог!)
    log_action(db, username, f"🧹 Очищено {count} записей логов")

    return RedirectResponse(url="/logs", status_code=303)


