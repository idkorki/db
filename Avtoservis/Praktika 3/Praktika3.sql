SELECT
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
ORDER BY s.base_price DESC;
------------------------------------------------------------------------------------------
SELECT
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
GROUP BY sc.name;
------------------------------------------------------------------------------------------
SELECT
    article,
    name,
    price
FROM spare_part
WHERE price > (
    SELECT AVG(price)
    FROM spare_part
);
------------------------------------------------------------------------------------------
SELECT
    last_name,
    first_name,
    phone
FROM client
WHERE id IN (
    SELECT c.client_id
    FROM car AS c
    JOIN repair_order AS ro ON ro.car_id = c.id
    WHERE ro.created_at >= (CURRENT_DATE - INTERVAL '6 months')
);
------------------------------------------------------------------------------------------
SELECT
    sc.name AS center_name
FROM service_center AS sc
WHERE EXISTS (
    SELECT 1
    FROM review AS r
    WHERE r.center_id = sc.id
      AND LOWER(r.text) LIKE '%долго%'
);
------------------------------------------------------------------------------------------
SELECT DISTINCT
    sc.name AS center_name
FROM service_center AS sc
JOIN review AS r ON sc.id = r.center_id
WHERE LOWER(r.text) LIKE '%долго%';
------------------------------------------------------------------------------------------
WITH slow_centers AS (
    SELECT DISTINCT center_id
    FROM review
    WHERE LOWER(text) LIKE '%долго%'
)
SELECT
    sc.name AS center_name
FROM service_center AS sc
JOIN slow_centers AS s ON sc.id = s.center_id;
------------------------------------------------------------------------------------------
ALTER TABLE employee ADD COLUMN manager_id integer;

ALTER TABLE employee ADD CONSTRAINT employee_manager_id_fk
    FOREIGN KEY (manager_id) REFERENCES employee(id) ON DELETE SET NULL;

UPDATE employee SET manager_id = 1 WHERE id IN (2, 9, 10);
UPDATE employee SET manager_id = 2 WHERE id IN (3, 6, 7);
UPDATE employee SET manager_id = 3 WHERE id IN (4, 5);
UPDATE employee SET manager_id = 6 WHERE id = 8;

SELECT id, login, manager_id FROM employee ORDER BY id;
------------------------------------------------------------------------------------------
WITH RECURSIVE subordinates AS (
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
FROM subordinates;
------------------------------------------------------------------------------------------
SELECT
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
LIMIT 10;
------------------------------------------------------------------------------------------
SELECT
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
WHERE ro.closed_at IS NOT NULL;
------------------------------------------------------------------------------------------
CREATE TABLE client_app_logs (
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

SELECT * FROM client_app_logs;
------------------------------------------------------------------------------------------
WITH android_logins AS (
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
JOIN android_logins AS al ON c.id = al.client_id;
------------------------------------------------------------------------------------------
UPDATE client_app_logs
SET event_data = event_data || '{"source": "mobile_app"}'::jsonb;

SELECT log_id, event_data
FROM client_app_logs;
------------------------------------------------------------------------------------------
UPDATE client_app_logs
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
ORDER BY log_id;
------------------------------------------------------------------------------------------
