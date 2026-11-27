SELECT version();
------------------------------------------------------------------------------------------
SELECT current_database(), session_user, current_user;
------------------------------------------------------------------------------------------
SELECT * FROM public.center_analytics_summary ORDER BY center_name;
------------------------------------------------------------------------------------------
SELECT * FROM public.blacklisted_clients ORDER BY id;
------------------------------------------------------------------------------------------
SELECT 'action_log' AS table_name, COUNT(*) AS row_count FROM public.action_log
UNION ALL SELECT 'car', COUNT(*) FROM public.car
UNION ALL SELECT 'car_brand', COUNT(*) FROM public.car_brand
UNION ALL SELECT 'center_revenue_stats', COUNT(*) FROM public.center_revenue_stats
UNION ALL SELECT 'client', COUNT(*) FROM public.client
UNION ALL SELECT 'client_app_logs', COUNT(*) FROM public.client_app_logs
UNION ALL SELECT 'client_audit_log', COUNT(*) FROM public.client_audit_log
UNION ALL SELECT 'employee', COUNT(*) FROM public.employee
UNION ALL SELECT 'order_service', COUNT(*) FROM public.order_service
UNION ALL SELECT 'order_status', COUNT(*) FROM public.order_status
UNION ALL SELECT 'payment', COUNT(*) FROM public.payment
UNION ALL SELECT 'payment_method', COUNT(*) FROM public.payment_method
UNION ALL SELECT 'position', COUNT(*) FROM public.position
UNION ALL SELECT 'repair_order', COUNT(*) FROM public.repair_order
UNION ALL SELECT 'review', COUNT(*) FROM public.review
UNION ALL SELECT 'service', COUNT(*) FROM public.service
UNION ALL SELECT 'service_category', COUNT(*) FROM public.service_category
UNION ALL SELECT 'service_center', COUNT(*) FROM public.service_center
UNION ALL SELECT 'spare_part', COUNT(*) FROM public.spare_part
ORDER BY table_name;
------------------------------------------------------------------------------------------
-- Терминал:
-- pg_dump -Fc -f "/tmp/autoservice_build/db_dump/autoservice_practice.dump" -w   (PGHOST/PGPORT/PGUSER/PGDATABASE заданы переменными окружения)
------------------------------------------------------------------------------------------
CREATE ROLE autoservice_owner
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    PASSWORD 'Avto2026_Owner!42';

CREATE DATABASE autoservice_access OWNER autoservice_owner;

SELECT datname AS database_name,
       pg_get_userbyid(datdba) AS owner
FROM pg_database
WHERE datname = 'autoservice_access';
------------------------------------------------------------------------------------------
SELECT current_database() AS database_name,
       session_user AS login_user,
       current_user AS active_role;
------------------------------------------------------------------------------------------
-- Терминал:
-- pg_restore -d "$PGDATABASE" --no-owner --no-acl --exit-on-error "/tmp/autoservice_build/db_dump/autoservice_practice.dump" -w
------------------------------------------------------------------------------------------
SELECT 'action_log' AS table_name, COUNT(*) AS row_count FROM public.action_log
UNION ALL SELECT 'car', COUNT(*) FROM public.car
UNION ALL SELECT 'car_brand', COUNT(*) FROM public.car_brand
UNION ALL SELECT 'center_revenue_stats', COUNT(*) FROM public.center_revenue_stats
UNION ALL SELECT 'client', COUNT(*) FROM public.client
UNION ALL SELECT 'client_app_logs', COUNT(*) FROM public.client_app_logs
UNION ALL SELECT 'client_audit_log', COUNT(*) FROM public.client_audit_log
UNION ALL SELECT 'employee', COUNT(*) FROM public.employee
UNION ALL SELECT 'order_service', COUNT(*) FROM public.order_service
UNION ALL SELECT 'order_status', COUNT(*) FROM public.order_status
UNION ALL SELECT 'payment', COUNT(*) FROM public.payment
UNION ALL SELECT 'payment_method', COUNT(*) FROM public.payment_method
UNION ALL SELECT 'position', COUNT(*) FROM public.position
UNION ALL SELECT 'repair_order', COUNT(*) FROM public.repair_order
UNION ALL SELECT 'review', COUNT(*) FROM public.review
UNION ALL SELECT 'service', COUNT(*) FROM public.service
UNION ALL SELECT 'service_category', COUNT(*) FROM public.service_category
UNION ALL SELECT 'service_center', COUNT(*) FROM public.service_center
UNION ALL SELECT 'spare_part', COUNT(*) FROM public.spare_part
ORDER BY table_name;
------------------------------------------------------------------------------------------
SELECT * FROM public.blacklisted_clients ORDER BY id;
------------------------------------------------------------------------------------------
CREATE SCHEMA autoservice AUTHORIZATION autoservice_owner;

ALTER TYPE public.full_name_type SET SCHEMA autoservice;

ALTER TABLE public.action_log SET SCHEMA autoservice;
ALTER TABLE public.car SET SCHEMA autoservice;
ALTER TABLE public.car_brand SET SCHEMA autoservice;
ALTER TABLE public.center_revenue_stats SET SCHEMA autoservice;
ALTER TABLE public.client SET SCHEMA autoservice;
ALTER TABLE public.client_app_logs SET SCHEMA autoservice;
ALTER TABLE public.client_audit_log SET SCHEMA autoservice;
ALTER TABLE public.employee SET SCHEMA autoservice;
ALTER TABLE public.order_service SET SCHEMA autoservice;
ALTER TABLE public.order_status SET SCHEMA autoservice;
ALTER TABLE public.payment SET SCHEMA autoservice;
ALTER TABLE public.payment_method SET SCHEMA autoservice;
ALTER TABLE public.position SET SCHEMA autoservice;
ALTER TABLE public.repair_order SET SCHEMA autoservice;
ALTER TABLE public.review SET SCHEMA autoservice;
ALTER TABLE public.service SET SCHEMA autoservice;
ALTER TABLE public.service_category SET SCHEMA autoservice;
ALTER TABLE public.service_center SET SCHEMA autoservice;
ALTER TABLE public.spare_part SET SCHEMA autoservice;

ALTER VIEW public.blacklisted_clients SET SCHEMA autoservice;
ALTER VIEW public.center_analytics_summary SET SCHEMA autoservice;
ALTER MATERIALIZED VIEW public.client_analytics SET SCHEMA autoservice;

ALTER FUNCTION public.get_center_revenue(integer) SET SCHEMA autoservice;
ALTER FUNCTION autoservice.get_center_revenue(integer) SET search_path = autoservice, pg_temp;
ALTER FUNCTION public.get_client_details(integer) SET SCHEMA autoservice;
ALTER FUNCTION autoservice.get_client_details(integer) SET search_path = autoservice, pg_temp;
ALTER FUNCTION public.get_car_service_history(integer) SET SCHEMA autoservice;
ALTER FUNCTION autoservice.get_car_service_history(integer) SET search_path = autoservice, pg_temp;
ALTER FUNCTION public.log_client_blacklist_status() SET SCHEMA autoservice;
ALTER FUNCTION autoservice.log_client_blacklist_status() SET search_path = autoservice, pg_temp;
ALTER FUNCTION public.validate_review_insertion() SET SCHEMA autoservice;
ALTER FUNCTION autoservice.validate_review_insertion() SET search_path = autoservice, pg_temp;
ALTER FUNCTION public.update_center_revenue_stats() SET SCHEMA autoservice;
ALTER FUNCTION autoservice.update_center_revenue_stats() SET search_path = autoservice, pg_temp;
ALTER PROCEDURE public.register_repair_order(integer, integer, integer, integer) SET SCHEMA autoservice;
ALTER PROCEDURE autoservice.register_repair_order(integer, integer, integer, integer) SET search_path = autoservice, pg_temp;

ALTER ROLE autoservice_owner IN DATABASE autoservice_access SET search_path = autoservice, public;
SET search_path = autoservice, public;
------------------------------------------------------------------------------------------
SHOW search_path;
------------------------------------------------------------------------------------------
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
WHERE n.nspname = 'autoservice'
  AND c.relkind IN ('r', 'v', 'm', 'S')
ORDER BY object_type, object_name;
------------------------------------------------------------------------------------------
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
    'autoservice.client'::regclass,
    'autoservice.review'::regclass,
    'autoservice.payment'::regclass
)
  AND NOT t.tgisinternal
ORDER BY table_name, trigger_name;
------------------------------------------------------------------------------------------
SELECT pg_get_serial_sequence('autoservice.spare_part', 'id') AS spare_part_sequence;
------------------------------------------------------------------------------------------
SELECT conrelid::regclass AS source_table,
       confrelid::regclass AS target_table,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE contype = 'f'
  AND connamespace = 'autoservice'::regnamespace
ORDER BY conrelid::regclass::text, conname;
------------------------------------------------------------------------------------------
SELECT 'action_log' AS table_name, COUNT(*) AS row_count FROM autoservice.action_log
UNION ALL SELECT 'car', COUNT(*) FROM autoservice.car
UNION ALL SELECT 'car_brand', COUNT(*) FROM autoservice.car_brand
UNION ALL SELECT 'center_revenue_stats', COUNT(*) FROM autoservice.center_revenue_stats
UNION ALL SELECT 'client', COUNT(*) FROM autoservice.client
UNION ALL SELECT 'client_app_logs', COUNT(*) FROM autoservice.client_app_logs
UNION ALL SELECT 'client_audit_log', COUNT(*) FROM autoservice.client_audit_log
UNION ALL SELECT 'employee', COUNT(*) FROM autoservice.employee
UNION ALL SELECT 'order_service', COUNT(*) FROM autoservice.order_service
UNION ALL SELECT 'order_status', COUNT(*) FROM autoservice.order_status
UNION ALL SELECT 'payment', COUNT(*) FROM autoservice.payment
UNION ALL SELECT 'payment_method', COUNT(*) FROM autoservice.payment_method
UNION ALL SELECT 'position', COUNT(*) FROM autoservice.position
UNION ALL SELECT 'repair_order', COUNT(*) FROM autoservice.repair_order
UNION ALL SELECT 'review', COUNT(*) FROM autoservice.review
UNION ALL SELECT 'service', COUNT(*) FROM autoservice.service
UNION ALL SELECT 'service_category', COUNT(*) FROM autoservice.service_category
UNION ALL SELECT 'service_center', COUNT(*) FROM autoservice.service_center
UNION ALL SELECT 'spare_part', COUNT(*) FROM autoservice.spare_part
ORDER BY table_name;
------------------------------------------------------------------------------------------
SELECT * FROM autoservice.center_analytics_summary ORDER BY center_name;
SELECT autoservice.get_center_revenue(1) AS center_1_revenue;
------------------------------------------------------------------------------------------
CREATE ROLE autoservice_read   NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;
CREATE ROLE autoservice_write  NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;
CREATE ROLE autoservice_report NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;

CREATE ROLE autoservice_reader
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD 'Avto2026_Reader!42';

CREATE ROLE autoservice_operator
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD 'Avto2026_Operator!42';

CREATE ROLE autoservice_analyst
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD 'Avto2026_Analyst!42';

GRANT autoservice_read TO autoservice_reader;
GRANT autoservice_read TO autoservice_write;
GRANT autoservice_write TO autoservice_operator;
GRANT autoservice_report TO autoservice_analyst;

ALTER ROLE autoservice_reader   IN DATABASE autoservice_access SET search_path = autoservice, public;
ALTER ROLE autoservice_operator IN DATABASE autoservice_access SET search_path = autoservice, public;
ALTER ROLE autoservice_analyst  IN DATABASE autoservice_access SET search_path = autoservice, public;
------------------------------------------------------------------------------------------
SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit
FROM pg_roles
WHERE rolname LIKE 'autoservice%'
ORDER BY rolname;
------------------------------------------------------------------------------------------
SELECT parent.rolname AS group_role,
       child.rolname AS member_role
FROM pg_auth_members AS m
JOIN pg_roles AS parent ON parent.oid = m.roleid
JOIN pg_roles AS child ON child.oid = m.member
WHERE parent.rolname IN ('autoservice_read', 'autoservice_write', 'autoservice_report')
ORDER BY group_role, member_role;
------------------------------------------------------------------------------------------
REVOKE ALL PRIVILEGES ON DATABASE autoservice_access FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA public FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA autoservice FROM PUBLIC;
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA autoservice FROM PUBLIC;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA autoservice FROM PUBLIC;

GRANT CONNECT ON DATABASE autoservice_access TO autoservice_read, autoservice_report;
GRANT USAGE ON SCHEMA autoservice TO autoservice_read, autoservice_report;

GRANT SELECT ON TABLE
    autoservice.service_center, autoservice.service, autoservice.service_category, autoservice.car_brand,
    autoservice.car, autoservice.client, autoservice.repair_order, autoservice.spare_part
TO autoservice_read;

GRANT INSERT, UPDATE ON TABLE autoservice.spare_part TO autoservice_write;
GRANT USAGE ON SEQUENCE autoservice.spare_part_id_seq TO autoservice_write;

GRANT SELECT ON TABLE autoservice.center_analytics_summary TO autoservice_report;
------------------------------------------------------------------------------------------
SELECT grantee, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'autoservice'
  AND grantee IN ('autoservice_read', 'autoservice_write', 'autoservice_report')
ORDER BY grantee, table_name, privilege_type;
------------------------------------------------------------------------------------------
SELECT u AS user_name,
       has_database_privilege(u, 'autoservice_access', 'CONNECT') AS can_connect,
       has_schema_privilege(u, 'autoservice', 'USAGE') AS schema_use,
       has_table_privilege(u, 'autoservice.spare_part', 'SELECT') AS part_read,
       has_table_privilege(u, 'autoservice.spare_part', 'UPDATE') AS part_update,
       has_table_privilege(u, 'autoservice.review', 'SELECT') AS review_read,
       has_table_privilege(u, 'autoservice.center_analytics_summary', 'SELECT') AS report_read
FROM unnest(ARRAY['autoservice_reader', 'autoservice_operator', 'autoservice_analyst']) AS users(u);
------------------------------------------------------------------------------------------
SELECT has_sequence_privilege(
    'autoservice_operator', 'autoservice.spare_part_id_seq', 'USAGE'
) AS can_generate_part_id;
------------------------------------------------------------------------------------------
SELECT current_database() AS database_name,
       session_user AS login_user,
       current_user AS active_role;
------------------------------------------------------------------------------------------
SELECT id, article, name, price, quantity
FROM spare_part
ORDER BY id
LIMIT 10;
------------------------------------------------------------------------------------------
BEGIN;
INSERT INTO spare_part (article, name, manufacturer, weight_kg, price, quantity, center_id)
VALUES ('TEST-0001', 'Тестовая позиция оператора', 'Bosch', 1.20, 990.00, 5, 1)
RETURNING id, article, price;
ROLLBACK;
------------------------------------------------------------------------------------------
BEGIN;
UPDATE spare_part
SET quantity = quantity + 10
WHERE id = 1
RETURNING id, article, quantity;
ROLLBACK;
------------------------------------------------------------------------------------------
SELECT * FROM review LIMIT 5;
------------------------------------------------------------------------------------------
CREATE TABLE autoservice.operator_test (id integer);
------------------------------------------------------------------------------------------
SELECT * FROM center_analytics_summary ORDER BY average_rating DESC;
------------------------------------------------------------------------------------------
SELECT id, rating, text FROM review LIMIT 5;
------------------------------------------------------------------------------------------
REVOKE UPDATE ON TABLE autoservice.spare_part FROM autoservice_write;
SELECT has_table_privilege('autoservice_operator', 'autoservice.spare_part', 'UPDATE') AS can_update;
------------------------------------------------------------------------------------------
UPDATE spare_part SET quantity = quantity + 1 WHERE id = 1;
------------------------------------------------------------------------------------------
GRANT UPDATE ON TABLE autoservice.spare_part TO autoservice_write;
SELECT has_table_privilege('autoservice_operator', 'autoservice.spare_part', 'UPDATE') AS can_update;
------------------------------------------------------------------------------------------
REVOKE autoservice_read FROM autoservice_reader;

SELECT pg_has_role('autoservice_reader', 'autoservice_read', 'MEMBER') AS is_member,
       has_database_privilege('autoservice_reader', 'autoservice_access', 'CONNECT') AS can_connect;
------------------------------------------------------------------------------------------
SELECT 1;
------------------------------------------------------------------------------------------
GRANT autoservice_read TO autoservice_reader;
------------------------------------------------------------------------------------------
SELECT current_user AS user_name, count(*) AS parts_count
FROM spare_part;
------------------------------------------------------------------------------------------
ALTER DEFAULT PRIVILEGES FOR ROLE autoservice_owner
    IN SCHEMA autoservice
    GRANT SELECT ON TABLES TO autoservice_read;

CREATE TABLE autoservice.audit_note (
    note_text text NOT NULL
);

INSERT INTO autoservice.audit_note (note_text)
VALUES ('Проверка прав на новую таблицу');

SELECT has_table_privilege('autoservice_reader', 'autoservice.audit_note', 'SELECT') AS can_read_new_table;
------------------------------------------------------------------------------------------
SELECT note_text FROM audit_note;
------------------------------------------------------------------------------------------
SELECT extract(year FROM action_date)::integer AS action_year,
       count(*) AS logs_count
FROM action_log
GROUP BY action_year
ORDER BY action_year;
------------------------------------------------------------------------------------------
CREATE TABLE autoservice.action_log_by_year (
    id integer NOT NULL,
    action_date timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    action_type varchar(50) NOT NULL,
    details text,
    employee_id integer NOT NULL REFERENCES autoservice.employee (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    ip_address inet,
    PRIMARY KEY (id, action_date)
) PARTITION BY RANGE (action_date);

CREATE TABLE autoservice.action_log_2024
    PARTITION OF autoservice.action_log_by_year
    FOR VALUES FROM ('2024-01-01 00:00:00+03') TO ('2025-01-01 00:00:00+03');

CREATE TABLE autoservice.action_log_2025
    PARTITION OF autoservice.action_log_by_year
    FOR VALUES FROM ('2025-01-01 00:00:00+03') TO ('2026-01-01 00:00:00+03');

CREATE TABLE autoservice.action_log_2026
    PARTITION OF autoservice.action_log_by_year
    FOR VALUES FROM ('2026-01-01 00:00:00+03') TO ('2027-01-01 00:00:00+03');
------------------------------------------------------------------------------------------
SELECT c.relname AS partition_name,
       pg_get_expr(c.relpartbound, c.oid) AS bounds
FROM pg_inherits AS i
JOIN pg_class AS c ON c.oid = i.inhrelid
WHERE i.inhparent = 'autoservice.action_log_by_year'::regclass
ORDER BY c.relname;
------------------------------------------------------------------------------------------
INSERT INTO autoservice.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
SELECT id, action_date, action_type, details, employee_id, ip_address
FROM autoservice.action_log;

SELECT tableoid::regclass AS partition_name,
       count(*) AS logs_count,
       min(action_date) AS first_date,
       max(action_date) AS last_date
FROM autoservice.action_log_by_year
GROUP BY tableoid
ORDER BY tableoid::regclass::text;
------------------------------------------------------------------------------------------
SELECT count(*) AS missing_rows FROM (
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM autoservice.action_log
    EXCEPT ALL
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM autoservice.action_log_by_year
) AS diff_1;

SELECT count(*) AS extra_rows FROM (
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM autoservice.action_log_by_year
    EXCEPT ALL
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM autoservice.action_log
) AS diff_2;
------------------------------------------------------------------------------------------
ANALYZE autoservice.action_log_by_year;
SET enable_partition_pruning = on;
SHOW enable_partition_pruning;
------------------------------------------------------------------------------------------
EXPLAIN (COSTS OFF)
SELECT * FROM autoservice.action_log_by_year
WHERE action_date >= TIMESTAMPTZ '2025-01-01 00:00:00+03'
  AND action_date <  TIMESTAMPTZ '2026-01-01 00:00:00+03';
------------------------------------------------------------------------------------------
EXPLAIN (COSTS OFF)
SELECT * FROM autoservice.action_log_by_year;
------------------------------------------------------------------------------------------
BEGIN;
INSERT INTO autoservice.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
VALUES (900001, TIMESTAMPTZ '2027-02-01 12:00:00+03', 'TEST_PARTITION', 'Проверка новой секции 2027', 1, '10.10.100.200');
ROLLBACK;
------------------------------------------------------------------------------------------
CREATE TABLE autoservice.action_log_2027
    PARTITION OF autoservice.action_log_by_year
    FOR VALUES FROM ('2027-01-01 00:00:00+03') TO ('2028-01-01 00:00:00+03');

BEGIN;
INSERT INTO autoservice.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
VALUES (900001, TIMESTAMPTZ '2027-02-01 12:00:00+03', 'TEST_PARTITION', 'Проверка новой секции 2027', 1, '10.10.100.200')
RETURNING tableoid::regclass AS partition_name, id, action_type, action_date;
ROLLBACK;
------------------------------------------------------------------------------------------
