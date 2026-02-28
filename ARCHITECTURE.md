ARCHITECTURE.md — КАК ВСЁ УСТРОЕНО
Layers
1️⃣ DB Layer
app/db/
models/listing.py
session.py

2️⃣ Analytics Layer
app/analytics/
scoring.py
comparables.py
metrics.py

3️⃣ Services Layer
app/services/
score_cache_service.py
listing_service.py

4️⃣ Web Layer
app/web/routes/
scoring.py
enrichment.py


Data Flow

Client → API → Service → ScoringEngine
                     ↓
               Comparables Query
                     ↓
                Score Cache Save
                     ↓
                 Response

  Performance Notes
No generators currently used (everything materialized lists)
Median calculation done in Python (not SQL window)
Comparables limited to N results
Cache TTL protects heavy recalculation
Current System State (Честно)
Capability
Status
Скоринг
✅ Работает
Кэш
✅ Работает
Confidence
✅ Работает
Парсинг
❌ Нет
Реальные данные
❌ Нет
Аналитический отчёт
⚠️ Частично
Рекомендация “что купить сейчас”
❌ Нет (нет данных)               
