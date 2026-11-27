import re

SQL_FILE = 'Praktika7.sql'
DOC_NAME = 'БД7'
FIG_STYLE = 'fig'


def plan_lines(res):
    g = res.last_grid()
    return [r[0] for r in g['rows']] if g else []


def metrics(res):
    lines = plan_lines(res)
    nodes = []
    for ln in lines:
        s = ln.strip()
        if s.startswith('->'):
            s = s[2:].strip()
        m = re.match(r'([A-Z][A-Za-z\- ]+?(Scan|Join|Aggregate|Sort|Append|Result|Gather|Limit|Hash))\b', s)
        if m and (ln is lines[0] or ln.strip().startswith('->')):
            n = m.group(1)
            if n not in nodes:
                nodes.append(n)
    removed = sum(int(x) for ln in lines for x in re.findall(r'Rows Removed by (?:Filter|Index Recheck): (\d+)', ln))
    buf = next((ln for ln in lines if 'Buffers:' in ln), '')
    hit = re.search(r'hit=(\d+)', buf); rd = re.search(r'read=(\d+)', buf)
    buffers = f'{hit.group(1) if hit else 0} / {rd.group(1) if rd else 0}'
    et = next((re.search(r'([\d.]+) ms', ln).group(1) for ln in lines if 'Execution Time' in ln), '0')
    hf = next((re.search(r'Heap Fetches: (\d+)', ln).group(1) for ln in lines if 'Heap Fetches' in ln), None)
    est = re.search(r'rows=(\d+) width', lines[0]) if lines else None
    act = re.search(r'actual time=[\d.]+\.\.[\d.]+ rows=(\d+)', lines[0]) if lines else None
    return dict(node=' / '.join(nodes), removed=removed, buffers=buffers, time=float(et), heap=hf,
                est=int(est.group(1)) if est else None, act=int(act.group(1)) if act else None)


def speed(a, b):
    if b['time'] <= 0:
        return ''
    k = a['time'] / b['time']
    return f'ускорение в {k:.1f} раза' if k >= 1.05 else ('время сопоставимо' if k > 0.95 else f'время выросло в {1 / k:.1f} раза')


def cmp_table(c, cap, a, b, node_note):
    c.table(cap, ['Метрика', 'До оптимизации', 'После оптимизации', 'Вывод'], [
        ['Узел плана', a['node'], b['node'], node_note],
        ['Rows Removed by Filter', a['removed'], b['removed'], 'Холостая фильтрация строк исключена' if b['removed'] < a['removed'] else 'Без изменений'],
        ['Buffers (shared hit / read)', a['buffers'], b['buffers'], 'Снижение нагрузки на I/O'],
        ['Execution Time, мс', f"{a['time']:.3f}", f"{b['time']:.3f}", speed(a, b).capitalize()],
    ])


def build(c):
    c.h('Цель работы:')
    c.p('Целью данной практической работы является формирование у студентов глубоких теоретических знаний и '
        'практических навыков анализа производительности SQL-запросов, а также освоение полного спектра '
        'инструментов оптимизации в СУБД PostgreSQL. По завершении работы студент должен уметь:')
    c.bullets([
        'Использовать инструмент профилирования EXPLAIN (ANALYZE, BUFFERS) для оценки реальной нагрузки на '
        'дисковую подсистему (I/O) и оперативную память (shared buffers).',
        'Проектировать и создавать индексы B-Tree: простые, составные, частичные и индексы по выражению.',
        'Применять принцип селективности данных при проектировании составных индексов (правило крайнего левого '
        'префикса).',
        'Применять специализированные типы индексов (Hash, GiST, BRIN, GIN) для сетевых адресов, временных рядов и '
        'неструктурированных данных JSONB.',
        'Использовать покрывающие индексы (Index-Only Scan) с директивой INCLUDE.',
        'Проводить базовое обслуживание базы данных: ANALYZE, CLUSTER, VACUUM и выявлять неиспользуемые индексы '
        'через системные представления.',
    ], mark='-')
    c.h('Постановка задачи:')
    c.p('1. Подготовка базы данных: наполнить ключевые таблицы большим объёмом данных (не менее 20 000 строк) для '
        'корректной демонстрации работы оптимизатора.')
    c.p('2. Анализ производительности: для всех запросов использовать EXPLAIN (ANALYZE, BUFFERS).')
    c.p('3. Документирование: для каждого сценария зафиксировать планы выполнения «ДО» и «ПОСЛЕ», заполнить '
        'сравнительные таблицы и сделать аналитические выводы.')

    c.h('ХОД РАБОТЫ', center=True)
    c.h('Подготовка базы данных')
    c.p('Добавим в журнал действий столбец с IP-адресом рабочей станции и сгенерируем по 20 000 строк в таблицах '
        'spare_part (складская номенклатура сети), action_log (журнал действий сотрудников) и client_app_logs '
        '(события мобильного приложения). Около 1% запчастей получают нулевую цену – это позиции, списанные в брак. '
        'Для чистоты эксперимента со статистикой отключим автоочистку (autovacuum) у таблицы spare_part.')
    c.q("""ALTER TABLE action_log ADD COLUMN IF NOT EXISTS ip_address inet;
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

VACUUM ANALYZE spare_part, action_log, client_app_logs;""", cap_code='генерация тестовых данных')
    c.q("""SELECT 'spare_part' AS table_name, COUNT(*) FROM spare_part
UNION ALL SELECT 'action_log', COUNT(*) FROM action_log
UNION ALL SELECT 'client_app_logs', COUNT(*) FROM client_app_logs;""",
        cap='проверка количества сгенерированных записей в таблицах spare_part, action_log и client_app_logs')

    EX = 'EXPLAIN (ANALYZE, BUFFERS)\n'

    # ---------------- 1.1
    c.h('Задание №1: Анализ и оптимизация с использованием B-Tree')
    c.h('1.1 Простой B-Tree (стандартный поиск)')
    c.p('Выполняется точный поиск запчасти по артикулу (article) – типовая операция кладовщика при выдаче детали. '
        'Без индекса СУБД вынуждена применять последовательное сканирование (Seq Scan) всех страниц таблицы.')
    q = EX + "SELECT id, article, name, price\nFROM spare_part\nWHERE article = 'ART-15000';"
    a = metrics(c.q(q, cap='план выполнения запроса 1.1 до создания индекса (Seq Scan)'))
    b = metrics(c.q('CREATE INDEX idx_spare_part_article ON spare_part (article);\n\n' + q,
                    cap='план выполнения запроса 1.1 после создания B-Tree индекса idx_spare_part_article'))
    cmp_table(c, 'Сравнение метрик запроса 1.1 до и после создания простого B-Tree индекса', a, b,
              'Переход с полного перебора на индексный поиск')
    c.p('После создания простого B-Tree индекса оптимизатор перестал сканировать всю таблицу spare_part и перешёл '
        'к адресному поиску нужной записи за минимальное число обращений к буферам.')

    # ---------------- 1.2
    c.h('1.2 Составной B-Tree индекс')
    c.p('Выполняется поиск запчастей на складе конкретного сервисного центра (center_id = 1) в заданном ценовом '
        'диапазоне (price BETWEEN 1000 AND 3000). В составном индексе idx_spare_part_center_price (center_id, price) '
        'столбец с точным равенством поставлен левее столбца диапазона в соответствии с правилом крайнего левого '
        'префикса.')
    q = EX + 'SELECT id, article, price, center_id\nFROM spare_part\nWHERE center_id = 1 AND price BETWEEN 1000.00 AND 3000.00;'
    a = metrics(c.q(q, cap='план выполнения запроса 1.2 до создания составного индекса (Seq Scan)'))
    b = metrics(c.q('CREATE INDEX idx_spare_part_center_price ON spare_part (center_id, price);\n\n' + q,
                    cap='план выполнения запроса 1.2 после создания составного индекса idx_spare_part_center_price'))
    cmp_table(c, 'Сравнение метрик запроса 1.2 до и после создания составного B-Tree индекса', a, b,
              'Применён составной индекс по правилу левого префикса')
    c.p('Составной индекс позволил применить оба предиката непосредственно в Index Cond без перебора '
        'неподходящих строк.')

    # ---------------- 1.3
    c.h('1.3 Индекс по выражению (Function-based)')
    c.p('Мастер-приёмщик вводит артикул в произвольном регистре, поэтому поиск выполняется через функцию '
        'LOWER(article). Обычный индекс по article в таком запросе не применяется: СУБД вынуждена вычислять функцию '
        'для каждой строки. Для оптимизации создан функциональный индекс idx_spare_part_lower_article.')
    q = EX + "SELECT id, article, name, price\nFROM spare_part\nWHERE LOWER(article) = 'art-15000';"
    a = metrics(c.q(q, cap='план выполнения запроса 1.3 с функцией LOWER() до создания индекса (Seq Scan)'))
    b = metrics(c.q('CREATE INDEX idx_spare_part_lower_article ON spare_part (LOWER(article));\n\n' + q,
                    cap='план выполнения запроса 1.3 после создания индекса по выражению'))
    cmp_table(c, 'Сравнение метрик запроса 1.3 до и после создания индекса по выражению', a, b,
              'Планировщик задействовал индекс по выражению')
    c.p('Индекс по выражению снял вычислительную нагрузку с процессора и ускорил регистронезависимый поиск до '
        'уровня поиска по точному значению.')

    # ---------------- 1.4
    c.h('1.4 Частичный (отфильтрованный) индекс')
    c.p('Выполняется поиск позиций, списанных в брак (price = 0), которые составляют около 1% таблицы. Создан '
        'частичный индекс idx_spare_part_zero_price с условием WHERE price = 0, в который попадают только целевые '
        'строки.')
    q = EX + 'SELECT id, article, name, price\nFROM spare_part\nWHERE price = 0;'
    a = metrics(c.q(q, cap='план выполнения запроса 1.4 до создания частичного индекса'))
    b = metrics(c.q('CREATE INDEX idx_spare_part_zero_price ON spare_part (id)\nWHERE price = 0;\n\n' + q,
                    cap='план выполнения запроса 1.4 после создания частичного индекса idx_spare_part_zero_price'))
    cmp_table(c, 'Сравнение метрик запроса 1.4 до и после создания частичного индекса', a, b,
              'Применён отфильтрованный индекс')
    sz = c.run("SELECT pg_size_pretty(pg_relation_size('idx_spare_part_zero_price')), "
               "pg_size_pretty(pg_relation_size('idx_spare_part_article'))").last_grid()['rows'][0]
    c.p(f'Частичный индекс занимает всего {sz[0]} (для сравнения, полный индекс по артикулу – {sz[1]}) и не '
        'создаёт накладных расходов при добавлении обычных запчастей с ненулевой ценой.')

    # ---------------- 2.1
    c.h('Задание №2: Специфические индексы и продвинутые техники')
    c.h('2.1 Сетевые адреса (Hash и GiST)')
    c.p('В таблице action_log по полю ip_address (тип inet) проверены два сценария службы безопасности: точный '
        'поиск действий с конкретного IP-адреса (Hash-индекс) и поиск активности из подсети отдела (оператор << '
        'и GiST-индекс с классом операторов inet_ops).')
    c.run("UPDATE action_log SET ip_address = '10.10.100.100' WHERE id = (SELECT MIN(id) FROM action_log WHERE ip_address IS NOT NULL);")
    c.add_sql("-- гарантируем наличие тестового IP в таблице\nUPDATE action_log SET ip_address = '10.10.100.100'\n"
              "WHERE id = (SELECT MIN(id) FROM action_log WHERE ip_address IS NOT NULL);")
    q = EX + "SELECT id, action_type, action_date, ip_address\nFROM action_log\nWHERE ip_address = '10.10.100.100';"
    h1 = metrics(c.q(q, cap='план точного поиска IP-адреса до создания Hash-индекса (Seq Scan)'))
    h2 = metrics(c.q('CREATE INDEX idx_action_log_ip_hash ON action_log USING HASH (ip_address);\n\n' + q,
                     cap='план точного поиска IP-адреса после создания Hash-индекса'))
    q = EX + "SELECT id, action_type, action_date, ip_address\nFROM action_log\nWHERE ip_address << '10.10.100.0/24';"
    g1 = metrics(c.q(q, cap='план поиска по маске подсети до создания GiST-индекса (Seq Scan)'))
    g2 = metrics(c.q('CREATE INDEX idx_action_log_ip_gist ON action_log USING GIST (ip_address inet_ops);\n\n' + q,
                     cap='план поиска по маске подсети после создания GiST-индекса'))
    c.table('Сравнение результатов поиска по IP-адресам с индексами Hash и GiST',
            ['Сценарий', 'Узел плана', 'Rows Removed', 'Buffers (hit / read)', 'Execution Time, мс'],
            [['Hash (до)', h1['node'], h1['removed'], h1['buffers'], f"{h1['time']:.3f}"],
             ['Hash (после)', h2['node'], h2['removed'], h2['buffers'], f"{h2['time']:.3f}"],
             ['GiST (до)', g1['node'], g1['removed'], g1['buffers'], f"{g1['time']:.3f}"],
             ['GiST (после)', g2['node'], g2['removed'], g2['buffers'], f"{g2['time']:.3f}"]])
    c.p('Hash-индекс обеспечил мгновенный поиск точного совпадения (=), но не поддерживает оператор подсети <<. '
        'Индекс GiST с inet_ops оптимизировал фильтрацию по маске подсети, исключив полный просмотр таблицы.')

    # ---------------- 2.2
    c.h('2.2 Временные ряды (BRIN)')
    c.p('Для временного поля action_date таблицы action_log выполнено сравнение размеров классического B-Tree и '
        'блочного индекса BRIN (с параметром pages_per_range = 1 для учебного объёма). Далее выполнена диапазонная '
        'выборка за период до и после физической сортировки таблицы командой CLUSTER.')
    r1 = c.q("""CREATE INDEX idx_action_log_date_btree ON action_log (action_date);

SELECT pg_size_pretty(pg_relation_size('idx_action_log_date_btree')) AS btree_size;""",
             cap='замер физического размера B-Tree индекса по полю action_date')
    r2 = c.q("""DROP INDEX idx_action_log_date_btree;
CREATE INDEX idx_action_log_date_brin ON action_log USING BRIN (action_date) WITH (pages_per_range = 1);

SELECT pg_size_pretty(pg_relation_size('idx_action_log_date_brin')) AS brin_size;""",
             cap='замер физического размера BRIN-индекса по полю action_date')
    c.table('Сравнение физических размеров B-Tree и BRIN индексов', ['Тип индекса', 'Физический размер', 'Архитектурная особенность'],
            [['B-Tree', r1.last_grid()['rows'][0][0], 'Хранит ссылки (TID) на каждую отдельную строку'],
             ['BRIN', r2.last_grid()['rows'][0][0], 'Хранит только Min/Max значения по диапазонам блоков']])
    q = EX + "SELECT id, action_type, action_date\nFROM action_log\nWHERE action_date BETWEEN '2026-01-01' AND '2026-03-01';"
    b1 = metrics(c.q(q, cap='план диапазонного запроса с BRIN на хаотично расположенных данных (до CLUSTER)'))
    b2 = metrics(c.q("""CREATE INDEX tmp_action_log_date_idx ON action_log (action_date);
CLUSTER action_log USING tmp_action_log_date_idx;
DROP INDEX tmp_action_log_date_idx;
ANALYZE action_log;

""" + q, cap='план диапазонного запроса с BRIN после физической сортировки таблицы (после CLUSTER)'))
    c.table('Сравнение диапазонного запроса с BRIN до и после кластеризации',
            ['Состояние таблицы', 'Узел плана', 'Rows Removed', 'Buffers (hit / read)', 'Execution Time, мс'],
            [['До CLUSTER (хаотично)', b1['node'], b1['removed'], b1['buffers'], f"{b1['time']:.3f}"],
             ['После CLUSTER (упорядочено)', b2['node'], b2['removed'], b2['buffers'], f"{b2['time']:.3f}"]])
    c.p('BRIN оказался многократно компактнее B-Tree. На хаотичных данных диапазоны Min/Max соседних блоков '
        'перекрываются, и индекс почти не отсекает страницы. После физической кластеризации строки одного периода '
        'лежат в соседних блоках, BRIN отсекает лишние диапазоны и резко снижает число прочитанных буферов.')

    # ---------------- 2.3
    c.h('2.3 Покрывающий индекс (Index-Only Scan)')
    c.p('Для выборки только двух полей (article, price) – типовой запрос прайс-листа – создан покрывающий индекс '
        'idx_spare_part_article_incl_price по article с директивой INCLUDE (price), после чего выполнена команда '
        'VACUUM ANALYZE для актуализации карты видимости (Visibility Map).')
    q = EX + "SELECT article, price\nFROM spare_part\nWHERE article = 'ART-15000';"
    a = metrics(c.q(q, cap='план выполнения запроса 2.3 до создания покрывающего индекса (Index Scan с обращением к Heap)'))
    b = metrics(c.q('CREATE INDEX idx_spare_part_article_incl_price ON spare_part (article) INCLUDE (price);\nVACUUM ANALYZE spare_part;\n\n' + q,
                    cap='план выполнения запроса 2.3 после создания покрывающего индекса (Index Only Scan)'))
    c.table('Сравнение обычного Index Scan и покрывающего Index-Only Scan',
            ['Метрика', 'До (Index Scan)', 'После (Index-Only Scan)', 'Вывод'],
            [['Узел плана', a['node'], b['node'], 'Все данные получены прямо из индекса'],
             ['Обращения к таблице (Heap)', 'есть', f"Heap Fetches: {b['heap']}", 'Чтение основной таблицы исключено'],
             ['Buffers (shared hit / read)', a['buffers'], b['buffers'], 'Минимальная нагрузка на I/O'],
             ['Execution Time, мс', f"{a['time']:.3f}", f"{b['time']:.3f}", 'На малых объёмах разница во времени незначительна']])
    c.p(f"Использование INCLUDE позволило получить Index Only Scan с количеством обращений к основной таблице "
        f"Heap Fetches: {b['heap']}.")

    # ---------------- 2.4
    c.h('2.4 Работа с JSONB (GIN-индекс)')
    c.p('В таблице client_app_logs выполнен поиск событий по JSONB-полю event_data оператором включения @> – '
        'например, бронирования с iOS-устройств, связанные с акцией по зимней резине. Для индексации внутренних '
        'ключей и элементов массива создан инвертированный GIN-индекс.')
    q = EX + """SELECT log_id, client_id
FROM client_app_logs
WHERE event_data @> '{"event": "booking", "os": "iOS", "tags": ["winter"]}';"""
    a = metrics(c.q(q, cap='план поиска по JSONB до создания GIN-индекса (Seq Scan)'))
    b = metrics(c.q('CREATE INDEX idx_client_app_logs_event_gin ON client_app_logs USING GIN (event_data);\n\n' + q,
                    cap='план поиска по JSONB после создания GIN-индекса'))
    cmp_table(c, 'Сравнение поиска по JSONB до и после создания GIN-индекса', a, b,
              'Задействован инвертированный GIN-индекс')
    c.p('GIN-индекс позволил искать комбинацию ключей и тегов внутри JSONB без полного сканирования и разбора '
        'всех 20 000 документов.')

    # ---------------- 3.1
    c.h('Задание №3: Обслуживание базы данных')
    c.h('3.1 Влияние статистики (ANALYZE)')
    c.p('Смоделируем реорганизацию склада: все запчасти центра 1 переданы в центр 2. Массовое обновление меняет '
        'распределение данных, но статистика в pg_statistic остаётся прежней (автоочистка отключена), поэтому '
        'планировщик ошибается в оценке количества строк.')
    q = EX + 'SELECT * FROM spare_part WHERE center_id = 1;'
    a = metrics(c.q('UPDATE spare_part SET center_id = 2 WHERE center_id = 1;\n\n' + q,
                    cap='план выполнения запроса после массового UPDATE с устаревшей статистикой (до ANALYZE)'))
    b = metrics(c.q('ANALYZE spare_part;\n\n' + q, cap='план выполнения запроса после актуализации статистики командой ANALYZE'))
    v = metrics(c.q('VACUUM spare_part;\n\n' + q, cap='план выполнения запроса после очистки мёртвых версий строк командой VACUUM'))
    c.table('Сравнение оценки планировщика до и после выполнения ANALYZE и VACUUM',
            ['Метрика', 'До ANALYZE', 'После ANALYZE', 'После VACUUM'],
            [['Оценка строк (rows)', a['est'], b['est'], v['est']],
             ['Фактически строк', a['act'], b['act'], v['act']],
             ['Узел плана', a['node'], b['node'], v['node']],
             ['Buffers (shared hit / read)', a['buffers'], b['buffers'], v['buffers']],
             ['Execution Time, мс', f"{a['time']:.3f}", f"{b['time']:.3f}", f"{v['time']:.3f}"]])
    c.p('До выполнения ANALYZE планировщик ожидал тысячи строк для центра 1, хотя фактически не вернулось ни одной. '
        'После пересчёта гистограмм оценка совпала с реальностью, и планировщик выбрал точечный Index Scan. '
        'Однако число прочитанных буферов при этом выросло: массовый UPDATE оставил в индексе ссылки на «мёртвые» '
        'версии строк (MVCC), и индексному сканированию пришлось проверять их в таблице. После VACUUM мёртвые '
        'версии удалены, и запрос читает минимальное количество страниц. Вывод: после массовых изменений данных '
        'необходимо выполнять VACUUM ANALYZE.')

    # ---------------- 3.2
    c.h('3.2 Физическая дефрагментация (CLUSTER)')
    c.p('Отбор запчастей в весовом диапазоне 5–6 кг (подбор тары для доставки) по индексу idx_spare_part_weight. '
        'До кластеризации подходящие строки разбросаны по всем страницам таблицы; после CLUSTER таблица физически '
        'упорядочена по весу, и нужные строки лежат в соседних блоках.')
    q = EX + 'SELECT * FROM spare_part WHERE weight_kg BETWEEN 5.00 AND 6.00;'
    a = metrics(c.q('CREATE INDEX idx_spare_part_weight ON spare_part (weight_kg);\n\n' + q,
                    cap='план диапазонного запроса по весу до кластеризации таблицы'))
    b = metrics(c.q('CLUSTER spare_part USING idx_spare_part_weight;\nANALYZE spare_part;\n\n' + q,
                    cap='план диапазонного запроса по весу после CLUSTER'))
    cmp_table(c, 'Сравнение диапазонного запроса до и после CLUSTER', a, b, 'Строки диапазона лежат в соседних блоках')
    c.p('После кластеризации число прочитанных страниц сократилось: строки диапазона расположены компактно, '
        'и каждая страница таблицы читается один раз.')

    # ---------------- 3.3
    c.h('3.3 Выявление неиспользуемых индексов')
    c.p('Создадим индекс по производителю, которым не пользуется ни один запрос, и найдём его через системное '
        'представление pg_stat_user_indexes (idx_scan = 0). Неиспользуемые индексы занимают место и замедляют '
        'операции INSERT/UPDATE, поэтому их следует удалять.')
    c.q("""CREATE INDEX idx_spare_part_manufacturer_unused ON spare_part (manufacturer);

SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE relname = 'spare_part'
ORDER BY idx_scan ASC, indexrelname;""", cap='поиск неиспользуемых индексов через pg_stat_user_indexes')
    c.q("""DROP INDEX idx_spare_part_manufacturer_unused;

SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan
FROM pg_stat_user_indexes
WHERE relname = 'spare_part'
ORDER BY idx_scan ASC, indexrelname;""", cap='удаление неиспользуемого индекса')
    c.run('ALTER TABLE spare_part RESET (autovacuum_enabled);')
    c.add_sql('ALTER TABLE spare_part RESET (autovacuum_enabled);')

    c.h('Вывод по практической работе:')
    c.p('В ходе выполнения практической работы на базе данных сети автосервисов, наполненной 20 000+ строками в '
        'ключевых таблицах, освоено профилирование запросов с помощью EXPLAIN (ANALYZE, BUFFERS). Созданы и '
        'проверены простые, составные, частичные индексы B-Tree и индексы по выражению, специализированные индексы '
        'Hash и GiST для сетевых адресов, BRIN для временных рядов, GIN для JSONB, а также покрывающий индекс с '
        'INCLUDE. Для каждого сценария зафиксированы планы «до» и «после» и сравнительные метрики. Отработаны '
        'операции обслуживания: актуализация статистики ANALYZE, физическая кластеризация CLUSTER, VACUUM и поиск '
        'неиспользуемых индексов через pg_stat_user_indexes.')
