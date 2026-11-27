SELECT version();
------------------------------------------------------------------------------------------------------------------------------------
SELECT * FROM public.project_analytics_summary ORDER BY project_name;
--------------------------------------------------------------------
SELECT * FROM public.banned_clients ORDER BY id;
--------------------------------------------------------------------
SELECT current_database(), session_user, current_user;
--------------------------------------------------------------------
SELECT 'action_log' AS table_name, COUNT(*) AS row_count FROM public.action_log
UNION ALL SELECT 'asset', COUNT(*) FROM public.asset
UNION ALL SELECT 'asset_type', COUNT(*) FROM public.asset_type
UNION ALL SELECT 'bug_report', COUNT(*) FROM public.bug_report
UNION ALL SELECT 'build_version', COUNT(*) FROM public.build_version
UNION ALL SELECT 'client', COUNT(*) FROM public.client
UNION ALL SELECT 'client_audit_log', COUNT(*) FROM public.client_audit_log
UNION ALL SELECT 'digital_store', COUNT(*) FROM public.digital_store
UNION ALL SELECT 'employee', COUNT(*) FROM public.employee
UNION ALL SELECT 'game_project', COUNT(*) FROM public.game_project
UNION ALL SELECT 'game_sales_stats', COUNT(*) FROM public.game_sales_stats
UNION ALL SELECT 'patch', COUNT(*) FROM public.patch
UNION ALL SELECT 'purchase', COUNT(*) FROM public.purchase
UNION ALL SELECT 'purchase_item', COUNT(*) FROM public.purchase_item
UNION ALL SELECT 'review', COUNT(*) FROM public.review
UNION ALL SELECT 'role', COUNT(*) FROM public.role
UNION ALL SELECT 'task', COUNT(*) FROM public.task
UNION ALL SELECT 'task_status', COUNT(*) FROM public.task_status
UNION ALL SELECT 'user_logs', COUNT(*) FROM public.user_logs
ORDER BY table_name;
---------------------------------------------------------------------
\cd 'C:/Program Files/PostgreSQL/18/bin'
\! pg_dump
\echo Exit code: :SHELL_EXIT_CODE
---------------------------------------------------------------------
\cd 'C:/Program Files/PostgreSQL/18/bin'
\setenv PGHOST :HOST
\setenv PGPORT :PORT
\setenv PGUSER :USER
\setenv PGDATABASE :DBNAME
\! pg_dump -Fc -f "C:/db_dump/gamedev_practice.dump" -w
\echo Exit code: :SHELL_EXIT_CODE
---------------------------------------------------------------------
CREATE ROLE gamedev_owner
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    PASSWORD 'Rbd2026_Owner!42';

CREATE DATABASE gamedev_access OWNER gamedev_owner;

SELECT datname AS database_name,
       pg_get_userbyid(datdba) AS owner
FROM pg_database
WHERE datname = 'gamedev_access';
---------------------------------------------------------------------
SELECT current_database() AS database_name,
       session_user AS login_user,
       current_user AS active_role;
---------------------------------------------------------------------
\cd 'C:/Program Files/PostgreSQL/18/bin'
\setenv PGHOST :HOST
\setenv PGPORT :PORT
\setenv PGUSER :USER
\setenv PGDATABASE :DBNAME
\! pg_restore -d "%PGDATABASE%" --no-owner --no-acl --exit-on-error "C:/db_dump/gamedev_practice.dump" -w
\echo Exit code: :SHELL_EXIT_CODE
---------------------------------------------------------------------
SELECT 'action_log' AS table_name, COUNT(*) AS row_count FROM public.action_log
UNION ALL SELECT 'asset', COUNT(*) FROM public.asset
UNION ALL SELECT 'asset_type', COUNT(*) FROM public.asset_type
UNION ALL SELECT 'bug_report', COUNT(*) FROM public.bug_report
UNION ALL SELECT 'build_version', COUNT(*) FROM public.build_version
UNION ALL SELECT 'client', COUNT(*) FROM public.client
UNION ALL SELECT 'client_audit_log', COUNT(*) FROM public.client_audit_log
UNION ALL SELECT 'digital_store', COUNT(*) FROM public.digital_store
UNION ALL SELECT 'employee', COUNT(*) FROM public.employee
UNION ALL SELECT 'game_project', COUNT(*) FROM public.game_project
UNION ALL SELECT 'game_sales_stats', COUNT(*) FROM public.game_sales_stats
UNION ALL SELECT 'patch', COUNT(*) FROM public.patch
UNION ALL SELECT 'purchase', COUNT(*) FROM public.purchase
UNION ALL SELECT 'purchase_item', COUNT(*) FROM public.purchase_item
UNION ALL SELECT 'review', COUNT(*) FROM public.review
UNION ALL SELECT 'role', COUNT(*) FROM public.role
UNION ALL SELECT 'task', COUNT(*) FROM public.task
UNION ALL SELECT 'task_status', COUNT(*) FROM public.task_status
UNION ALL SELECT 'user_logs', COUNT(*) FROM public.user_logs
ORDER BY table_name;
----------------------------------------------------------------------
SELECT * FROM public.banned_clients ORDER BY id;
----------------------------------------------------------------------
CREATE SCHEMA gamedev AUTHORIZATION gamedev_owner;

ALTER TYPE public.full_name_type SET SCHEMA gamedev;

ALTER TABLE public.action_log SET SCHEMA gamedev;
ALTER TABLE public.asset SET SCHEMA gamedev;
ALTER TABLE public.asset_type SET SCHEMA gamedev;
ALTER TABLE public.bug_report SET SCHEMA gamedev;
ALTER TABLE public.build_version SET SCHEMA gamedev;
ALTER TABLE public.client SET SCHEMA gamedev;
ALTER TABLE public.client_audit_log SET SCHEMA gamedev;
ALTER TABLE public.digital_store SET SCHEMA gamedev;
ALTER TABLE public.employee SET SCHEMA gamedev;
ALTER TABLE public.game_project SET SCHEMA gamedev;
ALTER TABLE public.game_sales_stats SET SCHEMA gamedev;
ALTER TABLE public.patch SET SCHEMA gamedev;
ALTER TABLE public.purchase SET SCHEMA gamedev;
ALTER TABLE public.purchase_item SET SCHEMA gamedev;
ALTER TABLE public.review SET SCHEMA gamedev;
ALTER TABLE public.role SET SCHEMA gamedev;
ALTER TABLE public.task SET SCHEMA gamedev;
ALTER TABLE public.task_status SET SCHEMA gamedev;
ALTER TABLE public.user_logs SET SCHEMA gamedev;

ALTER VIEW public.banned_clients SET SCHEMA gamedev;
ALTER VIEW public.project_analytics_summary SET SCHEMA gamedev;
ALTER MATERIALIZED VIEW public.client_analytics SET SCHEMA gamedev;

ALTER FUNCTION public.get_game_revenue(integer) SET SCHEMA gamedev;
ALTER FUNCTION gamedev.get_game_revenue(integer) SET search_path = gamedev, pg_temp;

ALTER FUNCTION public.get_client_details(integer) SET SCHEMA gamedev;
ALTER FUNCTION gamedev.get_client_details(integer) SET search_path = gamedev, pg_temp;

ALTER FUNCTION public.get_client_purchase_history(integer) SET SCHEMA gamedev;
ALTER FUNCTION gamedev.get_client_purchase_history(integer) SET search_path = gamedev, pg_temp;

ALTER FUNCTION public.log_client_ban_status() SET SCHEMA gamedev;
ALTER FUNCTION gamedev.log_client_ban_status() SET search_path = gamedev, pg_temp;

ALTER FUNCTION public.validate_review_insertion() SET SCHEMA gamedev;
ALTER FUNCTION gamedev.validate_review_insertion() SET search_path = gamedev, pg_temp;

ALTER FUNCTION public.update_game_sales_stats() SET SCHEMA gamedev;
ALTER FUNCTION gamedev.update_game_sales_stats() SET search_path = gamedev, pg_temp;

ALTER PROCEDURE public.process_game_purchase(integer, integer, numeric, integer) SET SCHEMA gamedev;
ALTER PROCEDURE gamedev.process_game_purchase(integer, integer, numeric, integer) SET search_path = gamedev, pg_temp;

ALTER ROLE gamedev_owner IN DATABASE gamedev_access SET search_path = gamedev, public;
SET search_path = gamedev, public;
----------------------------------------------------------------------
SHOW search_path;
----------------------------------------------------------------------
SELECT n.nspname AS schema_name,
       c.relname AS object_name,
       CASE c.relkind
           WHEN 'r' THEN 'table'
           WHEN 'v' THEN 'view'
           WHEN 'm' THEN 'materialized view'
           WHEN 'S' THEN 'sequence'
       END AS object_type,
       pg_get_userbyid(c.relowner) AS owner
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'gamedev'
  AND c.relkind IN ('r', 'v', 'm', 'S')
ORDER BY object_type, object_name;
----------------------------------------------------------------------
SELECT t.tgname AS trigger_name,
       c.relname AS table_name,
       n.nspname AS function_schema,
       p.proname AS function_name,
       p.proconfig AS function_settings
FROM pg_trigger AS t
JOIN pg_class AS c ON c.oid = t.tgrelid
JOIN pg_proc AS p ON p.oid = t.tgfoid
JOIN pg_namespace AS n ON n.oid = p.pronamespace
WHERE t.tgrelid IN (
    'gamedev.client'::regclass,
    'gamedev.review'::regclass,
    'gamedev.purchase_item'::regclass
)
  AND NOT t.tgisinternal
ORDER BY table_name, trigger_name;
-----------------------------------------------------------------------
SELECT pg_get_serial_sequence('gamedev.asset', 'id') AS asset_sequence;
-----------------------------------------------------------------------
SELECT conrelid::regclass AS source_table,
       confrelid::regclass AS target_table,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE contype = 'f'
  AND connamespace = 'gamedev'::regnamespace
ORDER BY conrelid::regclass::text, conname;
-----------------------------------------------------------------------
SELECT 'action_log' AS table_name, COUNT(*) AS row_count FROM gamedev.action_log
UNION ALL SELECT 'asset', COUNT(*) FROM gamedev.asset
UNION ALL SELECT 'asset_type', COUNT(*) FROM gamedev.asset_type
UNION ALL SELECT 'bug_report', COUNT(*) FROM gamedev.bug_report
UNION ALL SELECT 'build_version', COUNT(*) FROM gamedev.build_version
UNION ALL SELECT 'client', COUNT(*) FROM gamedev.client
UNION ALL SELECT 'client_audit_log', COUNT(*) FROM gamedev.client_audit_log
UNION ALL SELECT 'digital_store', COUNT(*) FROM gamedev.digital_store
UNION ALL SELECT 'employee', COUNT(*) FROM gamedev.employee
UNION ALL SELECT 'game_project', COUNT(*) FROM gamedev.game_project
UNION ALL SELECT 'game_sales_stats', COUNT(*) FROM gamedev.game_sales_stats
UNION ALL SELECT 'patch', COUNT(*) FROM gamedev.patch
UNION ALL SELECT 'purchase', COUNT(*) FROM gamedev.purchase
UNION ALL SELECT 'purchase_item', COUNT(*) FROM gamedev.purchase_item
UNION ALL SELECT 'review', COUNT(*) FROM gamedev.review
UNION ALL SELECT 'role', COUNT(*) FROM gamedev.role
UNION ALL SELECT 'task', COUNT(*) FROM gamedev.task
UNION ALL SELECT 'task_status', COUNT(*) FROM gamedev.task_status
UNION ALL SELECT 'user_logs', COUNT(*) FROM gamedev.user_logs
ORDER BY table_name;
-----------------------------------------------------------------------
SELECT * FROM gamedev.banned_clients ORDER BY id;
SELECT * FROM gamedev.project_analytics_summary ORDER BY project_name;
-----------------------------------------------------------------------
CREATE ROLE gamedev_read   NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;
CREATE ROLE gamedev_write  NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;
CREATE ROLE gamedev_report NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;

CREATE ROLE gamedev_reader
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD 'Rbd2026_Reader!42';

CREATE ROLE gamedev_operator
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD 'Rbd2026_Operator!42';

CREATE ROLE gamedev_analyst
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD 'Rbd2026_Analyst!42';

GRANT gamedev_read TO gamedev_reader;
GRANT gamedev_read TO gamedev_write;
GRANT gamedev_write TO gamedev_operator;
GRANT gamedev_report TO gamedev_analyst;

ALTER ROLE gamedev_reader   IN DATABASE gamedev_access SET search_path = gamedev, public;
ALTER ROLE gamedev_operator IN DATABASE gamedev_access SET search_path = gamedev, public;
ALTER ROLE gamedev_analyst  IN DATABASE gamedev_access SET search_path = gamedev, public;
-----------------------------------------------------------------------
SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit
FROM pg_roles
WHERE rolname IN (
    'gamedev_owner', 'gamedev_read', 'gamedev_write', 'gamedev_report',
    'gamedev_reader', 'gamedev_operator', 'gamedev_analyst'
)
ORDER BY rolname;
-----------------------------------------------------------------------
SELECT parent.rolname AS group_role,
       child.rolname AS member_role
FROM pg_auth_members AS m
JOIN pg_roles AS parent ON parent.oid = m.roleid
JOIN pg_roles AS child ON child.oid = m.member
WHERE parent.rolname IN ('gamedev_read', 'gamedev_write', 'gamedev_report')
ORDER BY group_role, member_role;
-----------------------------------------------------------------------
REVOKE ALL PRIVILEGES ON DATABASE gamedev_access FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA public FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA gamedev FROM PUBLIC;
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA gamedev FROM PUBLIC;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA gamedev FROM PUBLIC;

GRANT CONNECT ON DATABASE gamedev_access TO gamedev_read, gamedev_report;
GRANT USAGE ON SCHEMA gamedev TO gamedev_read, gamedev_report;

GRANT SELECT ON TABLE
    gamedev.asset, gamedev.asset_type, gamedev.build_version, gamedev.client,
    gamedev.digital_store, gamedev.game_project, gamedev.purchase, gamedev.review
TO gamedev_read;

GRANT INSERT, UPDATE ON TABLE gamedev.asset TO gamedev_write;
GRANT USAGE ON SEQUENCE gamedev.asset_id_seq TO gamedev_write;

GRANT SELECT ON TABLE gamedev.project_analytics_summary TO gamedev_report;
-----------------------------------------------------------------------
SELECT c.relname AS view_name,
       pg_get_userbyid(c.relowner) AS owner,
       c.reloptions AS options
FROM pg_class AS c
WHERE c.oid = 'gamedev.project_analytics_summary'::regclass;
-----------------------------------------------------------------------
SELECT grantee, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'gamedev'
  AND grantee IN ('gamedev_read', 'gamedev_write', 'gamedev_report')
ORDER BY grantee, table_name, privilege_type;
-----------------------------------------------------------------------
SELECT u AS user_name,
       has_database_privilege(u, 'gamedev_access', 'CONNECT') AS can_connect,
       has_schema_privilege(u, 'gamedev', 'USAGE') AS schema_use,
       has_table_privilege(u, 'gamedev.asset', 'SELECT') AS asset_read,
       has_table_privilege(u, 'gamedev.asset', 'UPDATE') AS asset_update,
       has_table_privilege(u, 'gamedev.project_analytics_summary', 'SELECT') AS report_read
FROM unnest(ARRAY['gamedev_reader', 'gamedev_operator', 'gamedev_analyst']) AS users(u);
-----------------------------------------------------------------------
SELECT has_sequence_privilege(
    'gamedev_operator', 'gamedev.asset_id_seq', 'USAGE'
) AS can_generate_asset_id;
-----------------------------------------------------------------------
SELECT current_database() AS database_name,
       session_user AS login_user,
       current_user AS active_role;
-----------------------------------------------------------------------
SELECT id, file_path, version, weight
FROM gamedev.asset
ORDER BY id
LIMIT 15;
-----------------------------------------------------------------------
BEGIN;
INSERT INTO gamedev.asset (file_path, version, weight, asset_type_id, game_project_id)
VALUES ('/assets/test/operator_probe.fbx', 'v1.0', 12.50, 1, 1)
RETURNING id, file_path, weight;
ROLLBACK;

SELECT count(*) AS test_rows
FROM gamedev.asset
WHERE file_path = '/assets/test/operator_probe.fbx';
-----------------------------------------------------------------------
BEGIN;
UPDATE gamedev.asset
SET weight = weight + 1
WHERE id = 1
RETURNING id, file_path, weight;
ROLLBACK;

SELECT id, file_path, weight FROM gamedev.asset WHERE id = 1;
-----------------------------------------------------------------------
BEGIN;
CREATE TABLE gamedev.operator_test (id integer);
ROLLBACK;
-----------------------------------------------------------------------
SELECT * FROM gamedev.project_analytics_summary ORDER BY project_name;
-----------------------------------------------------------------------
SELECT * FROM gamedev.project_analytics_summary ORDER BY project_name;
-----------------------------------------------------------------------
REVOKE UPDATE ON TABLE gamedev.asset FROM gamedev_write;
SELECT has_table_privilege('gamedev_operator', 'gamedev.asset', 'UPDATE') AS can_update;
-----------------------------------------------------------------------
BEGIN;
UPDATE gamedev.asset SET weight = weight + 1 WHERE id = 1;
-----------------------------------------------------------------------
GRANT UPDATE ON TABLE gamedev.asset TO gamedev_write;
-----------------------------------------------------------------------
REVOKE gamedev_read FROM gamedev_reader;

SELECT pg_has_role('gamedev_reader', 'gamedev_read', 'MEMBER') AS is_member,
       has_database_privilege('gamedev_reader', 'gamedev_access', 'CONNECT') AS can_connect;
-----------------------------------------------------------------------
GRANT gamedev_read TO gamedev_reader;
-----------------------------------------------------------------------
SELECT current_user AS user_name, count(*) AS assets_count
FROM gamedev.asset;
-----------------------------------------------------------------------
SELECT note_text FROM gamedev.audit_note;
-----------------------------------------------------------------------
ALTER DEFAULT PRIVILEGES FOR ROLE gamedev_owner
    IN SCHEMA gamedev
    GRANT SELECT ON TABLES TO gamedev_read;

CREATE TABLE gamedev.audit_note (
    note_text text NOT NULL
);

INSERT INTO gamedev.audit_note (note_text)
VALUES ('Проверка прав на новую таблицу');

SELECT has_table_privilege('gamedev_reader', 'gamedev.audit_note', 'SELECT') AS can_read_new_table;
-----------------------------------------------------------------------
SELECT extract(year FROM action_date)::integer AS action_year,
       count(*) AS logs_count
FROM gamedev.action_log
GROUP BY action_year
ORDER BY action_year;
-----------------------------------------------------------------------
SELECT extract(year FROM action_date)::integer AS action_year,
       count(*) AS logs_count
FROM gamedev.action_log
GROUP BY action_year
ORDER BY action_year;
-----------------------------------------------------------------------
CREATE TABLE gamedev.action_log_by_year (
    id integer NOT NULL,
    action_date timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    action_type varchar(50) NOT NULL,
    details text,
    employee_id integer NOT NULL REFERENCES gamedev.employee (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    ip_address inet,
    PRIMARY KEY (id, action_date)
) PARTITION BY RANGE (action_date);

CREATE TABLE gamedev.action_log_2024
    PARTITION OF gamedev.action_log_by_year
    FOR VALUES FROM ('2024-01-01 00:00:00+03') TO ('2025-01-01 00:00:00+03');

CREATE TABLE gamedev.action_log_2025
    PARTITION OF gamedev.action_log_by_year
    FOR VALUES FROM ('2025-01-01 00:00:00+03') TO ('2026-01-01 00:00:00+03');

CREATE TABLE gamedev.action_log_2026
    PARTITION OF gamedev.action_log_by_year
    FOR VALUES FROM ('2026-01-01 00:00:00+03') TO ('2027-01-01 00:00:00+03');
-----------------------------------------------------------------------
SELECT c.relname AS partition_name,
       pg_get_expr(c.relpartbound, c.oid) AS bounds
FROM pg_inherits AS i
JOIN pg_class AS c ON c.oid = i.inhrelid
WHERE i.inhparent = 'gamedev.action_log_by_year'::regclass
ORDER BY c.relname;
-----------------------------------------------------------------------
INSERT INTO gamedev.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
SELECT id, action_date, action_type, details, employee_id, ip_address
FROM gamedev.action_log;

SELECT tableoid::regclass AS partition_name,
       count(*) AS logs_count,
       min(action_date) AS first_date,
       max(action_date) AS last_date
FROM gamedev.action_log_by_year
GROUP BY tableoid
ORDER BY tableoid::regclass::text;
-----------------------------------------------------------------------
SELECT id, action_date, action_type, details, employee_id, ip_address
FROM gamedev.action_log
EXCEPT ALL
SELECT id, action_date, action_type, details, employee_id, ip_address
FROM gamedev.action_log_by_year;

SELECT id, action_date, action_type, details, employee_id, ip_address
FROM gamedev.action_log_by_year
EXCEPT ALL
SELECT id, action_date, action_type, details, employee_id, ip_address
FROM gamedev.action_log;
-----------------------------------------------------------------------
ANALYZE gamedev.action_log_by_year;
SET enable_partition_pruning = on;
SHOW enable_partition_pruning;
-----------------------------------------------------------------------
EXPLAIN (COSTS OFF)
SELECT * FROM gamedev.action_log_by_year
WHERE action_date >= TIMESTAMPTZ '2025-01-01 00:00:00+03'
  AND action_date <  TIMESTAMPTZ '2026-01-01 00:00:00+03';
  -----------------------------------------------------------------------
  EXPLAIN (COSTS OFF)
SELECT * FROM gamedev.action_log_by_year;
-----------------------------------------------------------------------
BEGIN;
INSERT INTO gamedev.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
VALUES (900001, TIMESTAMPTZ '2027-02-01 12:00:00+03', 'TEST_PARTITION', 'Проверка новой секции 2027', 1, '192.168.100.200');
ROLLBACK;
-----------------------------------------------------------------------
CREATE TABLE gamedev.action_log_2027
    PARTITION OF gamedev.action_log_by_year
    FOR VALUES FROM ('2027-01-01 00:00:00+03') TO ('2028-01-01 00:00:00+03');

BEGIN;
INSERT INTO gamedev.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
VALUES (900001, TIMESTAMPTZ '2027-02-01 12:00:00+03', 'TEST_PARTITION', 'Проверка новой секции 2027', 1, '192.168.100.200')
RETURNING tableoid::regclass AS partition_name, id, action_type, action_date;
ROLLBACK;