ALTER TABLE action_log ADD COLUMN IF NOT EXISTS ip_address inet;
SELECT setval(pg_get_serial_sequence('asset', 'id'), COALESCE((SELECT MAX(id) FROM asset), 1));
SELECT setval(pg_get_serial_sequence('action_log', 'id'), COALESCE((SELECT MAX(id) FROM action_log), 1));
SELECT setval(pg_get_serial_sequence('user_logs', 'log_id'), COALESCE((SELECT MAX(log_id) FROM user_logs), 1));
DO $$
BEGIN
    INSERT INTO asset (file_path, version, weight, asset_type_id, game_project_id)
    SELECT
        '/assets/generated/asset_' || i || '.fbx',
        'v' || floor(random() * 5 + 1)::int || '.' || floor(random() * 10)::int,
        CASE WHEN random() < 0.01 THEN 0.00 ELSE round((random() * 500 + 1)::numeric, 2) END,
        floor(random() * 10 + 1)::int,
        floor(random() * 10 + 1)::int
    FROM generate_series(1, 20000) AS i;

    INSERT INTO action_log (action_date, action_type, details, employee_id, ip_address)
    SELECT
        NOW() - (random() * interval '1000 days'),
        (ARRAY['AUTH_SUCCESS', 'TASK_CREATED', 'BUILD_UPLOAD', 'BUG_CLOSED', 'ASSET_UPDATE'])[floor(random() * 5 + 1)::int],
        'Сгенерированное событие №' || i,
        floor(random() * 10 + 1)::int,
        ('192.168.' || floor(random() * 254 + 1)::int || '.' || floor(random() * 254 + 1)::int)::inet
    FROM generate_series(1, 20000) AS i;

    INSERT INTO user_logs (created_at, client_id, event_data)
    SELECT
        NOW() - (random() * interval '365 days'),
        floor(random() * 10 + 1)::int,
        jsonb_build_object(
            'event', (ARRAY['login', 'play_session', 'item_drop', 'achievement', 'purchase'])[floor(random() * 5 + 1)::int],
            'os', (ARRAY['Windows', 'macOS', 'Linux'])[floor(random() * 3 + 1)::int],
            'tags', (
                SELECT jsonb_agg(DISTINCT tag)
                FROM (
                    SELECT (ARRAY['promo', 'ranked', 'coop', 'beta', 'dlc'])[floor(random() * 5 + 1)::int] AS tag
                    FROM generate_series(1, 2)
                ) t
            ),
            'playtime_minutes', floor(random() * 240 + 5)::int
        )
    FROM generate_series(1, 20000) AS i;
END $$;

VACUUM ANALYZE asset, action_log, user_logs;
-----------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight
FROM asset
WHERE file_path = '/assets/generated/asset_15000.fbx';
------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight
FROM asset
WHERE file_path = '/assets/generated/asset_15000.fbx';
-----------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight, game_project_id
FROM asset
WHERE game_project_id = 1 AND weight BETWEEN 10.00 AND 50.00;
------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_asset_project_weight ON asset (game_project_id, weight);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight, game_project_id
FROM asset
WHERE game_project_id = 1 AND weight BETWEEN 10.00 AND 50.00;
-------------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight
FROM asset
WHERE LOWER(file_path) = '/assets/generated/asset_15000.fbx';
-------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_asset_lower_path ON asset (LOWER(file_path));

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight
FROM asset
WHERE LOWER(file_path) = '/assets/generated/asset_15000.fbx';
--------------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight
FROM asset
WHERE weight = 0;
--------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_asset_zero_weight ON asset (id)
WHERE weight = 0;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, file_path, weight
FROM asset
WHERE weight = 0;
---------------------------------------------------------------------------------------------------------------------------------------------------------
-- Гарантируем наличие тестового IP в таблице
UPDATE action_log
SET ip_address = '192.168.100.100'
WHERE id = (SELECT MIN(id) FROM action_log);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address = '192.168.100.100';
----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_action_log_ip_hash ON action_log USING HASH (ip_address);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address = '192.168.100.100';
----------------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address << '192.168.100.0/24';
----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_action_log_ip_gist ON action_log USING GIST (ip_address inet_ops);

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date, ip_address
FROM action_log
WHERE ip_address << '192.168.100.0/24';
----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_action_log_date_btree ON action_log (action_date);

SELECT pg_size_pretty(pg_relation_size('idx_action_log_date_btree')) AS btree_size;
-----------------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date
FROM action_log
WHERE action_date BETWEEN '2026-01-01' AND '2026-03-01';
-----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX tmp_action_log_date_idx ON action_log (action_date);
CLUSTER action_log USING tmp_action_log_date_idx;
DROP INDEX tmp_action_log_date_idx;
ANALYZE action_log;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id, action_type, action_date
FROM action_log
WHERE action_date BETWEEN '2026-01-01' AND '2026-03-01';
-----------------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT file_path, weight
FROM asset
WHERE file_path = '/assets/generated/asset_15000.fbx';
-----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_asset_path_incl_weight ON asset (file_path) INCLUDE (weight);
VACUUM ANALYZE asset;

EXPLAIN (ANALYZE, BUFFERS)
SELECT file_path, weight
FROM asset
WHERE file_path = '/assets/generated/asset_15000.fbx';
-----------------------------------------------------------------------------------------------------------------------------------------------------------
EXPLAIN (ANALYZE, BUFFERS)
SELECT log_id, client_id
FROM user_logs
WHERE event_data @> '{"event": "item_drop", "os": "Linux", "tags": ["promo"]}';
-----------------------------------------------------------------------------------------------------------------------------------------------------------
UPDATE asset SET game_project_id = 2 WHERE game_project_id = 1;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM asset WHERE game_project_id = 1;
-----------------------------------------------------------------------------------------------------------------------------------------------------------
ANALYZE asset;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM asset WHERE game_project_id = 1;
-----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_asset_weight_cluster ON asset (weight);

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM asset WHERE weight BETWEEN 100.00 AND 150.00;
-----------------------------------------------------------------------------------------------------------------------------------------------------------
CLUSTER asset USING idx_asset_weight_cluster;
ANALYZE asset;

EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM asset WHERE weight BETWEEN 100.00 AND 150.00;
-----------------------------------------------------------------------------------------------------------------------------------------------------------
CREATE INDEX idx_asset_version_unused ON asset (version);

SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan
FROM pg_stat_user_indexes
WHERE relname = 'asset'
ORDER BY idx_scan ASC, indexrelname;
-----------------------------------------------------------------------------------------------------------------------------------------------------------
DROP INDEX idx_asset_version_unused;

SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan
FROM pg_stat_user_indexes
WHERE relname = 'asset'
ORDER BY idx_scan ASC, indexrelname;
-----------------------------------------------------------------------------------------------------------------------------------------------------------