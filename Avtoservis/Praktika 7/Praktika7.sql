ALTER TABLE action_log ADD COLUMN IF NOT EXISTS ip_address inet;
ALTER TABLE spare_part SET (autovacuum_enabled = false);

DO $$
BEGIN
    INSERT INTO spare_part (article, name, manufacturer, weight_kg, price, quantity, center_id)
    SELECT
        'ART-' || i,
        (ARRAY['Фильтр масляный', 'Колодки тормозные', 'Амортизатор', 'Свеча зажигания',
               'Ремень ГРМ', 'Датчик ABS', 'Рычаг подвески', 'Лампа H7'])[floor(random() * 8 + 1)::int] || ' #' || i,
        (ARRAY['Bosch', 'Mann', 'NGK', 'Kayaba', 'Gates', 'Brembo', 'Valeo', 'Febi'])[floor(random() * 8 + 1)::int],
        round((random() * 20)::numeric, 2),
        CASE WHEN random() < 0.01 THEN 0.00 ELSE round((random() * 30000 + 100)::numeric, 2) END,
        floor(random() * 100)::int,
        floor(random() * 10 + 1)::int
    FROM generate_series(1, 20000) AS i;

    INSERT INTO action_log (action_date, action_type, details, employee_id, ip_address)
    SELECT
        NOW() - (random() * interval '1000 days'),
        (ARRAY['AUTH_SUCCESS', 'ORDER_CREATED', 'ORDER_CLOSED', 'PART_ISSUED', 'PRICE_UPDATE'])[floor(random() * 5 + 1)::int],
        'Сгенерированное событие №' || i,
        floor(random() * 10 + 1)::int,
        ('10.10.' || floor(random() * 254 + 1)::int || '.' || floor(random() * 254 + 1)::int)::inet
    FROM generate_series(1, 20000) AS i;

    INSERT INTO client_app_logs (created_at, client_id, event_data)
    SELECT
        NOW() - (random() * interval '365 days'),
        floor(random() * 12 + 1)::int,
        jsonb_build_object(
            'event', (ARRAY['login', 'booking', 'push_open', 'payment', 'chat'])[floor(random() * 5 + 1)::int],
            'os', (ARRAY['Android', 'iOS', 'Web'])[floor(random() * 3 + 1)::int],
            'tags', (
                SELECT jsonb_agg(DISTINCT tag)
                FROM (
                    SELECT (ARRAY['promo', 'winter', 'tires', 'oil', 'vip'])[floor(random() * 5 + 1)::int] AS tag
                    FROM generate_series(1, 2)
                ) t
            ),
            'center_id', floor(random() * 10 + 1)::int
        )
    FROM generate_series(1, 20000) AS i;
END $$;

VACUUM ANALYZE spare_part, action_log, client_app_logs;
------------------------------------------------------------------------------------------
SELECT 'spare_part' AS table_name, COUNT(*) FROM spare_part
UNION ALL SELECT 'action_log', COUNT(*) FROM action_log
UNION ALL SELECT 'client_app_logs', COUNT(*) FROM client_app_logs;
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, name, price
FROM spare_part
WHERE article = 'ART-15000';
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_article ON spare_part (article);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, name, price
FROM spare_part
WHERE article = 'ART-15000';
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, price, center_id
FROM spare_part
WHERE center_id = 1 AND price BETWEEN 1000.00 AND 3000.00;
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_center_price ON spare_part (center_id, price);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, price, center_id
FROM spare_part
WHERE center_id = 1 AND price BETWEEN 1000.00 AND 3000.00;
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, name, price
FROM spare_part
WHERE LOWER(article) = 'art-15000';
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_lower_article ON spare_part (LOWER(article));

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, name, price
FROM spare_part
WHERE LOWER(article) = 'art-15000';
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, name, price
FROM spare_part
WHERE price = 0;
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_zero_price ON spare_part (id)
WHERE price = 0;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, article, name, price
FROM spare_part
WHERE price = 0;
------------------------------------------------------------------------------------------
-- гарантируем наличие тестового IP в таблице
UPDATE action_log SET ip_address = '10.10.100.100'
WHERE id = (SELECT MIN(id) FROM action_log WHERE ip_address IS NOT NULL);
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address = '10.10.100.100';
------------------------------------------------------------------------------------------
CREATE INDEX idx_action_log_ip_hash ON action_log USING HASH (ip_address);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address = '10.10.100.100';
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address << '10.10.100.0/24';
------------------------------------------------------------------------------------------
CREATE INDEX idx_action_log_ip_gist ON action_log USING GIST (ip_address inet_ops);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address << '10.10.100.0/24';
------------------------------------------------------------------------------------------
CREATE INDEX idx_action_log_date_btree ON action_log (action_date);

SELECT pg_size_pretty(pg_relation_size('idx_action_log_date_btree')) AS btree_size;
------------------------------------------------------------------------------------------
DROP INDEX idx_action_log_date_btree;
CREATE INDEX idx_action_log_date_brin ON action_log USING BRIN (action_date) WITH (pages_per_range = 1);

SELECT pg_size_pretty(pg_relation_size('idx_action_log_date_brin')) AS brin_size;
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date
FROM action_log
WHERE action_date BETWEEN '2026-01-01' AND '2026-03-01';
------------------------------------------------------------------------------------------
CREATE INDEX tmp_action_log_date_idx ON action_log (action_date);
CLUSTER action_log USING tmp_action_log_date_idx;
DROP INDEX tmp_action_log_date_idx;
ANALYZE action_log;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date
FROM action_log
WHERE action_date BETWEEN '2026-01-01' AND '2026-03-01';
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT article, price
FROM spare_part
WHERE article = 'ART-15000';
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_article_incl_price ON spare_part (article) INCLUDE (price);
VACUUM ANALYZE spare_part;

EXPLAIN (ANALYZE, BUFFERS)
SELECT article, price
FROM spare_part
WHERE article = 'ART-15000';
------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT log_id, client_id
FROM client_app_logs
WHERE event_data @> '{"event": "booking", "os": "iOS", "tags": ["winter"]}';
------------------------------------------------------------------------------------------
CREATE INDEX idx_client_app_logs_event_gin ON client_app_logs USING GIN (event_data);

EXPLAIN (ANALYZE, BUFFERS)
SELECT log_id, client_id
FROM client_app_logs
WHERE event_data @> '{"event": "booking", "os": "iOS", "tags": ["winter"]}';
------------------------------------------------------------------------------------------
UPDATE spare_part SET center_id = 2 WHERE center_id = 1;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM spare_part WHERE center_id = 1;
------------------------------------------------------------------------------------------
ANALYZE spare_part;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM spare_part WHERE center_id = 1;
------------------------------------------------------------------------------------------
VACUUM spare_part;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM spare_part WHERE center_id = 1;
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_weight ON spare_part (weight_kg);

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM spare_part WHERE weight_kg BETWEEN 5.00 AND 6.00;
------------------------------------------------------------------------------------------
CLUSTER spare_part USING idx_spare_part_weight;
ANALYZE spare_part;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM spare_part WHERE weight_kg BETWEEN 5.00 AND 6.00;
------------------------------------------------------------------------------------------
CREATE INDEX idx_spare_part_manufacturer_unused ON spare_part (manufacturer);

SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE relname = 'spare_part'
ORDER BY idx_scan ASC, indexrelname;
------------------------------------------------------------------------------------------
DROP INDEX idx_spare_part_manufacturer_unused;

SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan
FROM pg_stat_user_indexes
WHERE relname = 'spare_part'
ORDER BY idx_scan ASC, indexrelname;
------------------------------------------------------------------------------------------
ALTER TABLE spare_part RESET (autovacuum_enabled);
------------------------------------------------------------------------------------------
