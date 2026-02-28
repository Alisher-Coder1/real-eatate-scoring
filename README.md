README v1.0 — ТЕКУЩЕЕ СОСТОЯНИЕ (РЕАЛЬНОСТЬ)
Project: Real Estate Investment Scoring API
Version: 1.0.0 (Steps 1–7 Complete)
Что это?
Backend API для оценки инвестиционной привлекательности объекта недвижимости.
Проект реализует:
5-компонентный скоринг:
developer
project
location
price
liquidity
Weighted total score (0–100)
Detection of contradictions
Recommendation engine (BUY / CONSIDER / PASS / AVOID)
Cache (TTL-based)
PATCH enrichment API
Data gaps endpoint
Confidence levels (high / medium / low)
Что НЕ реализовано
❌ Автоматический парсинг сайтов
❌ Cron / scheduler
❌ Frontend
❌ Production deployment
❌ Real data pipeline
Сейчас данные должны быть:
вручную добавлены в БД
или через seed script
Технологии
Python 3.11
FastAPI
SQLAlchemy 2.x
PostgreSQL
Alembic
Pytest
Как запустить
python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt

alembic upgrade head

uvicorn app.main:app --reload
http://127.0.0.1:8000/docs

Основные endpoints

GET    /health
GET    /api/v1/listings/{id}/score
POST   /api/v1/scores/batch-compute
PATCH  /api/v1/listings/{id}/enrichment
GET    /api/v1/listings/{id}/data-gaps
