import lib

SQL_FILE = 'Praktika5.sql'
DOC_NAME = 'БД5'
FIG_STYLE = 'fig'


def interleave(c, steps, show_conn='main'):
    """Пошаговое выполнение операторов в двух окнах (соединениях).
    Возвращает Result с результатами окна show_conn."""
    res = lib.Result()
    for conn, sql in steps:
        r = c.R.run(sql, conn)
        if conn == show_conn:
            res.items += r.items
            res.notices += r.notices
    return res


def build(c):
    c.h('Цель работы:')
    c.p('Работа направлена на формирование у студентов углубленных навыков работы с объектами баз данных в СУБД '
        'PostgreSQL, смещая акцент от прямого манипулирования данными к созданию переиспользуемых логических '
        'конструкций и безопасному управлению транзакциями. По завершении работы студент должен уметь:')
    c.bullets([
        'Понимать различия между пользовательскими функциями (Functions) и хранимыми процедурами (Stored '
        'Procedures), а также сценарии их применения.',
        'Создавать пользовательские функции для инкапсуляции вычислений и возврата скалярных или табличных '
        'значений.',
        'Создавать хранимые процедуры для инкапсуляции бизнес-логики и выполнения последовательности '
        'DML-операций.',
        'Использовать процедурный язык PL/pgSQL: объявление переменных, условную логику (IF...THEN...ELSE) и '
        'генерацию пользовательских исключений (RAISE EXCEPTION).',
        'Корректно вызывать хранимые процедуры с помощью команды CALL и интерпретировать их результаты, включая '
        'обработку возвращаемых ошибок.',
        'Использовать команды BEGIN, COMMIT и ROLLBACK для обеспечения атомарности операций.',
        'Моделировать аномалии параллельного доступа («Грязное чтение», «Неповторяемое чтение», «Фантомное '
        'чтение») и устранять их с помощью уровней изоляции транзакций.',
    ])

    c.h('Задание 1:')
    c.p('**Функция 1:** составим функцию, которая считает общую выручку конкретного сервисного центра и '
        'возвращает скалярное значение.')
    c.q("""CREATE OR REPLACE FUNCTION get_center_revenue(
    p_center_id INT
)
RETURNS NUMERIC AS $$
DECLARE
    v_revenue NUMERIC;
BEGIN
    SELECT COALESCE(SUM(p.amount), 0)
    INTO v_revenue
    FROM payment p
    JOIN repair_order ro ON ro.id = p.order_id
    WHERE ro.center_id = p_center_id;

    RETURN v_revenue;
END;
$$ LANGUAGE plpgsql;

-- Проверка:
SELECT get_center_revenue(1) AS "Выручка центра с ID 1";""", cap='код запроса и результат')

    c.p('**Функция 2:** составим функцию для получения данных профиля клиента при помощи OUT-параметров. Функция '
        'выводит ФИО, телефон и признак нахождения в «чёрном списке»; если клиент не найден – выдаёт '
        'предупреждение.')
    c.q("""CREATE OR REPLACE FUNCTION get_client_details(
    p_client_id INT,
    OUT p_full_name VARCHAR,
    OUT p_phone VARCHAR,
    OUT p_is_blacklisted BOOLEAN
) AS $$
BEGIN
    SELECT last_name || ' ' || first_name, phone, is_blacklisted
    INTO p_full_name, p_phone, p_is_blacklisted
    FROM client
    WHERE id = p_client_id;

    IF NOT FOUND THEN
        RAISE WARNING 'Клиент с ID = % не найден', p_client_id;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Проверка:
SELECT * FROM get_client_details(3);""", cap='код запроса и результат')

    c.p('**Функция 3:** составим табличную функцию для вывода истории обслуживания конкретного автомобиля.')
    c.q("""CREATE OR REPLACE FUNCTION get_car_service_history(
    p_car_id INT
)
RETURNS TABLE (
    order_date TIMESTAMPTZ,
    service_name VARCHAR,
    price NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        ro.created_at,
        s.name,
        os.price
    FROM repair_order ro
        JOIN order_service os ON ro.id = os.order_id
        JOIN service s ON os.service_id = s.id
    WHERE ro.car_id = p_car_id
    ORDER BY ro.created_at DESC;
END;
$$ LANGUAGE plpgsql;

-- Проверка:
SELECT * FROM get_car_service_history(1);""", cap='код запроса и его результат')

    c.h('Задание 2:')
    c.p('Бизнес-логика: процедура приёма автомобиля в ремонт. Процедура проверяет, существует ли автомобиль и не '
        'находится ли его владелец в «чёрном списке», затем создаёт заказ-наряд и добавляет в него первую услугу '
        'по базовой цене. Используется пессимистичная блокировка строки клиента FOR UPDATE, чтобы параллельная '
        'транзакция не могла одновременно изменить статус клиента (состояние гонки).')
    c.q("""CREATE OR REPLACE PROCEDURE register_repair_order(
    p_car_id INT,
    p_center_id INT,
    p_master_id INT,
    p_service_id INT
)
LANGUAGE plpgsql AS $$
DECLARE
    v_client_id INT;
    v_is_blacklisted BOOLEAN;
    v_price NUMERIC;
    v_order_id INT;
BEGIN
    SELECT cl.id, cl.is_blacklisted
    INTO v_client_id, v_is_blacklisted
    FROM car c
    JOIN client cl ON cl.id = c.client_id
    WHERE c.id = p_car_id
    FOR UPDATE OF cl;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ошибка: автомобиль с ID % не найден', p_car_id;
    END IF;

    IF v_is_blacklisted THEN
        RAISE EXCEPTION 'Ошибка: владелец автомобиля (клиент ID %) в чёрном списке, приём запрещён', v_client_id;
    END IF;

    SELECT base_price INTO v_price FROM service WHERE id = p_service_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ошибка: услуга с ID % не найдена', p_service_id;
    END IF;

    INSERT INTO repair_order (created_at, car_id, center_id, master_id, status_id)
    VALUES (CURRENT_TIMESTAMP, p_car_id, p_center_id, p_master_id, 1)
    RETURNING id INTO v_order_id;

    INSERT INTO order_service (order_id, service_id, price)
    VALUES (v_order_id, p_service_id, v_price);

    RAISE NOTICE 'Заказ-наряд № % для автомобиля % оформлен, стоимость работ: %', v_order_id, p_car_id, v_price;
END;
$$;""", cap_code='код процедуры')
    c.p('Вызовем процедуру для трёх случаев: успешное оформление заказа, попытка принять автомобиль клиента из '
        '«чёрного списка» и обращение к несуществующему автомобилю:')
    c.q("""-- Успешный приём: автомобиль 8 (Renault Duster), центр 1, мастер 3, услуга «Замена масла»
CALL register_repair_order(8, 1, 3, 1);""", cap='успешный вызов процедуры')
    c.q("""-- Автомобиль 3 принадлежит клиенту Попову, который находится в чёрном списке
CALL register_repair_order(3, 2, 5, 10);""", cap='вызов процедуры для клиента из «чёрного списка»')
    c.q("""-- Несуществующий автомобиль
CALL register_repair_order(999, 1, 3, 1);""", cap='вызов процедуры для несуществующего автомобиля')
    c.q("""SELECT ro.id, ro.created_at, ro.car_id, ro.status_id, os.service_id, os.price
FROM repair_order ro
JOIN order_service os ON os.order_id = ro.id
ORDER BY ro.id DESC
LIMIT 3;""", cap='проверка: в базе появился только один новый заказ-наряд')

    c.h('Задание 3:')
    c.p('Бизнес-операция «Перенос работы между заказ-нарядами»: развал-схождение, ошибочно добавленное в '
        'заказ-наряд №15, нужно перенести в заказ-наряд №13. Удаление из одного заказа и добавление в другой '
        'должны выполниться атомарно – либо обе операции, либо ни одной.')
    c.q("""SELECT order_id, service_id, price
FROM order_service
WHERE order_id IN (13, 15)
ORDER BY order_id, service_id;""", cap='состав заказ-нарядов №13 и №15 до переноса')
    c.q("""BEGIN;

DELETE FROM order_service
WHERE order_id = 15 AND service_id = 12;

INSERT INTO order_service (order_id, service_id, price)
VALUES (13, 12, 2800.00);

COMMIT;

SELECT order_id, service_id, price
FROM order_service
WHERE order_id IN (13, 15)
ORDER BY order_id, service_id;""", cap='код атомарных операций DELETE и INSERT и результат изменений')

    c.h('Задание 4:')
    c.p('Смоделируем нарушение ограничения целостности внутри транзакции. Обновим телефон существующему клиенту '
        '(успешная операция), а затем попытаемся добавить нового клиента, указав email, который уже занят '
        '(alex.smirnov@mail.ru). Это вызовет ошибку уникальности (UNIQUE constraint), после чего выполняется '
        'откат – изменение телефона также отменяется.')
    c.q("""BEGIN;

UPDATE client SET phone = '+79160000002' WHERE id = 2;

INSERT INTO client (last_name, first_name, phone, email, registration_date, is_blacklisted)
VALUES ('Новый', 'Клиент', '+79160000099', 'alex.smirnov@mail.ru', CURRENT_DATE, false);

ROLLBACK;

SELECT id, last_name, phone, email FROM client WHERE id = 2;""",
        cap='код выполнения транзакции с откатом и результат', cont=True)
    c.p('Ошибка уникальности перевела транзакцию в состояние «aborted», команда ROLLBACK отменила все её '
        'изменения – телефон клиента с id = 2 остался прежним (+79161234502).')

    c.h('Задание 5:')
    c.p('В рамках задания 5 необходимо продемонстрировать три аномалии параллельного доступа в PostgreSQL, '
        'описать причину и пути решения. Эксперименты выполняются в двух окнах редактора DBeaver (две '
        'независимые сессии); шаги выполняются строго в указанном в комментариях порядке.')

    c.p('**Грязное чтение (Dirty Read).** Стоит сразу отметить, что Dirty Read невозможен в PostgreSQL '
        'архитектурно: даже при явном указании уровня READ UNCOMMITTED он работает как READ COMMITTED. '
        'Продемонстрируем это:')
    w1 = """-- Окно 1
BEGIN;                                                            -- шаг 1
UPDATE client SET last_name = 'Грязный_Клиент' WHERE id = 1;      -- шаг 2
-- ... транзакция не зафиксирована, выполняется шаг 3 в окне 2 ...
ROLLBACK;                                                         -- шаг 4"""
    w2 = """-- Окно 2
BEGIN ISOLATION LEVEL READ UNCOMMITTED;                           -- шаг 3
SELECT id, last_name FROM client WHERE id = 1;
COMMIT;"""
    c.code(w1, 'транзакция 1 (окно 1)', title='Window-1')
    c.code(w2, 'транзакция 2 (окно 2)', title='Window-2')
    res = interleave(c, [
        ('main', "BEGIN; UPDATE client SET last_name = 'Грязный_Клиент' WHERE id = 1;"),
        ('win2', 'BEGIN ISOLATION LEVEL READ UNCOMMITTED; SELECT id, last_name FROM client WHERE id = 1; COMMIT;'),
        ('main', 'ROLLBACK;'),
    ], show_conn='win2')
    c.result(res, 'окно 2 видит только зафиксированное значение – фамилия осталась прежней')

    c.p('**Неповторяемое чтение (Non-repeatable Read).** Суть проблемы: если во время работы транзакции другая '
        'транзакция выполнит и зафиксирует UPDATE, два одинаковых чтения в рамках первой транзакции вернут разные '
        'данные. На уровне READ COMMITTED (по умолчанию) каждый оператор видит свой снимок данных:')
    c.run("UPDATE service_center SET address = 'Дмитровское ш., 89' WHERE id = 1;")
    w1 = """-- Окно 1 (уровень по умолчанию READ COMMITTED)
BEGIN;                                                            -- шаг 1
SELECT address FROM service_center WHERE id = 1;                  -- шаг 2
-- ... в это время выполняется шаг 3 в окне 2 ...
SELECT address FROM service_center WHERE id = 1;                  -- шаг 4
COMMIT;"""
    w2 = """-- Окно 2
UPDATE service_center SET address = 'Дмитровское ш., 91' WHERE id = 1;   -- шаг 3 (автокоммит)"""
    c.code(w1 + '\n\n' + w2, 'код двух окон', title='Window-1 / Window-2')
    res = interleave(c, [
        ('main', 'BEGIN; SELECT address FROM service_center WHERE id = 1;'),
        ('win2', "UPDATE service_center SET address = 'Дмитровское ш., 91' WHERE id = 1;"),
        ('main', 'SELECT address FROM service_center WHERE id = 1; COMMIT;'),
    ])
    c.result(res, 'Non-repeatable read: два чтения в одной транзакции вернули разные адреса', show='grids')
    c.p('Аномалия воспроизведена. Для борьбы с ней (и с её производной – потерянным обновлением) нужно повысить '
        'уровень изоляции до REPEATABLE READ: транзакция получает снимок данных в момент первого запроса и '
        'использует только его до завершения. Повторим эксперимент, предварительно вернув исходный адрес:')
    c.run("UPDATE service_center SET address = 'Дмитровское ш., 89' WHERE id = 1;")
    w1 = """-- Окно 1
BEGIN ISOLATION LEVEL REPEATABLE READ;                            -- шаг 1
SELECT address FROM service_center WHERE id = 1;                  -- шаг 2
-- ... шаг 3 в окне 2: UPDATE ... 'Дмитровское ш., 91' ...
SELECT address FROM service_center WHERE id = 1;                  -- шаг 4
COMMIT;"""
    c.code(w1, 'повторный эксперимент с повышением уровня изоляции', title='Window-1')
    res = interleave(c, [
        ('main', 'BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT address FROM service_center WHERE id = 1;'),
        ('win2', "UPDATE service_center SET address = 'Дмитровское ш., 91' WHERE id = 1;"),
        ('main', 'SELECT address FROM service_center WHERE id = 1; COMMIT;'),
    ])
    c.result(res, 'REPEATABLE READ: оба чтения вернули одинаковое значение', show='grids')
    c.run("UPDATE service_center SET address = 'Дмитровское ш., 89' WHERE id = 1;")

    c.p('**Фантомное чтение (Phantom Read).** Суть проблемы: если во время работы транзакции другая транзакция '
        'вставит (INSERT) или удалит (DELETE) строки, удовлетворяющие условию выборки, повторный агрегирующий '
        'запрос первой транзакции вернёт другое количество строк.')
    w1 = """-- Окно 1 (READ COMMITTED)
BEGIN;                                                            -- шаг 1
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 2
-- ... шаг 3 в окне 2 ...
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 4
COMMIT;"""
    w2 = """-- Окно 2
BEGIN;                                                            -- шаг 3
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 6, 'Фантомный отзыв', 4, 2, 5);
COMMIT;"""
    c.code(w1, 'транзакция из окна 1', title='Window-1')
    c.code(w2, 'транзакция из окна 2', title='Window-2')
    res = interleave(c, [
        ('main', 'BEGIN; SELECT COUNT(*) AS reviews_count FROM review;'),
        ('win2', w2),
        ('main', 'SELECT COUNT(*) AS reviews_count FROM review; COMMIT;'),
    ])
    n1 = res.grids[0]['rows'][0][0]; n2 = res.grids[1]['rows'][0][0]
    c.result(res, 'результат транзакции 1: появилась «фантомная» строка', show='grids')
    c.p(f'Проблема обнаружена: при первом чтении агрегирующая функция нашла {n1} записей, а при втором в рамках '
        f'той же транзакции – уже {n2}. В процесс внедрилась другая транзакция, которая успела зафиксироваться, '
        'а первая транзакция «молча» прочитала новый результат.')
    c.p('Решение – установка уровня SERIALIZABLE. На этом уровне PostgreSQL работает со снимком данных и '
        'дополнительно отслеживает зависимости чтения/записи (оптимистичная блокировка SSI): транзакция не видит '
        'чужих вставок, а при конфликте одна из транзакций будет прервана с ошибкой сериализации.')
    w1 = """-- Окно 1
BEGIN ISOLATION LEVEL SERIALIZABLE;                               -- шаг 1
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 2
-- ... шаг 3 в окне 2: INSERT 'Фантомный отзыв 2' + COMMIT ...
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 4
COMMIT;"""
    w2b = w2.replace("'Фантомный отзыв'", "'Фантомный отзыв 2'")
    c.code(w1, 'установка уровня изоляции SERIALIZABLE', title='Window-1')
    res = interleave(c, [
        ('main', 'BEGIN ISOLATION LEVEL SERIALIZABLE; SELECT COUNT(*) AS reviews_count FROM review;'),
        ('win2', w2b),
        ('main', 'SELECT COUNT(*) AS reviews_count FROM review; COMMIT;'),
    ])
    c.result(res, 'SERIALIZABLE: оба чтения вернули одинаковое количество строк', show='grids')
    c.add_sql('-- Задание 5: эксперименты с аномалиями выполняются в двух окнах, см. отчёт\n' +
              "BEGIN ISOLATION LEVEL REPEATABLE READ;\nSELECT address FROM service_center WHERE id = 1;\n"
              "SELECT address FROM service_center WHERE id = 1;\nCOMMIT;")
    c.add_sql("BEGIN ISOLATION LEVEL SERIALIZABLE;\nSELECT COUNT(*) FROM review;\nSELECT COUNT(*) FROM review;\nCOMMIT;")

    c.h('Вывод по практической работе:')
    c.p('В результате выполнения практической работы достигнуты поставленные цели и решены все пять задач, '
        'адаптированных под предметную область сети автосервисов. Созданы скалярная, OUT- и табличная '
        'пользовательские функции, а также хранимая процедура приёма автомобиля в ремонт с проверками и '
        'пользовательскими исключениями. Освоено ручное управление транзакциями для соблюдения принципов ACID: '
        'атомарный перенос работы между заказ-нарядами и откат при нарушении ограничения уникальности. '
        'Дополнительно изучены механизмы конкурентного доступа в PostgreSQL: смоделированы аномалии '
        'неповторяемого и фантомного чтения и показано их устранение уровнями изоляции REPEATABLE READ и '
        'SERIALIZABLE, а также невозможность грязного чтения в PostgreSQL.')
