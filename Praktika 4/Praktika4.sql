WITH RankedReviews AS (
    SELECT
        game_project_id,
        id AS review_id,
        rating,
        DENSE_RANK() OVER (
            PARTITION BY game_project_id 
            ORDER BY rating DESC
        ) AS rating_rank
    FROM review
)
SELECT
    gp.name AS project_name,
    rr.review_id,
    rr.rating,
    rr.rating_rank
FROM RankedReviews AS rr
JOIN game_project AS gp ON rr.game_project_id = gp.id
WHERE rr.rating_rank <= 3
ORDER BY project_name, rr.rating_rank;
------------------------------------------------------------------------------
WITH MonthlySales AS (
    SELECT 
        gp.name AS game_name,
        DATE_TRUNC('month', p.purchase_date)::DATE AS sale_month,
        SUM(pi.price) AS monthly_amount
    FROM purchase AS p
    JOIN purchase_item AS pi ON p.id = pi.purchase_id
    JOIN game_project AS gp ON pi.game_project_id = gp.id
    GROUP BY gp.name, sale_month
)
SELECT 
    game_name AS "Название игры",
    sale_month AS "Месяц продаж",
    monthly_amount AS "Выручка за месяц",
    SUM(monthly_amount) OVER (
        PARTITION BY game_name 
        ORDER BY sale_month
    ) AS "Нарастающий итог"
FROM MonthlySales
ORDER BY game_name, sale_month;
------------------------------------------------------------------------------
WITH TotalMonthlySales AS (
    SELECT 
        DATE_TRUNC('month', p.purchase_date)::DATE AS sale_month,
        SUM(pi.price) AS total_amount
    FROM purchase AS p
    JOIN purchase_item AS pi ON p.id = pi.purchase_id
    GROUP BY sale_month
)
SELECT 
    sale_month AS "Месяц",
    total_amount AS "Продажи за текущий месяц",
    LAG(total_amount, 1, 0) OVER (ORDER BY sale_month) AS "Продажи за предыдущий месяц"
FROM TotalMonthlySales
ORDER BY sale_month;
------------------------------------------------------------------------------
SELECT 
    gp.name AS "Название игры",
    
    SUM(CASE 
        WHEN EXTRACT(QUARTER FROM p.purchase_date) = 1 THEN pi.price 
        ELSE 0 
    END) AS "Q1",
    
    SUM(CASE 
        WHEN EXTRACT(QUARTER FROM p.purchase_date) = 2 THEN pi.price 
        ELSE 0 
    END) AS "Q2",
    
    SUM(CASE 
        WHEN EXTRACT(QUARTER FROM p.purchase_date) = 3 THEN pi.price 
        ELSE 0 
    END) AS "Q3",
    
    SUM(CASE 
        WHEN EXTRACT(QUARTER FROM p.purchase_date) = 4 THEN pi.price 
        ELSE 0 
    END) AS "Q4"

FROM game_project AS gp
JOIN purchase_item AS pi ON gp.id = pi.game_project_id
JOIN purchase AS p ON pi.purchase_id = p.id
GROUP BY gp.name
ORDER BY gp.name;
------------------------------------------------------------------------------
CREATE OR REPLACE VIEW banned_clients AS
SELECT 
    id, 
    nickname, 
    email, 
    registration_date, 
    is_banned
FROM client
WHERE is_banned = true;
SELECT * FROM banned_clients;
------------------------------------------------------------------------------
INSERT INTO banned_clients (id, nickname, email, registration_date, is_banned) 
VALUES (11, 'Cheater_777', 'cheat@mail.ru', CURRENT_DATE, true);

SELECT * FROM client WHERE nickname = 'Cheater_777';

DELETE FROM banned_clients 
WHERE nickname = 'Cheater_777';

SELECT * FROM client WHERE nickname = 'Cheater_777';
------------------------------------------------------------------------------
CREATE OR REPLACE VIEW project_analytics_summary AS
SELECT 
    gp.name AS project_name,
    COUNT(r.id) AS total_reviews,
    COALESCE(ROUND(AVG(r.rating), 2), 0) AS average_rating,

    COUNT(r.id) FILTER (WHERE r.rating >= 8) AS positive_reviews_count
FROM game_project AS gp
LEFT JOIN review AS r ON gp.id = r.game_project_id
GROUP BY gp.name;

SELECT * FROM project_analytics_summary ORDER BY average_rating DESC;
------------------------------------------------------------------------------
SELECT 
    project_name, 
    average_rating, 
    total_reviews
FROM project_analytics_summary
WHERE average_rating >= 8.00
ORDER BY average_rating DESC;
------------------------------------------------------------------------------
CREATE MATERIALIZED VIEW client_analytics AS
SELECT 
    c.id AS client_id,
    c.nickname AS client_nickname,
    COUNT(DISTINCT p.id) AS total_purchases,
    COALESCE(SUM(pi.price), 0) AS total_spent,
    ROUND(AVG(pi.price), 2) AS avg_check
FROM client c
    LEFT JOIN purchase p ON c.id = p.client_id
    LEFT JOIN purchase_item pi ON p.id = pi.purchase_id
GROUP BY c.id, c.nickname;

CREATE UNIQUE INDEX idx_client_analytics_id ON client_analytics (client_id);

REFRESH MATERIALIZED VIEW client_analytics;
SELECT * FROM client_analytics;
------------------------------------------------------------------------------