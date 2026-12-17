# REST API
Запустите FastAPI и откройте http://localhost:8000/docs — интерактивный OpenAPI.
Все endpoints кроме health, register, login требуют Authorization: Bearer <token>.
- POST /api/register: {email,password,name}; возвращает token/user
- POST /api/login: {email,password}; token/user
- GET /api/me: профиль и роль
- GET /api/applications: свой или служебный реестр
- POST /api/applications: {product_id,amount,months,income,debt,features}
- PUT /api/applications/{id}: редактирование Draft/Requires Correction
- GET /api/applications/{id}: карточка с финансовыми результатами
- POST /api/applications/{id}/documents: multipart file, только метаданные
- POST /api/applications/{id}/action: {event,comment}; событие по текущей роли и статусу
- GET /api/notifications; POST /api/notifications/{id}/read
- GET/POST /api/products; GET/PATCH /api/users; GET /api/audit; GET/PUT /api/policy
- GET /api/research; GET /api/scoring-schema
Коды: 401 нет действительного токена; 403 роль; 404 чужая/несуществующая запись; 409 переход; 422 поля/правило; 413 размер; 415 MIME; 503 внешняя система/модель недоступна.
Sandbox: http://localhost:8001/docs, POST /report {application_id,features}, заголовок Idempotency-Key: app-ID.
