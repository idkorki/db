import lib

SQL_FILE = 'Praktika3.sql'
DOC_NAME = 'Практика_3'
FIG_STYLE = 'att'


def build(c):
    c.h('Цель работы:')
    c.p('Работа направлена на формирование глубокого понимания и практического применения инструментов для '
        'реализации сложной бизнес-логики непосредственно на уровне базы данных, а также освоение работы со '
        'встроенными функциями и полуструктурированными данными.')
    c.h('Предварительное задание:')
    c.p('Перед выполнением заданий приведём структуру используемой базы данных «Сеть автосервисов» '
        '(таблицы, столбцы, первичные и внешние ключи):')
    c.img(c.S.raw(lib.er_html(c.R)), 'Структура Базы Данных.')

    c.h('Задание 1. Использование оператора CASE')
    c.p('1. Составить запрос, использующий поисковое выражение CASE для категоризации данных по какому-либо '
        'числовому признаку из вашей БД. Запрос должен содержать не менее трех условий WHEN и ветку ELSE.')
    c.q("""SELECT
    s.name AS service_name,
    s.base_price,
    CASE
        WHEN s.base_price >= 10000 THEN 'Сложный ремонт (высокая цена)'
        WHEN s.base_price >= 5000 AND s.base_price < 10000 THEN 'Средний ремонт'
        WHEN s.base_price > 0 AND s.base_price < 5000 THEN 'Экспресс-обслуживание'
        ELSE 'Бесплатная услуга (акция)'
    END AS price_category,
    sc.name AS category
FROM service AS s
JOIN service_category AS sc ON s.category_id = sc.id
ORDER BY s.base_price DESC;""", cap='Категоризация услуг с помощью CASE')
    c.p('Запрос берёт каждую услугу из прайс-листа и обрабатывает её базовую цену через блок CASE. Если цена '
        'больше или равна 10 000, в новом столбце price_category пишется «Сложный ремонт». Если ни одно из трёх '
        'условий WHEN не сработало (цена равна нулю), срабатывает ветка ELSE. Для наглядности добавлен JOIN к '
        'таблице service_category, чтобы в отчёте выводились понятные названия категорий.')

    c.p('2. Составить запрос, в котором оператор CASE используется внутри агрегатной функции (SUM или COUNT) для '
        'выполнения условной агрегации.')
    c.q("""SELECT
    sc.name AS center_name,
    COUNT(
        CASE
            WHEN r.rating >= 7 THEN 1
            ELSE NULL
        END
    ) AS positive_reviews,
    COUNT(
        CASE
            WHEN r.rating <= 5 THEN 1
            ELSE NULL
        END
    ) AS negative_reviews
FROM service_center AS sc
JOIN review AS r ON sc.id = r.center_id
GROUP BY sc.name;""", cap='Условная агрегация с CASE внутри COUNT')
    c.p('GROUP BY собирает все отзывы для каждого сервисного центра. Первый COUNT с вложенным CASE смотрит на '
        'рейтинг каждого отзыва и, если он больше или равен 7, выдаёт единицу; остальные отзывы получают NULL и '
        'не засчитываются. Второй столбец делает то же самое, но только для негативных отзывов (оценка 5 и ниже).')

    c.h('Задание 2. Использование подзапросов')
    c.p('1. Скалярный подзапрос: найти все записи в таблице, у которых значение в некотором числовом столбце '
        'превышает среднее значение по этому столбцу.')
    c.q("""SELECT
    article,
    name,
    price
FROM spare_part
WHERE price > (
    SELECT AVG(price)
    FROM spare_part
);""", cap='Скалярный подзапрос: запчасти дороже средней цены')
    c.p('Сначала СУБД изолированно выполняет внутренний блок с агрегатной функцией AVG и получает конкретное '
        'число. Затем выполняется внешний SELECT, который подставляет вычисленное значение в условие WHERE.')

    c.p('2. Многострочный подзапрос с IN: вывести информацию из одной таблицы на основе идентификаторов, '
        'полученных из связанной таблицы по определенному критерию (обязательно по дате).')
    c.q("""SELECT
    last_name,
    first_name,
    phone
FROM client
WHERE id IN (
    SELECT c.client_id
    FROM car AS c
    JOIN repair_order AS ro ON ro.car_id = c.id
    WHERE ro.created_at >= (CURRENT_DATE - INTERVAL '6 months')
);""", cap='Многострочный подзапрос с IN')
    c.p('Сначала выполняется внутренний блок: база данных вычисляет дату, которая была ровно полгода назад '
        '(CURRENT_DATE − INTERVAL \'6 months\'), и отбирает идентификаторы владельцев автомобилей, обращавшихся в '
        'сервис после этой даты. Подзапрос возвращает список. Затем внешний запрос к таблице client с помощью IN '
        'проверяет, есть ли id клиента в этом списке – так формируется база «активных» клиентов для рассылки.')

    c.p('3. Коррелированный подзапрос с EXISTS: найти все записи из родительской таблицы, для которых существует '
        'хотя бы одна связанная запись в дочерней таблице, удовлетворяющая текстовому условию.')
    c.q("""SELECT
    sc.name AS center_name
FROM service_center AS sc
WHERE EXISTS (
    SELECT 1
    FROM review AS r
    WHERE r.center_id = sc.id
      AND LOWER(r.text) LIKE '%долго%'
);""", cap='Коррелированный подзапрос с EXISTS')
    c.p('EXISTS проверяет каждый сервисный центр. Как только в таблице review находится хотя бы один отзыв со '
        'словом «долго» для текущего центра, поиск останавливается, возвращается TRUE, и центр попадает в '
        'результат (полусоединение). Так руководство находит центры с жалобами на сроки ремонта.')

    c.p('4. Альтернативное решение с JOIN: решите задачу из пункта 2.3 с использованием оператора JOIN.')
    c.q("""SELECT DISTINCT
    sc.name AS center_name
FROM service_center AS sc
JOIN review AS r ON sc.id = r.center_id
WHERE LOWER(r.text) LIKE '%долго%';""", cap='Альтернативное решение с JOIN')
    c.p('INNER JOIN соединяет таблицы центров и отзывов, фильтр WHERE оставляет только отзывы с жалобами на '
        'сроки. Так как на один центр может быть несколько таких отзывов, используется DISTINCT для исключения '
        'дубликатов.')

    c.h('Задание 3: использование обобщенных табличных выражений (CTE).')
    c.p('1. Стандартное CTE: переписать запрос из Задания 2.3 с использованием обобщенного табличного выражения.')
    c.q("""WITH slow_centers AS (
    SELECT DISTINCT center_id
    FROM review
    WHERE LOWER(text) LIKE '%долго%'
)
SELECT
    sc.name AS center_name
FROM service_center AS sc
JOIN slow_centers AS s ON sc.id = s.center_id;""", cap='Стандартное CTE')
    c.p('Блок WITH создаёт временный набор slow_centers, содержащий уникальные id центров, в отзывах о которых '
        'упоминаются долгие сроки. Основной запрос работает с ним как с обычной таблицей, соединяя его с '
        'service_center для получения названий.')

    c.p('2. Рекурсивное CTE: используя таблицу с иерархической структурой, написать рекурсивный запрос с помощью '
        'WITH RECURSIVE для вывода всей иерархии с указанием уровня вложенности.')
    c.p('Для выполнения этого блока задания модифицируем таблицу employee – добавим ссылку на руководителя:')
    c.q("""ALTER TABLE employee ADD COLUMN manager_id integer;

ALTER TABLE employee ADD CONSTRAINT employee_manager_id_fk
    FOREIGN KEY (manager_id) REFERENCES employee(id) ON DELETE SET NULL;

UPDATE employee SET manager_id = 1 WHERE id IN (2, 9, 10);
UPDATE employee SET manager_id = 2 WHERE id IN (3, 6, 7);
UPDATE employee SET manager_id = 3 WHERE id IN (4, 5);
UPDATE employee SET manager_id = 6 WHERE id = 8;

SELECT id, login, manager_id FROM employee ORDER BY id;""", cap='Добавление иерархии подчинения сотрудников')
    c.q("""WITH RECURSIVE subordinates AS (
    SELECT
        id,
        (name).first_name,
        (name).last_name,
        manager_id,
        0 AS level
    FROM employee
    WHERE manager_id IS NULL

    UNION ALL
    SELECT
        e.id,
        (e.name).first_name,
        (e.name).last_name,
        e.manager_id,
        s.level + 1 AS level
    FROM employee AS e
    JOIN subordinates AS s ON e.manager_id = s.id
)
SELECT
    LPAD('', level * 4, ' ') || first_name || ' ' || last_name AS hierarchy,
    level
FROM subordinates;""", cap='Рекурсивное CTE')
    c.p('Якорная часть выбирает директора (manager_id IS NULL, уровень 0). Рекурсивная часть на каждом шаге '
        'присоединяет сотрудников, у которых руководитель уже найден, увеличивая уровень на 1. Рекурсия '
        'прекращается, когда JOIN перестаёт находить новых подчинённых – например, у шиномонтажника или '
        'автоэлектрика нет своих подчинённых.')

    c.h('Задание 4: Встроенные функции при работе с данными')
    c.p('Составить запросы, демонстрирующие использование встроенных функций PostgreSQL: не менее двух строковых '
        'функций, двух функций работы с датой и временем и одной математической функции. Каждый вызов функции '
        'сопроводить комментарием, объясняющим реализуемую бизнес-логику.')
    c.p('1-ая часть:')
    c.q("""SELECT
    -- Бизнес-логика: перевод логина мастера в верхний регистр для единообразия в печатных заказ-нарядах.
    UPPER(e.login) AS standardized_login,

    -- Бизнес-логика: форматирование ФИО мастера из составного типа в строку «Фамилия И.».
    CONCAT((e.name).last_name, ' ', LEFT((e.name).first_name, 1), '.') AS master_short_name,

    -- Бизнес-логика: фиксация даты формирования отчёта по загрузке мастеров.
    CURRENT_DATE AS report_date,

    -- Бизнес-логика: стаж мастера в компании на текущий день.
    AGE(CURRENT_DATE, e.hire_date)::text AS work_experience,

    -- Бизнес-логика: месяц открытия заказ-наряда для группировки в отчётности.
    EXTRACT(MONTH FROM ro.created_at) AS order_month
FROM employee AS e
JOIN repair_order AS ro ON e.id = ro.master_id
ORDER BY ro.created_at
LIMIT 10;""", cap='Строковые функции и функции работы с датой')
    c.p('2-ая часть:')
    c.q("""SELECT
    s.name AS service_name,
    os.price AS original_price,

    -- Бизнес-логика: расчёт цены по карте лояльности (скидка 7%) с округлением до копеек.
    ROUND(os.price * 0.93, 2) AS loyalty_price,

    -- Бизнес-логика: расчёт НДС 20%, включённого в стоимость, с округлением В БОЛЬШУЮ СТОРОНУ до рубля.
    CEIL(os.price * 20 / 120) AS vat_ceil,

    -- Бизнес-логика: длительность выполнения заказа в часах (модуль разности дат).
    ROUND(ABS(EXTRACT(EPOCH FROM (ro.closed_at - ro.created_at)) / 3600), 1) AS hours_in_work
FROM order_service AS os
JOIN service AS s ON os.service_id = s.id
JOIN repair_order AS ro ON os.order_id = ro.id
WHERE ro.closed_at IS NOT NULL;""", cap='Математические функции ROUND, CEIL, ABS')

    c.h('Задание 5: Работа с неструктурированными данными (JSONB)')
    c.p('Подготовка: создадим таблицу логов мобильного приложения автосервиса client_app_logs с полем event_data '
        'типа JSONB и наполним её строками с различными атрибутами событий:')
    c.q("""CREATE TABLE client_app_logs (
    log_id int GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    created_at timestamptz DEFAULT CURRENT_TIMESTAMP,
    client_id int REFERENCES client(id),
    event_data jsonb
);
INSERT INTO client_app_logs (client_id, event_data) VALUES
(1, '{"event": "login", "os": "Android", "app_version": "3.2.1", "success": true}'),
(2, '{"event": "login", "os": "iOS", "app_version": "3.2.0", "success": false}'),
(1, '{"event": "booking", "center_id": 1, "service_id": 2, "slot_minutes": 180}'),
(4, '{"event": "login", "os": "Android", "app_version": "3.1.9", "success": true}'),
(5, '{"event": "push_open", "campaign": "winter_tires", "center_id": 3}'),
(8, '{"event": "login", "os": "Android", "app_version": "3.2.1", "success": true}'),
(9, '{"event": "booking", "center_id": 2, "service_id": 10, "slot_minutes": 30}');

SELECT * FROM client_app_logs;""", cap='Создание и наполнение таблицы client_app_logs')

    c.p('5.1 Найти клиентов, успешно входивших в приложение с Android-устройств:')
    c.q("""WITH android_logins AS (
    SELECT DISTINCT client_id
    FROM client_app_logs
    WHERE event_data ->> 'event' = 'login'
      AND event_data @> '{"os": "Android", "success": true}'
)
SELECT
    c.last_name,
    c.first_name,
    c.email
FROM client AS c
JOIN android_logins AS al ON c.id = al.client_id;""", cap='Фильтрация по JSONB-полю')
    c.p('Внутри CTE android_logins оператор ->> извлекает тип события как текст для строгой проверки на «login», '
        'а оператор вхождения @> проверяет, содержит ли JSON-объект пары "os": "Android" и "success": true. '
        'Результат соединяется с таблицей client.')

    c.p('5.2 Массово добавить ко всем событиям новый ключ – источник данных (оператор конкатенации ||):')
    c.q("""UPDATE client_app_logs
SET event_data = event_data || '{"source": "mobile_app"}'::jsonb;

SELECT log_id, event_data
FROM client_app_logs;""", cap='Массовое добавление ключа в JSONB')
    c.p('Так как в запросе нет WHERE, DBeaver перед выполнением выдаёт предупреждение о модификации всех строк – '
        'в данном случае это осознанное действие: ключ source должен появиться во всех документах.')

    c.p('5.3 Точечно изменить значение вложенного ключа с помощью jsonb_set:')
    c.q("""UPDATE client_app_logs
SET event_data = jsonb_set(
    event_data,
    '{slot_minutes}',
    '240'::jsonb
)
WHERE log_id = (
    SELECT min(log_id)
    FROM client_app_logs
    WHERE event_data ->> 'event' = 'booking'
);
SELECT
    log_id,
    event_data -> 'slot_minutes' AS updated_slot,
    event_data
FROM client_app_logs
WHERE event_data ->> 'event' = 'booking'
ORDER BY log_id;""", cap='Изменение значения ключа функцией jsonb_set')
    c.p('Функция jsonb_set принимает три аргумента: исходный JSON, путь к ключу в виде текстового массива '
        '\'{slot_minutes}\' и новое значение, строго приведённое к типу ::jsonb. Длительность первой записи на ТО '
        'увеличена со 180 до 240 минут.')

    c.h('Вывод по практической работе:')
    c.p('В ходе выполнения третьей практической работы были сформированы и закреплены навыки реализации сложной '
        'аналитической логики непосредственно на уровне базы данных. Оператор CASE применён для динамической '
        'категоризации услуг автосервиса и условной агрегации отзывов. Реализованы различные типы подзапросов '
        '(скалярные, многострочные с IN и коррелированные с EXISTS), а также обобщённые табличные выражения, '
        'включая рекурсивный запрос WITH RECURSIVE для обхода иерархии подчинения сотрудников. Отработаны '
        'встроенные строковые, математические функции и функции работы с датами. В завершение закреплены навыки '
        'работы с полуструктурированными данными JSONB: фильтрация операторами ->> и @>, массовая и точечная '
        'модификация документов с помощью || и jsonb_set().')
