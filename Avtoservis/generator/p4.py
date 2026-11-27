SQL_FILE = 'Praktika4.sql'
DOC_NAME = 'Разработка_БД_4'
FIG_STYLE = 'att'


def build(c):
    c.h('Цель работы:')
    c.p('Целью данной практической работы является формирование у студентов углубленных навыков работы со '
        'сложными аналитическими запросами в СУБД PostgreSQL. По завершении работы студент должен уметь:')
    c.bullets([
        'Применять оконные функции для решения аналитических задач, которые выходят за рамки стандартной '
        'агрегации с использованием GROUP BY.',
        'Использовать синтаксис предложения OVER(), включая PARTITION BY для логического разделения наборов данных '
        'на независимые группы и ORDER BY для установления порядка строк внутри каждого раздела.',
        'Проводить агрегатные вычисления, не теряя детализацию исходных строк, что является ключевым отличием '
        'оконных функций от стандартной группировки.',
        'Применять ранжирующие функции (ROW_NUMBER(), RANK(), DENSE_RANK()), агрегатные оконные функции (SUM(), '
        'AVG(), COUNT()) для нарастающих итогов и функции смещения (LAG(), LEAD()) для сравнения показателей во '
        'времени.',
        'Преобразовывать данные из «длинного» формата в «широкий» (PIVOT-преобразование) с использованием '
        'условной агрегации (CASE).',
        'Понимать представления (Views) как механизм абстракции данных и повышения уровня безопасности, '
        'различать модифицируемые, немодифицируемые и материализованные представления.',
    ])
    c.h('Постановка задачи:')
    c.p('Для выполнения практической работы необходимо последовательно выполнить поставленные задачи, используя '
        'собственную базу данных. Все примеры методического пособия основаны на демонстрационной базе данных '
        '«Аптека»; задача – адаптировать каждую из них к логической структуре и предметной области базы данных '
        '«Сеть автосервисов».')

    c.h('Задание 1:')
    c.p('Найти топ-3 записи внутри каждой группы. Возьмём связку «Сервисный центр» (родительская таблица '
        'service_center) и «Отзывы» (таблица review). Числовым признаком, по которому ищется топ-3, станет оценка '
        'клиента – столбец rating.')
    c.q("""WITH RankedReviews AS (
    SELECT
        center_id,
        id AS review_id,
        rating,
        DENSE_RANK() OVER (
            PARTITION BY center_id
            ORDER BY rating DESC
        ) AS rating_rank
    FROM review
)
SELECT
    sc.name AS center_name,
    rr.review_id,
    rr.rating,
    rr.rating_rank
FROM RankedReviews AS rr
JOIN service_center AS sc ON rr.center_id = sc.id
WHERE rr.rating_rank <= 3
ORDER BY center_name, rr.rating_rank;""", cap='Использование ранжирующей функции DENSE_RANK')
    c.p('Запрос берёт все отзывы и с помощью PARTITION BY center_id разбивает их на группы по сервисным центрам. '
        'Внутри каждого окна ORDER BY rating DESC сортирует отзывы от 10 баллов к 1, а DENSE_RANK() раздаёт им '
        'места без пропусков: одинаковые оценки получают одинаковый ранг. Внешний запрос отсекает всё, что не '
        'попало в топ-3.')

    c.h('Задание 2:')
    c.p('Посчитаем кумулятивную выручку каждого сервисного центра с разбивкой по месяцам.')
    c.q("""WITH MonthlyRevenue AS (
    SELECT
        sc.name AS center_name,
        DATE_TRUNC('month', p.payment_date)::DATE AS pay_month,
        SUM(p.amount) AS monthly_amount
    FROM payment AS p
    JOIN repair_order AS ro ON p.order_id = ro.id
    JOIN service_center AS sc ON ro.center_id = sc.id
    GROUP BY sc.name, pay_month
)
SELECT
    center_name AS "Сервисный центр",
    pay_month AS "Месяц",
    monthly_amount AS "Выручка за месяц",
    SUM(monthly_amount) OVER (
        PARTITION BY center_name
        ORDER BY pay_month
    ) AS "Нарастающий итог"
FROM MonthlyRevenue
ORDER BY center_name, pay_month;""", cap='Использование агрегатных оконных функций')
    c.p('В CTE MonthlyRevenue оплаты группируются по центрам и месяцам (DATE_TRUNC). В основном запросе '
        'применяется SUM() OVER(): PARTITION BY изолирует расчёты для каждого центра, а ORDER BY суммирует '
        'значения хронологически – от первого месяца к текущему.')

    c.h('Задание 3:')
    c.p('Сравним общую выручку сети за текущий и предыдущий месяц для оценки динамики.')
    c.q("""WITH TotalMonthlyRevenue AS (
    SELECT
        DATE_TRUNC('month', payment_date)::DATE AS pay_month,
        SUM(amount) AS total_amount
    FROM payment
    GROUP BY pay_month
)
SELECT
    pay_month AS "Месяц",
    total_amount AS "Выручка за текущий месяц",
    LAG(total_amount, 1, 0) OVER (ORDER BY pay_month) AS "Выручка за предыдущий месяц",
    total_amount - LAG(total_amount, 1, 0) OVER (ORDER BY pay_month) AS "Изменение"
FROM TotalMonthlyRevenue
ORDER BY pay_month;""", cap='Использование функции смещения (LAG)')
    c.p('В CTE рассчитывается суммарная выручка сети по месяцам. Во внешнем запросе функция LAG() обращается к '
        'предыдущей строке отсортированного по дате набора и извлекает выручку прошлого месяца; для первой '
        'строки возвращается значение по умолчанию 0.')

    c.h('Задание 4:')
    c.p('Построим сводный отчёт о выручке по каждой категории услуг с разбивкой по кварталам года.')
    c.q("""SELECT
    scat.name AS "Категория услуг",

    SUM(CASE
        WHEN EXTRACT(QUARTER FROM ro.created_at) = 1 THEN os.price
        ELSE 0
    END) AS "Q1",

    SUM(CASE
        WHEN EXTRACT(QUARTER FROM ro.created_at) = 2 THEN os.price
        ELSE 0
    END) AS "Q2",

    SUM(CASE
        WHEN EXTRACT(QUARTER FROM ro.created_at) = 3 THEN os.price
        ELSE 0
    END) AS "Q3",

    SUM(CASE
        WHEN EXTRACT(QUARTER FROM ro.created_at) = 4 THEN os.price
        ELSE 0
    END) AS "Q4"

FROM service_category AS scat
JOIN service AS s ON s.category_id = scat.id
JOIN order_service AS os ON os.service_id = s.id
JOIN repair_order AS ro ON os.order_id = ro.id
GROUP BY scat.name
ORDER BY scat.name;""", cap='PIVOT-преобразование с помощью условной агрегации')
    c.p('Данные группируются по названию категории. Для формирования столбцов Q1–Q4 используется условная '
        'агрегация: SUM() суммирует стоимость работы только в том случае, если EXTRACT(QUARTER) подтверждает, что '
        'заказ-наряд относится к нужному кварталу; иначе CASE возвращает 0.')

    c.h('Задание 5:')
    c.p('Создадим простое представление, которое отображает только клиентов из «чёрного списка» '
        '(is_blacklisted = true).')
    c.q("""CREATE OR REPLACE VIEW blacklisted_clients AS
SELECT
    id,
    last_name,
    first_name,
    phone,
    email,
    registration_date,
    is_blacklisted
FROM client
WHERE is_blacklisted = true;
SELECT * FROM blacklisted_clients;""", cap='Создание модифицируемого представления')
    c.p('Запрос обращается к одной таблице (client) и фильтрует строки. Так как он не содержит агрегатов, '
        'DISTINCT, GROUP BY и соединений, PostgreSQL автоматически делает это представление модифицируемым.')

    c.h('Задание 6:')
    c.p('Вставим новую строку прямо в представление – СУБД автоматически «прокинет» её в базовую таблицу client. '
        'Затем удалим эту запись таким же образом.')
    c.q("""INSERT INTO blacklisted_clients (id, last_name, first_name, phone, email, registration_date, is_blacklisted)
VALUES (13, 'Мошенников', 'Олег', '+79990000013', 'fraud@mail.ru', CURRENT_DATE, true);

SELECT id, last_name, phone, is_blacklisted FROM client WHERE last_name = 'Мошенников';""",
        cap='Добавляем клиента в «чёрный список» через представление и проверяем наличие в таблице')
    c.q("""DELETE FROM blacklisted_clients
WHERE last_name = 'Мошенников';

SELECT id, last_name, phone, is_blacklisted FROM client WHERE last_name = 'Мошенников';""",
        cap='Удаляем его через представление – в таблице client записи больше нет')

    c.h('Задание 7:')
    c.p('Создадим сводный аналитический отчёт по сервисным центрам (статистика отзывов).')
    c.q("""CREATE OR REPLACE VIEW center_analytics_summary AS
SELECT
    sc.name AS center_name,
    COUNT(r.id) AS total_reviews,
    COALESCE(ROUND(AVG(r.rating), 2), 0) AS average_rating,
    COUNT(r.id) FILTER (WHERE r.rating >= 8) AS positive_reviews_count
FROM service_center AS sc
LEFT JOIN review AS r ON sc.id = r.center_id
GROUP BY sc.name;

SELECT * FROM center_analytics_summary ORDER BY average_rating DESC;""",
        cap='Создание немодифицируемого аналитического представления')
    c.p('Запрос объединяет таблицы service_center и review через LEFT JOIN (в отчёт попадают и центры без '
        'отзывов), использует агрегаты COUNT и AVG, а также условную агрегацию FILTER. Наличие JOIN, GROUP BY и '
        'агрегатных функций делает представление немодифицируемым (только для чтения). Проверим это:')
    c.q("""UPDATE center_analytics_summary
SET total_reviews = 100
WHERE center_name = 'АвтоПрофи Север';""", cap='Попытка изменить немодифицируемое представление', show='error_ok')

    c.h('Задание 8:')
    c.p('Отберём самые успешные сервисные центры сети с помощью аналитического представления.')
    c.q("""SELECT
    center_name,
    average_rating,
    total_reviews
FROM center_analytics_summary
WHERE average_rating >= 7.00
ORDER BY average_rating DESC;""", cap='Использование аналитического представления в запросах')
    c.p('Вся логика вычислений и соединений уже выполнена внутри представления, поэтому для фильтрации '
        'достаточно простого условия WHERE.')

    c.h('Задание 9:')
    c.p('Создадим материализованное представление со статистикой по каждому клиенту (количество заказ-нарядов, '
        'сумма оплат, средний чек) для ускорения аналитических запросов. Для ускорения поиска по id клиента '
        'добавлен уникальный B-Tree индекс, а для поддержания актуальности данных используется команда '
        'REFRESH MATERIALIZED VIEW.')
    c.q("""CREATE MATERIALIZED VIEW client_analytics AS
SELECT
    cl.id AS client_id,
    cl.last_name || ' ' || cl.first_name AS client_name,
    COUNT(DISTINCT ro.id) AS total_orders,
    COALESCE(SUM(p.amount), 0) AS total_paid,
    ROUND(AVG(p.amount), 2) AS avg_check
FROM client cl
    LEFT JOIN car c ON cl.id = c.client_id
    LEFT JOIN repair_order ro ON c.id = ro.car_id
    LEFT JOIN payment p ON ro.id = p.order_id
GROUP BY cl.id, client_name;

CREATE UNIQUE INDEX idx_client_analytics_id ON client_analytics (client_id);

REFRESH MATERIALIZED VIEW client_analytics;""", cap_code='Создание и обновление материализованного представления')
    c.q("""SELECT * FROM client_analytics ORDER BY total_paid DESC;""", cap='Результат запроса к материализованному представлению')

    c.h('Вывод по практической работе:')
    c.p('В результате выполнения практической работы были достигнуты поставленные цели и решены все девять '
        'задач, адаптированных под предметную область сети автосервисов. На практике закреплено применение '
        'ранжирующих и агрегатных оконных функций, а также функции смещения LAG для анализа помесячной выручки и '
        'расчёта кумулятивных итогов. Освоены методы трансформации данных из «длинного» формата в «широкий» с '
        'использованием условной агрегации. Созданы модифицируемое, немодифицируемое и материализованное '
        'представления, на практике проверены условия, при которых представление допускает изменение данных.')
