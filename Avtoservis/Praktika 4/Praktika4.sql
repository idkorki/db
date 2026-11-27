WITH RankedReviews AS (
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
ORDER BY center_name, rr.rating_rank;
------------------------------------------------------------------------------------------
WITH MonthlyRevenue AS (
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
ORDER BY center_name, pay_month;
------------------------------------------------------------------------------------------
WITH TotalMonthlyRevenue AS (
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
ORDER BY pay_month;
------------------------------------------------------------------------------------------
SELECT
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
ORDER BY scat.name;
------------------------------------------------------------------------------------------
CREATE OR REPLACE VIEW blacklisted_clients AS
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
SELECT * FROM blacklisted_clients;
------------------------------------------------------------------------------------------
INSERT INTO blacklisted_clients (id, last_name, first_name, phone, email, registration_date, is_blacklisted)
VALUES (13, 'Мошенников', 'Олег', '+79990000013', 'fraud@mail.ru', CURRENT_DATE, true);

SELECT id, last_name, phone, is_blacklisted FROM client WHERE last_name = 'Мошенников';
------------------------------------------------------------------------------------------
DELETE FROM blacklisted_clients
WHERE last_name = 'Мошенников';

SELECT id, last_name, phone, is_blacklisted FROM client WHERE last_name = 'Мошенников';
------------------------------------------------------------------------------------------
CREATE OR REPLACE VIEW center_analytics_summary AS
SELECT
    sc.name AS center_name,
    COUNT(r.id) AS total_reviews,
    COALESCE(ROUND(AVG(r.rating), 2), 0) AS average_rating,
    COUNT(r.id) FILTER (WHERE r.rating >= 8) AS positive_reviews_count
FROM service_center AS sc
LEFT JOIN review AS r ON sc.id = r.center_id
GROUP BY sc.name;

SELECT * FROM center_analytics_summary ORDER BY average_rating DESC;
------------------------------------------------------------------------------------------
UPDATE center_analytics_summary
SET total_reviews = 100
WHERE center_name = 'АвтоПрофи Север';
------------------------------------------------------------------------------------------
SELECT
    center_name,
    average_rating,
    total_reviews
FROM center_analytics_summary
WHERE average_rating >= 7.00
ORDER BY average_rating DESC;
------------------------------------------------------------------------------------------
CREATE MATERIALIZED VIEW client_analytics AS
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

REFRESH MATERIALIZED VIEW client_analytics;
------------------------------------------------------------------------------------------
SELECT * FROM client_analytics ORDER BY total_paid DESC;
------------------------------------------------------------------------------------------
