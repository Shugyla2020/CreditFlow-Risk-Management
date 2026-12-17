# План тестирования
Цель: доказать правила целостности, расчёты, разграничение ролей, работу HTTP интеграции и исключения. Среда: локальный SQLite в временном каталоге, FastAPI TestClient, отдельный процесс Uvicorn Sandbox. Все тестовые записи изолированы. ML не обучен; двойник модели применяется только в тесте маршрута.
| Тест | Ожидаемый результат |
|---|---|
| financial_zero_rate | 10 000 платежа; DTI .15 |
| financial_interest | аннуитет и сумма principal |
| invalid_financial | некорректный срок отклонён |
| hash | правильный пароль принят; неправильный отклонён |
| terminal | 409 |
| unauthorized | 401 |
| rbac | 403 |
| register_isolation | 404 |
| correction | документ обязателен; возврат и повтор |
| real_http_sandbox | HTTP 200 и Scoring in Progress |
| workflow_mock_strategy | путь до Approved, уведомление, повтор запрещён |
| reject_wrong_role | 403 |
| upload_limit | 413 |
| no_model_fail_closed | 503, статус сохранён |
Фактический запуск: TEST_RESULTS.txt. Требуются после согласования: проверка pipeline, прогнозов на отложенной выборке, проверка метрик и тест реального model.joblib.
Не проверено: Docker/PostgreSQL, нагрузка, браузерный E2E.
