"""Generate the defense checklist from the 92 operations from the SRS appendix."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
defense = root / "docs/defense"
matrix = [
    ("FR1", 3, "Подтверждено", "Гость → /news/ → страница 2", "16 архивных публикаций на двух страницах", "articles/views.py:35; evidence/run/final-pages/light-news.jpg"),
    ("FR2", 3, "Подтверждено", "Гость → Спорт → Теннис → применить. Сбросить. Выполнить общий поиск «Кайрат»", "Вид передаётся вкладкой, 12 дисциплин доступны, поиск открывает новости и каталоги, фильтры сохраняются в пагинации", "articles/search.py:14; articles/views.py:35; api/tests.py:test_all_92_contracts"),
    ("FR3", 3, "Подтверждено", "Гость → /news/arena-archive-singapore/, затем worker flush_article_views", "Уникальный просмотр в сессии попадает в Redis, затем увеличивает views_count PostgreSQL", "articles/views.py:97; articles/view_counts.py; evidence/run/views.txt"),
    ("FR4", 3, "Подтверждено", "Гость → Команды → Kairat → игрок. Турниры → карточка → матч → счёт", "Игрок имеет карточку с обратной ссылкой; матч связан с турниром и командами", "teams/views.py:170; tournaments/tests.py; evidence/run/final-pages/light-matches.jpg"),
    ("FR5", 3, "Подтверждено", "Гость → регистрация, затем профиль. Новая сессия → ошибочные входы", "После 5 отказов новые попытки временно отклоняются; профиль меняется у владельца", "accounts/views.py:75; accounts/views.py:207; api/tests.py:test_limits_moderation_and_idempotence"),
    ("FR6", 3, "Подтверждено", "ali_tablo → статья → лайк и дизлайк, затем добавить комментарий", "Смена реакции оставляет одну строку; 6-й комментарий за минуту получает 429", "comments/views.py:52; interactions/views.py; api/tests.py:test_limits_moderation_and_idempotence"),
    ("FR7", 3, "Подтверждено", "ali_tablo → добавить статью в избранное → Профиль → удалить через статью", "Список меняется, дублей нет; повторный POST API сохраняет пару", "interactions/views.py; accounts/views.py; api/tests.py:test_all_92_contracts"),
    ("FR8", 3, "Подтверждено", "ali_tablo → /teams/Kairat/ → подписаться → Профиль → Моя лента", "Публикации подписанных команд, повторная подписка не создаёт дубль, снятые статьи скрыты", "teams/views.py:158; articles/services.py; articles/tests.py"),
    ("FR9", 3, "Подтверждено", "aida_kort → Статьи → Создать → черновик и допустимая PNG/JPEG-обложка", "Статья сохранена черновиком. Обложка и название остаются после открытия формы", "dashboard/views.py:228; dashboard/forms.py; evidence/run/roles/editor-draft.jpg"),
    ("FR10", 3, "Подтверждено", "aida_kort → статья с тегом, категорией и 2 командами → опубликовать и снять", "M:N подтверждается в API, поиск меняется сразу после commit и снятия", "articles/models.py; dashboard/views.py:390; api/tests.py; articles/tests.py"),
    ("FR11", 3, "Подтверждено", "aida_kort → Команды, Турниры, Матчи; добавить игрока; сохранить счёт", "CRUD сохраняется, HTML и MatchResult согласованы", "teams/tests.py; tournaments/tests.py; evidence/run/api-tls.txt"),
    ("FR12", 3, "Подтверждено", "aida_kort → открыть статью с комментариями → Скрыть", "Чужой комментарий исчезает из публичной выдачи, строка остаётся с is_approved=false", "comments/views.py:151; api/tests.py:test_limits_moderation_and_idempotence"),
    ("FR13", 3, "Подтверждено", "saule_desk → Модерация пользователей → сменить роль и заблокировать отдельного тестового User", "Только Admin применяет действие; заблокированный аккаунт теряет доступ", "dashboard/views.py:930; api/operations.py:51; evidence/run/roles/admin-users.jpg"),
    ("FR14", 3, "Подтверждено", "saule_desk → Django Admin → Категории, Теги, Дисциплины; добавить дисциплину", "Новая дисциплина выбирается редактором и работает в фильтре", "taxonomy/admin.py; articles/tests.py:test_staff_admin_can_add_discipline_and_filter_it"),
    ("NFR1", 4, "Подтверждено на стенде", "Профиль read 65 × 35 с, Chrome во время прогона", "p95/p99 HTTP 57,58/203,71 мс при порогах 300/800 мс. Chrome p95 316,9 мс при пороге 2 с", "evidence/run/final-read65.json; evidence/run/final-browser-load.json"),
    ("NFR2", 4, "Подтверждено на стенде", "65 RPS 35 с, отдельно 100 RPS 25 с", "2 275 + 2 500 ответов HTTP 200, 0% 5xx при пороге менее 1%", "evidence/run/final-read65.json; evidence/run/final-read100.json"),
    ("NFR3", 4, "Подтверждено на стенде", "20 016 статей → EXPLAIN и 6,5 RPS 30 с", "p95 39,18 мс при пороге 300 мс. Bitmap Index Scan article_search_gin, запрос ≈4,4 мс", "evidence/run/final-search.json; evidence/run/explain.txt; articles/tests.py"),
    ("NFR4", 4, "Неполный период", "Compose monitor → журнал минутных проб → report 2026-12", "Порог 99,5% считается только за полный календарный месяц. Сбор запущен", "ops/availability.py; evidence/run/availability.jsonl; evidence/run/availability-month.json"),
    ("NFR5", 4, "Подтверждено на стенде", "Editor → PUT result → публичная карточка и две записи результата", "Согласованный счёт через 62 мс при пороге 5 с; ошибка второй записи откатывает транзакцию", "api/tests.py:test_result_rolls_back_if_second_write_fails; evidence/run/api-tls.txt"),
    ("NFR6", 4, "Частично", "Сделать pg_dump → отдельный pg_restore → сверить контрольные суммы", "Восстановление БД 0,235 с при пороге 2 ч. RPO ≤24 ч требует истории периодических копий и независимого хранения", "ops/backup.sh; ops/verify_restore.py; evidence/run/restore.txt"),
    ("NFR7", 4, "Подтверждено на стенде", "HTTPS с CA → вход и права четырёх ролей; агрегат auth_user", "HTTP→HTTPS, оба cookie Secure; 14 PBKDF2-SHA256; 0 успешных запрещённых операций в проверках", "api/tests.py; evidence/run/api-tls.txt; evidence/run/password-formats.txt"),
]
operations = {
    "GET": ("Выполнить GET и открыть JSON", "200, ok:true, только доступные записи"),
    "POST": ("Создать валидную запись по OpenAPI", "201, ok:true, запись сохранена"),
    "PUT": ("Изменить тестовую запись по OpenAPI", "200, ok:true, новые поля сохранены"),
    "DELETE": ("Удалить созданную тестовую запись", "200, deleted:true, запись удалена"),
    "PATCH": ("Изменить роль отдельного аккаунта", "200, роль сохранена"),
}
special = {
    "/api/auth/register/": ("Гость → зарегистрировать новый адрес", "201, активная сессия и стойкий хэш"),
    "/api/auth/login/": ("Гость → войти тестовым аккаунтом", "200, cookie сессии и обновлённый CSRF"),
    "/api/search/?q=": ("Гость → q=Казахстан; kind и page по OpenAPI", "200, группы совпадений и номер страницы"),
    "/api/feed/": ("ali_tablo → подписаться на Kairat → GET", "200, только опубликованные статьи подписок без дублей"),
    "/api/articles/{id}/publish/": ("aida_kort → POST id черновика", "200, published, статья появляется в выдаче"),
    "/api/matches/{id}/result/": ("aida_kort → PUT счёт 87:42 на тестовом матче", "200, HTML, Match, MatchResult согласованы"),
}
roles = {"User": "ali_tablo", "Editor": "aida_kort", "Admin": "saule_desk", "Гость": "Гость"}
for row in (defense / "api-matrix.tsv").read_text().splitlines()[1:]:
    method_path, page, role, *_ = row.split("\t")
    method, path = method_path.split(" ", 1)
    action, expected = special.get(path, operations[method])
    code = "api/operations.py" if path in special and "search" not in path else "api/views.py" if path.startswith("/api/articles") or "search" in path else "api/resources.py:207"
    matrix.append((method_path, page, "Подтверждено тестом", f"{roles.get(role, role)} · {action}", expected,
                   f"{code}; api/tests.py:75; docs/openapi.json"))
header = ("Пункт или метод и путь", "Страница Word", "Статус", "Роль и шаг на защите", "Ожидаемый результат", "Доказательство")
assert len(matrix) == 113
(defense / "matrix.tsv").write_text("\n".join("\t".join(str(cell) for cell in row) for row in [header, *matrix]) + "\n")
