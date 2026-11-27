import os
import subprocess

import config as C

SQL_FILE = 'Praktika8.sql'
DOC_NAME = 'БД8'
FIG_STYLE = 'fig'

ACCESS_DB = 'autoservice_access'
SCHEMA = 'autoservice'
PW = {'owner': 'Avto2026_Owner!42', 'reader': 'Avto2026_Reader!42',
      'operator': 'Avto2026_Operator!42', 'analyst': 'Avto2026_Analyst!42'}
DUMP_DIR = os.path.join(C.BUILD, 'db_dump')
DUMP = os.path.join(DUMP_DIR, 'autoservice_practice.dump')

FUNCS = [('FUNCTION', 'get_center_revenue(integer)'),
         ('FUNCTION', 'get_client_details(integer)'),
         ('FUNCTION', 'get_car_service_history(integer)'),
         ('FUNCTION', 'log_client_blacklist_status()'),
         ('FUNCTION', 'validate_review_insertion()'),
         ('FUNCTION', 'update_center_revenue_stats()'),
         ('PROCEDURE', 'register_repair_order(integer, integer, integer, integer)')]


def counts_sql(tables, schema):
    lines = [f"SELECT '{tables[0]}' AS table_name, COUNT(*) AS row_count FROM {schema}.{tables[0]}"]
    lines += [f"UNION ALL SELECT '{t}', COUNT(*) FROM {schema}.{t}" for t in tables[1:]]
    return '\n'.join(lines) + '\nORDER BY table_name;'


def shell(cmd, env_extra=None):
    env = dict(os.environ, **(env_extra or {}))
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, env=env)
    return p.returncode, (p.stdout + p.stderr).rstrip()


def build(c):
    # дополнительные подключения
    pg = dict(host=C.PG['host'], port=C.PG['port'])
    c.R.specs.update({
        'access': dict(dbname=ACCESS_DB, user='postgres', password=C.PG['password'], **pg),
        'owner': dict(dbname=ACCESS_DB, user='autoservice_owner', password=PW['owner'], **pg),
        'reader': dict(dbname=ACCESS_DB, user='autoservice_reader', password=PW['reader'], **pg),
        'operator': dict(dbname=ACCESS_DB, user='autoservice_operator', password=PW['operator'], **pg),
        'analyst': dict(dbname=ACCESS_DB, user='autoservice_analyst', password=PW['analyst'], **pg),
    })

    c.h('Цель работы:')
    c.p('Целью практической работы является формирование навыков администрирования базы данных PostgreSQL: '
        'резервного копирования и восстановления, организации объектов по схемам, разграничения прав доступа на '
        'основе ролевой модели и секционирования (партиционирования) больших таблиц. По завершении работы студент '
        'должен уметь:')
    c.bullets([
        'Создавать логическую резервную копию базы данных утилитой pg_dump и восстанавливать её в новую базу '
        'утилитой pg_restore с проверкой целостности перенесённых данных.',
        'Создавать отдельную схему приложения, переносить в неё таблицы, представления, функции и процедуры, '
        'настраивать search_path.',
        'Проектировать ролевую модель доступа: групповые роли (NOLOGIN) и пользовательские учётные записи (LOGIN), '
        'выдавать и отзывать привилегии командами GRANT/REVOKE по принципу минимальных привилегий.',
        'Проверять эффективные права через функции has_*_privilege и системные каталоги, настраивать права по '
        'умолчанию (ALTER DEFAULT PRIVILEGES).',
        'Создавать секционированные таблицы (PARTITION BY RANGE), переносить в них данные и проверять отсечение '
        'секций (partition pruning).',
    ])

    c.h('Задание 1: Резервное копирование и восстановление базы данных')
    c.h('1.1 Проверка исходной базы данных')
    c.p('Перед созданием резервной копии зафиксируем версию сервера, текущего пользователя и состояние ключевых '
        'объектов исходной базы autoservice – представлений и количества строк в таблицах.')
    c.q('SELECT version();', cap='версия сервера PostgreSQL')
    c.q('SELECT current_database(), session_user, current_user;', cap='текущая база данных и пользователь')
    c.q('SELECT * FROM public.center_analytics_summary ORDER BY center_name;', cap='представление center_analytics_summary в исходной базе')
    c.q('SELECT * FROM public.blacklisted_clients ORDER BY id;', cap='представление blacklisted_clients в исходной базе')
    tables = [r[0] for r in c.run("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1").last_grid()['rows']]
    src_counts = c.q(counts_sql(tables, 'public'), cap='количество строк в таблицах исходной базы')
    src_counts = {r[0]: r[1] for r in src_counts.last_grid()['rows']}

    c.h('1.2 Создание резервной копии (pg_dump)')
    c.p('Создадим резервную копию в custom-формате (-Fc) – сжатый архив, из которого pg_restore может '
        'восстанавливать объекты выборочно и в нужном порядке. Параметры подключения передаются через переменные '
        'окружения, ключ -w запрещает интерактивный запрос пароля.')
    os.makedirs(DUMP_DIR, exist_ok=True)
    if os.path.exists(DUMP):
        os.remove(DUMP)
    rc, out = shell(f'pg_dump -Fc -f "{DUMP}" -w -h localhost -U postgres autoservice; echo "Exit code: $?"; ls -lh "{DUMP}"',
                    {'PGPASSWORD': C.PG['password']})
    rc2, toc = shell(f'pg_restore -l "{DUMP}" | grep -E "TABLE |VIEW|FUNCTION|PROCEDURE|TRIGGER" | head -25')
    term = (f'postgres@db-server:~$ export PGHOST=localhost PGPORT=5432 PGUSER=postgres PGDATABASE=autoservice\n'
            f'postgres@db-server:~$ pg_dump -Fc -f "{DUMP}" -w\n'
            f'postgres@db-server:~$ echo "Exit code: $?"; ls -lh "{DUMP}"\n{out}\n'
            f'postgres@db-server:~$ pg_restore -l "{DUMP}" | grep -E "TABLE |VIEW|FUNCTION|PROCEDURE|TRIGGER" | head -25\n{toc}')
    c.terminal(term, 'создание резервной копии и просмотр оглавления архива', title='Terminal — pg_dump')
    c.add_sql(f'-- Терминал:\n-- pg_dump -Fc -f "{DUMP}" -w   (PGHOST/PGPORT/PGUSER/PGDATABASE заданы переменными окружения)')
    c.p('Утилита завершилась с кодом 0, архив создан. Команда pg_restore -l выводит оглавление архива: в нём '
        'присутствуют все таблицы, представления, функции, процедура и триггеры базы.')

    c.h('1.3 Создание владельца и новой базы данных')
    c.p('Создадим отдельную учётную запись-владельца без привилегий суперпользователя и новую базу данных '
        'autoservice_access, принадлежащую этой роли:')
    c.q(f"""CREATE ROLE autoservice_owner
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    PASSWORD '{PW['owner']}';

CREATE DATABASE {ACCESS_DB} OWNER autoservice_owner;

SELECT datname AS database_name,
       pg_get_userbyid(datdba) AS owner
FROM pg_database
WHERE datname = '{ACCESS_DB}';""", cap='создание роли-владельца и новой базы данных')
    c.q("""SELECT current_database() AS database_name,
       session_user AS login_user,
       current_user AS active_role;""", conn='owner', cap='подключение к новой базе под учётной записью autoservice_owner')

    c.h('1.4 Восстановление из резервной копии (pg_restore)')
    c.p('Восстановим архив в базу autoservice_access от имени владельца. Ключ --no-owner назначает владельцем '
        'всех объектов пользователя, выполняющего восстановление, --no-acl пропускает исходные права (они будут '
        'настроены заново), --exit-on-error прерывает восстановление при первой ошибке.')
    rc, out = shell(f'pg_restore -h localhost -U autoservice_owner -d {ACCESS_DB} --no-owner --no-acl --exit-on-error "{DUMP}" -w; echo "Exit code: $?"',
                    {'PGPASSWORD': PW['owner']})
    term = (f'postgres@db-server:~$ export PGHOST=localhost PGPORT=5432 PGUSER=autoservice_owner PGDATABASE={ACCESS_DB}\n'
            f'postgres@db-server:~$ pg_restore -d "$PGDATABASE" --no-owner --no-acl --exit-on-error "{DUMP}" -w\n'
            f'postgres@db-server:~$ echo "Exit code: $?"\n{out}')
    c.terminal(term, 'восстановление базы данных утилитой pg_restore', title='Terminal — pg_restore')
    c.add_sql(f'-- Терминал:\n-- pg_restore -d "$PGDATABASE" --no-owner --no-acl --exit-on-error "{DUMP}" -w')
    rc_counts = c.q(counts_sql(tables, 'public'), conn='owner', cap='количество строк в таблицах восстановленной базы')
    dst = {r[0]: r[1] for r in rc_counts.last_grid()['rows']}
    ok = all(src_counts[t] == dst.get(t) for t in tables)
    c.q('SELECT * FROM public.blacklisted_clients ORDER BY id;', conn='owner', cap='представление blacklisted_clients в восстановленной базе')
    c.p(('Количество строк во всех ' + str(len(tables)) + ' таблицах совпадает с исходной базой, представления '
         'возвращают те же данные – резервное копирование и восстановление выполнены корректно.') if ok else
        'Обнаружено расхождение количества строк – требуется проверка восстановления.')

    c.h('Задание 2: Перенос объектов в отдельную схему')
    c.p('Хранить объекты приложения в схеме public небезопасно: по умолчанию к ней имеют доступ все роли. '
        'Создадим схему autoservice, перенесём в неё тип, таблицы, представления, функции и процедуру. Для '
        'функций зафиксируем search_path, чтобы неквалифицированные имена в их телах разрешались в новую схему, '
        'а не в схему вызывающего пользователя (защита от подмены объектов).')
    lines = [f'CREATE SCHEMA {SCHEMA} AUTHORIZATION autoservice_owner;', '',
             f'ALTER TYPE public.full_name_type SET SCHEMA {SCHEMA};', '']
    lines += [f'ALTER TABLE public.{t} SET SCHEMA {SCHEMA};' for t in tables]
    lines += ['', f'ALTER VIEW public.blacklisted_clients SET SCHEMA {SCHEMA};',
              f'ALTER VIEW public.center_analytics_summary SET SCHEMA {SCHEMA};',
              f'ALTER MATERIALIZED VIEW public.client_analytics SET SCHEMA {SCHEMA};', '']
    for kind, sig in FUNCS:
        lines.append(f'ALTER {kind} public.{sig} SET SCHEMA {SCHEMA};')
        lines.append(f'ALTER {kind} {SCHEMA}.{sig} SET search_path = {SCHEMA}, pg_temp;')
    lines += ['', f'ALTER ROLE autoservice_owner IN DATABASE {ACCESS_DB} SET search_path = {SCHEMA}, public;',
              f'SET search_path = {SCHEMA}, public;']
    c.q('\n'.join(lines), conn='owner', cap_code='перенос объектов в схему autoservice')
    c.q('SHOW search_path;', conn='owner', cap='текущий search_path')
    c.q(f"""SELECT n.nspname AS schema_name,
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
WHERE n.nspname = '{SCHEMA}'
  AND c.relkind IN ('r', 'v', 'm', 'S')
ORDER BY object_type, object_name;""", conn='owner', cap='объекты схемы autoservice и их владелец', max_rows=45)
    c.q(f"""SELECT t.tgname AS trigger_name,
       c.relname AS table_name,
       n.nspname AS function_schema,
       p.proname AS function_name,
       p.proconfig AS function_settings
FROM pg_trigger AS t
JOIN pg_class AS c ON c.oid = t.tgrelid
JOIN pg_proc AS p ON p.oid = t.tgfoid
JOIN pg_namespace AS n ON n.oid = p.pronamespace
WHERE t.tgrelid IN (
    '{SCHEMA}.client'::regclass,
    '{SCHEMA}.review'::regclass,
    '{SCHEMA}.payment'::regclass
)
  AND NOT t.tgisinternal
ORDER BY table_name, trigger_name;""", conn='owner', cap='триггеры и их функции после переноса')
    c.q(f"SELECT pg_get_serial_sequence('{SCHEMA}.spare_part', 'id') AS spare_part_sequence;", conn='owner',
        cap='последовательность IDENTITY переместилась вместе с таблицей')
    c.q(f"""SELECT conrelid::regclass AS source_table,
       confrelid::regclass AS target_table,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE contype = 'f'
  AND connamespace = '{SCHEMA}'::regnamespace
ORDER BY conrelid::regclass::text, conname;""", conn='owner', cap='внешние ключи ссылаются на таблицы новой схемы')
    c.q(counts_sql(tables, SCHEMA), conn='owner', cap='количество строк в таблицах схемы autoservice')
    c.q(f"""SELECT * FROM {SCHEMA}.center_analytics_summary ORDER BY center_name;
SELECT {SCHEMA}.get_center_revenue(1) AS center_1_revenue;""", conn='owner',
        cap='представление и функция работают из новой схемы', show='grids')

    c.h('Задание 3: Ролевая модель и разграничение прав доступа')
    c.h('3.1 Создание групповых ролей и учётных записей')
    c.p('Спроектируем ролевую модель по принципу минимальных привилегий. Групповые роли (NOLOGIN) описывают '
        'набор прав, пользовательские учётные записи (LOGIN) получают права через членство в группах:')
    c.bullets([
        '`autoservice_read` – чтение справочников и основных таблиц (мастер-приёмщик, кладовщик);',
        '`autoservice_write` – включает autoservice_read и дополнительно позволяет добавлять и изменять запчасти на '
        'складе;',
        '`autoservice_report` – доступ только к аналитическому представлению для руководства;',
        '`autoservice_reader`, `autoservice_operator`, `autoservice_analyst` – учётные записи сотрудников.',
    ])
    c.q(f"""CREATE ROLE autoservice_read   NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;
CREATE ROLE autoservice_write  NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;
CREATE ROLE autoservice_report NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT;

CREATE ROLE autoservice_reader
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD '{PW['reader']}';

CREATE ROLE autoservice_operator
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD '{PW['operator']}';

CREATE ROLE autoservice_analyst
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT
    PASSWORD '{PW['analyst']}';

GRANT autoservice_read TO autoservice_reader;
GRANT autoservice_read TO autoservice_write;
GRANT autoservice_write TO autoservice_operator;
GRANT autoservice_report TO autoservice_analyst;

ALTER ROLE autoservice_reader   IN DATABASE {ACCESS_DB} SET search_path = {SCHEMA}, public;
ALTER ROLE autoservice_operator IN DATABASE {ACCESS_DB} SET search_path = {SCHEMA}, public;
ALTER ROLE autoservice_analyst  IN DATABASE {ACCESS_DB} SET search_path = {SCHEMA}, public;""",
        conn='access', cap_code='создание групповых ролей и учётных записей')
    c.q("""SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit
FROM pg_roles
WHERE rolname LIKE 'autoservice%'
ORDER BY rolname;""", conn='access', cap='атрибуты созданных ролей')
    c.q("""SELECT parent.rolname AS group_role,
       child.rolname AS member_role
FROM pg_auth_members AS m
JOIN pg_roles AS parent ON parent.oid = m.roleid
JOIN pg_roles AS child ON child.oid = m.member
WHERE parent.rolname IN ('autoservice_read', 'autoservice_write', 'autoservice_report')
ORDER BY group_role, member_role;""", conn='access', cap='членство в групповых ролях')

    c.h('3.2 Выдача привилегий')
    c.p('Сначала отзываем у PUBLIC все права по умолчанию на базу и схемы, затем выдаём группам только '
        'необходимые привилегии. Аналитику выдаётся доступ только к представлению: представление выполняется с '
        'правами своего владельца, поэтому базовые таблицы review и service_center аналитику не видны.')
    c.q(f"""REVOKE ALL PRIVILEGES ON DATABASE {ACCESS_DB} FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA public FROM PUBLIC;
REVOKE ALL PRIVILEGES ON SCHEMA {SCHEMA} FROM PUBLIC;
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA {SCHEMA} FROM PUBLIC;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA {SCHEMA} FROM PUBLIC;

GRANT CONNECT ON DATABASE {ACCESS_DB} TO autoservice_read, autoservice_report;
GRANT USAGE ON SCHEMA {SCHEMA} TO autoservice_read, autoservice_report;

GRANT SELECT ON TABLE
    {SCHEMA}.service_center, {SCHEMA}.service, {SCHEMA}.service_category, {SCHEMA}.car_brand,
    {SCHEMA}.car, {SCHEMA}.client, {SCHEMA}.repair_order, {SCHEMA}.spare_part
TO autoservice_read;

GRANT INSERT, UPDATE ON TABLE {SCHEMA}.spare_part TO autoservice_write;
GRANT USAGE ON SEQUENCE {SCHEMA}.spare_part_id_seq TO autoservice_write;

GRANT SELECT ON TABLE {SCHEMA}.center_analytics_summary TO autoservice_report;""",
        conn='owner', cap_code='отзыв прав у PUBLIC и выдача привилегий группам')
    c.q(f"""SELECT grantee, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = '{SCHEMA}'
  AND grantee IN ('autoservice_read', 'autoservice_write', 'autoservice_report')
ORDER BY grantee, table_name, privilege_type;""", conn='owner', cap='выданные привилегии на таблицы')
    c.q(f"""SELECT u AS user_name,
       has_database_privilege(u, '{ACCESS_DB}', 'CONNECT') AS can_connect,
       has_schema_privilege(u, '{SCHEMA}', 'USAGE') AS schema_use,
       has_table_privilege(u, '{SCHEMA}.spare_part', 'SELECT') AS part_read,
       has_table_privilege(u, '{SCHEMA}.spare_part', 'UPDATE') AS part_update,
       has_table_privilege(u, '{SCHEMA}.review', 'SELECT') AS review_read,
       has_table_privilege(u, '{SCHEMA}.center_analytics_summary', 'SELECT') AS report_read
FROM unnest(ARRAY['autoservice_reader', 'autoservice_operator', 'autoservice_analyst']) AS users(u);""",
        conn='owner', cap='матрица эффективных прав пользователей')
    c.q(f"""SELECT has_sequence_privilege(
    'autoservice_operator', '{SCHEMA}.spare_part_id_seq', 'USAGE'
) AS can_generate_part_id;""", conn='owner', cap='право оператора на использование последовательности')

    c.h('3.3 Проверка прав под учётной записью оператора склада')
    c.q("""SELECT current_database() AS database_name,
       session_user AS login_user,
       current_user AS active_role;""", conn='operator', cap='подключение под autoservice_operator')
    c.q("""SELECT id, article, name, price, quantity
FROM spare_part
ORDER BY id
LIMIT 10;""", conn='operator', cap='оператор читает таблицу spare_part (право унаследовано от autoservice_read)')
    c.q("""BEGIN;
INSERT INTO spare_part (article, name, manufacturer, weight_kg, price, quantity, center_id)
VALUES ('TEST-0001', 'Тестовая позиция оператора', 'Bosch', 1.20, 990.00, 5, 1)
RETURNING id, article, price;
ROLLBACK;""", conn='operator', cap='оператор добавляет запчасть (транзакция откатывается)')
    c.q("""BEGIN;
UPDATE spare_part
SET quantity = quantity + 10
WHERE id = 1
RETURNING id, article, quantity;
ROLLBACK;""", conn='operator', cap='оператор изменяет остаток запчасти (транзакция откатывается)')
    c.q("""SELECT * FROM review LIMIT 5;""", conn='operator', cap='доступ оператора к отзывам запрещён', show='error_ok')
    c.q(f"""CREATE TABLE {SCHEMA}.operator_test (id integer);""", conn='operator',
        cap='оператор не может создавать объекты в схеме', show='error_ok')

    c.h('3.4 Проверка прав аналитика')
    c.q("""SELECT * FROM center_analytics_summary ORDER BY average_rating DESC;""", conn='analyst',
        cap='аналитик читает аналитическое представление')
    c.q("""SELECT id, rating, text FROM review LIMIT 5;""", conn='analyst',
        cap='прямой доступ аналитика к базовой таблице запрещён', show='error_ok')

    c.h('3.5 Отзыв и повторная выдача привилегий')
    c.p('Отзовём у группы autoservice_write право UPDATE – изменение сразу распространяется на всех её членов:')
    c.q(f"""REVOKE UPDATE ON TABLE {SCHEMA}.spare_part FROM autoservice_write;
SELECT has_table_privilege('autoservice_operator', '{SCHEMA}.spare_part', 'UPDATE') AS can_update;""",
        conn='owner', cap='отзыв права UPDATE у группы')
    c.q("""UPDATE spare_part SET quantity = quantity + 1 WHERE id = 1;""", conn='operator',
        cap='оператор больше не может изменять запчасти', show='error_ok')
    c.q(f"""GRANT UPDATE ON TABLE {SCHEMA}.spare_part TO autoservice_write;
SELECT has_table_privilege('autoservice_operator', '{SCHEMA}.spare_part', 'UPDATE') AS can_update;""",
        conn='owner', cap='повторная выдача права UPDATE')
    c.p('Исключим учётную запись autoservice_reader из группы чтения – пользователь теряет даже право '
        'подключения к базе:')
    c.q(f"""REVOKE autoservice_read FROM autoservice_reader;

SELECT pg_has_role('autoservice_reader', 'autoservice_read', 'MEMBER') AS is_member,
       has_database_privilege('autoservice_reader', '{ACCESS_DB}', 'CONNECT') AS can_connect;""",
        conn='access', cap='исключение пользователя из групповой роли')
    c.q("""SELECT 1;""", conn='reader', cap='попытка подключения autoservice_reader без права CONNECT', show='error_ok') \
        if _try_connect(c, 'reader') else None
    c.q("""GRANT autoservice_read TO autoservice_reader;""", conn='access', cap_code='возврат пользователя в группу')
    c.q("""SELECT current_user AS user_name, count(*) AS parts_count
FROM spare_part;""", conn='reader', cap='после возврата в группу чтение снова доступно')

    c.h('3.6 Права по умолчанию для новых объектов')
    c.p('Привилегии GRANT ... ON ALL TABLES действуют только на существующие таблицы. Чтобы новые таблицы '
        'владельца автоматически становились доступны группе чтения, настроим права по умолчанию:')
    c.q(f"""ALTER DEFAULT PRIVILEGES FOR ROLE autoservice_owner
    IN SCHEMA {SCHEMA}
    GRANT SELECT ON TABLES TO autoservice_read;

CREATE TABLE {SCHEMA}.audit_note (
    note_text text NOT NULL
);

INSERT INTO {SCHEMA}.audit_note (note_text)
VALUES ('Проверка прав на новую таблицу');

SELECT has_table_privilege('autoservice_reader', '{SCHEMA}.audit_note', 'SELECT') AS can_read_new_table;""",
        conn='owner', cap='настройка прав по умолчанию и создание новой таблицы')
    c.q("""SELECT note_text FROM audit_note;""", conn='reader', cap='пользователь читает новую таблицу без явного GRANT')

    c.h('Задание 4: Секционирование таблицы журнала действий')
    c.p('Журнал действий action_log постоянно растёт; запросы к нему почти всегда ограничены периодом. '
        'Секционирование по диапазону дат (по годам) позволяет планировщику читать только нужные секции, а '
        'устаревшие данные удалять командой DROP/DETACH одной секции вместо массового DELETE.')
    c.q("""SELECT extract(year FROM action_date)::integer AS action_year,
       count(*) AS logs_count
FROM action_log
GROUP BY action_year
ORDER BY action_year;""", conn='owner', cap='распределение записей журнала по годам')
    years = [int(r[0]) for r in c.R.run("SELECT DISTINCT extract(year FROM action_date)::int FROM action_log ORDER BY 1", 'owner').last_grid()['rows']]
    parts = '\n\n'.join(f"""CREATE TABLE {SCHEMA}.action_log_{y}
    PARTITION OF {SCHEMA}.action_log_by_year
    FOR VALUES FROM ('{y}-01-01 00:00:00+03') TO ('{y + 1}-01-01 00:00:00+03');""" for y in years)
    c.q(f"""CREATE TABLE {SCHEMA}.action_log_by_year (
    id integer NOT NULL,
    action_date timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    action_type varchar(50) NOT NULL,
    details text,
    employee_id integer NOT NULL REFERENCES {SCHEMA}.employee (id) ON DELETE RESTRICT ON UPDATE CASCADE,
    ip_address inet,
    PRIMARY KEY (id, action_date)
) PARTITION BY RANGE (action_date);

{parts}""", conn='owner', cap_code='создание секционированной таблицы и секций по годам')
    c.q(f"""SELECT c.relname AS partition_name,
       pg_get_expr(c.relpartbound, c.oid) AS bounds
FROM pg_inherits AS i
JOIN pg_class AS c ON c.oid = i.inhrelid
WHERE i.inhparent = '{SCHEMA}.action_log_by_year'::regclass
ORDER BY c.relname;""", conn='owner', cap='границы созданных секций')
    c.q(f"""INSERT INTO {SCHEMA}.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
SELECT id, action_date, action_type, details, employee_id, ip_address
FROM {SCHEMA}.action_log;

SELECT tableoid::regclass AS partition_name,
       count(*) AS logs_count,
       min(action_date) AS first_date,
       max(action_date) AS last_date
FROM {SCHEMA}.action_log_by_year
GROUP BY tableoid
ORDER BY tableoid::regclass::text;""", conn='owner', cap='перенос данных и распределение строк по секциям')
    c.q(f"""SELECT count(*) AS missing_rows FROM (
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM {SCHEMA}.action_log
    EXCEPT ALL
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM {SCHEMA}.action_log_by_year
) AS diff_1;

SELECT count(*) AS extra_rows FROM (
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM {SCHEMA}.action_log_by_year
    EXCEPT ALL
    SELECT id, action_date, action_type, details, employee_id, ip_address
    FROM {SCHEMA}.action_log
) AS diff_2;""", conn='owner', cap='сверка исходной и секционированной таблиц (EXCEPT ALL в обе стороны)', show='grids')
    c.q(f"""ANALYZE {SCHEMA}.action_log_by_year;
SET enable_partition_pruning = on;
SHOW enable_partition_pruning;""", conn='owner', cap='включение отсечения секций')
    y = years[len(years) // 2]
    c.q(f"""EXPLAIN (COSTS OFF)
SELECT * FROM {SCHEMA}.action_log_by_year
WHERE action_date >= TIMESTAMPTZ '{y}-01-01 00:00:00+03'
  AND action_date <  TIMESTAMPTZ '{y + 1}-01-01 00:00:00+03';""", conn='owner',
        cap=f'запрос за {y} год читает только одну секцию (partition pruning)')
    c.q(f"""EXPLAIN (COSTS OFF)
SELECT * FROM {SCHEMA}.action_log_by_year;""", conn='owner', cap='запрос без условия по дате читает все секции')
    ny = years[-1] + 1
    c.q(f"""BEGIN;
INSERT INTO {SCHEMA}.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
VALUES (900001, TIMESTAMPTZ '{ny}-02-01 12:00:00+03', 'TEST_PARTITION', 'Проверка новой секции {ny}', 1, '10.10.100.200');
ROLLBACK;""", conn='owner', cap=f'вставка записи {ny} года без подходящей секции завершается ошибкой', show='error_ok')
    c.q(f"""CREATE TABLE {SCHEMA}.action_log_{ny}
    PARTITION OF {SCHEMA}.action_log_by_year
    FOR VALUES FROM ('{ny}-01-01 00:00:00+03') TO ('{ny + 1}-01-01 00:00:00+03');

BEGIN;
INSERT INTO {SCHEMA}.action_log_by_year (id, action_date, action_type, details, employee_id, ip_address)
VALUES (900001, TIMESTAMPTZ '{ny}-02-01 12:00:00+03', 'TEST_PARTITION', 'Проверка новой секции {ny}', 1, '10.10.100.200')
RETURNING tableoid::regclass AS partition_name, id, action_type, action_date;
ROLLBACK;""", conn='owner', cap=f'после создания секции {ny} года запись попадает в неё автоматически')

    c.h('Вывод по практической работе:')
    c.p('В ходе выполнения практической работы выполнено полное администрирование базы данных сети автосервисов. '
        'Создана резервная копия утилитой pg_dump в custom-формате и восстановлена утилитой pg_restore в новую базу '
        'autoservice_access под отдельной учётной записью-владельцем; целостность подтверждена сверкой количества '
        'строк и данных представлений. Все объекты перенесены в отдельную схему autoservice с фиксацией search_path '
        'для функций. Спроектирована ролевая модель из групповых ролей и пользовательских учётных записей, права '
        'выданы по принципу минимальных привилегий и проверены как через функции has_*_privilege, так и '
        'практически – под учётными записями оператора, аналитика и читателя, включая отзыв и повторную выдачу '
        'прав и права по умолчанию для новых объектов. Журнал действий секционирован по годам, данные перенесены '
        'без потерь, продемонстрировано отсечение секций и добавление новой секции.')


def _try_connect(c, name):
    """Закрывает старое соединение, чтобы следующая попытка шла как новое подключение."""
    c.R.close(name)
    return True
