SQL_FILE = 'Praktika6.sql'
DOC_NAME = 'БД6'
FIG_STYLE = 'fig'


def build(c):
    c.h('Цель работы:')
    c.p('Целью данной практической работы является формирование у студентов углубленных практических навыков по '
        'управлению данными и реализации сложной бизнес-логики в СУБД PostgreSQL с использованием триггеров и '
        'курсоров.')
    c.h('По завершении работы студент должен уметь:')
    c.bullets([
        'Реализовывать сложную бизнес-логику и ограничения целостности, которые невозможно определить '
        'декларативными средствами (CHECK, FOREIGN KEY), с помощью триггерных механизмов PostgreSQL.',
        'Создавать триггерные функции на языке PL/pgSQL, управляя ходом выполнения DML-операций через анализ '
        'специальных переменных (NEW, OLD, TG_OP) и возвращаемые значения.',
        'Применять курсоры для итеративной (построчной) обработки результатов SQL-запроса, понимая их жизненный '
        'цикл: объявление (DECLARE), открытие (OPEN), извлечение данных (FETCH) и закрытие (CLOSE).',
        'Писать сложные функции на PL/pgSQL, комбинируя циклы и обработку данных через курсоры.',
    ])

    c.h('Задание 1: Реализация сложной бизнес-логики с помощью триггеров')
    c.h('Задание 1.1: Аудит и логирование (AFTER UPDATE)')
    c.p('Бизнес-правило: при изменении статуса клиента в «чёрном списке» (is_blacklisted) необходимо автоматически '
        'логировать это событие в отдельную таблицу для аудита – с указанием старого и нового значения, времени и '
        'пользователя БД, выполнившего изменение.')
    c.p('Создание таблицы аудита:')
    c.q("""CREATE TABLE client_audit_log (
    log_id BIGSERIAL PRIMARY KEY,
    client_id INT NOT NULL,
    old_blacklist_status BOOLEAN,
    new_blacklist_status BOOLEAN,
    changed_at TIMESTAMP DEFAULT NOW(),
    changed_by VARCHAR(64) DEFAULT CURRENT_USER
);""", cap_code='таблица для аудита изменений статуса клиента')
    c.p('Создадим триггерную функцию и триггер:')
    c.q("""CREATE OR REPLACE FUNCTION log_client_blacklist_status() RETURNS TRIGGER AS $$
BEGIN
    IF OLD.is_blacklisted IS DISTINCT FROM NEW.is_blacklisted THEN
        INSERT INTO client_audit_log (client_id, old_blacklist_status, new_blacklist_status)
        VALUES (OLD.id, OLD.is_blacklisted, NEW.is_blacklisted);

        RAISE NOTICE 'Статус клиента % в чёрном списке изменён с % на %', NEW.id, OLD.is_blacklisted, NEW.is_blacklisted;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_log_client_blacklist_status
AFTER UPDATE ON client
FOR EACH ROW EXECUTE FUNCTION log_client_blacklist_status();""", cap_code='триггерная функция и создание триггера')
    c.p('Тестирование логирования: внесём клиента с id = 6 в «чёрный список» за неоплату и проверим журнал аудита. '
        'Обновление другого поля (телефона) в журнал не попадает:')
    c.q("""UPDATE client SET is_blacklisted = true WHERE id = 6;
UPDATE client SET phone = '+79161234566' WHERE id = 5;

SELECT * FROM client_audit_log ORDER BY changed_at DESC;""", cap='результат работы триггерной функции', show='all')

    c.h('Задание 1.2: Сложная валидация (BEFORE INSERT)')
    c.p('Бизнес-правило: запретить публикацию отзыва, если клиент находится в «чёрном списке», а также если '
        'клиент ни разу не обслуживался в указанном сервисном центре (отзыв без визита).')
    c.q("""CREATE OR REPLACE FUNCTION validate_review_insertion() RETURNS TRIGGER AS $$
DECLARE
    v_is_blacklisted BOOLEAN;
BEGIN
    SELECT is_blacklisted INTO v_is_blacklisted FROM client WHERE id = NEW.client_id;

    IF v_is_blacklisted THEN
        RAISE EXCEPTION 'Невозможно оставить отзыв: клиент с ID = % находится в чёрном списке', NEW.client_id;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM repair_order ro
        JOIN car c ON c.id = ro.car_id
        WHERE c.client_id = NEW.client_id AND ro.center_id = NEW.center_id
    ) THEN
        RAISE EXCEPTION 'Невозможно оставить отзыв: клиент % не обслуживался в центре %', NEW.client_id, NEW.center_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_review_insertion
BEFORE INSERT ON review
FOR EACH ROW EXECUTE FUNCTION validate_review_insertion();""", cap_code='создание валидирующего триггера')
    c.p('Тестирование валидации:')
    c.q("""-- Клиент 7 находится в чёрном списке
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 10, 'Пытаюсь оставить отзыв из чёрного списка', 7, 4, 8);""",
        cap='попытка клиента из «чёрного списка» оставить отзыв – операция прервана', show='error_ok')
    c.q("""-- Клиент 11 никогда не обслуживался в центре 3
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 1, 'Накрутка отзыва конкуренту', 11, 3, 6);""",
        cap='попытка оставить отзыв без визита – операция прервана', show='error_ok')
    c.q("""-- Корректный отзыв: клиент 8 обслуживался в центре 1
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 9, 'Повторно обратился – снова всё отлично', 8, 1, 3)
RETURNING id, client_id, center_id, rating;""", cap='корректный отзыв проходит проверку')

    c.h('Задание 1.3: Поддержание согласованности (AFTER INSERT OR DELETE)')
    c.p('Бизнес-правило: при поступлении оплаты или её отмене (удалении записи) автоматически пересчитывать '
        'общую выручку и количество оплат в таблице статистики по сервисным центрам.')
    c.q("""CREATE TABLE center_revenue_stats (
    center_id INT PRIMARY KEY REFERENCES service_center(id),
    payments_count INT DEFAULT 0,
    total_revenue NUMERIC(12, 2) DEFAULT 0,
    last_updated TIMESTAMP DEFAULT NOW()
);
INSERT INTO center_revenue_stats (center_id, payments_count, total_revenue)
SELECT sc.id, COUNT(p.id), COALESCE(SUM(p.amount), 0)
FROM service_center sc
LEFT JOIN repair_order ro ON ro.center_id = sc.id
LEFT JOIN payment p ON p.order_id = ro.id
GROUP BY sc.id;

CREATE OR REPLACE FUNCTION update_center_revenue_stats() RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'INSERT') THEN
        UPDATE center_revenue_stats
        SET payments_count = payments_count + 1,
            total_revenue = total_revenue + NEW.amount,
            last_updated = NOW()
        WHERE center_id = (SELECT center_id FROM repair_order WHERE id = NEW.order_id);
        RETURN NEW;
    ELSIF (TG_OP = 'DELETE') THEN
        UPDATE center_revenue_stats
        SET payments_count = payments_count - 1,
            total_revenue = total_revenue - OLD.amount,
            last_updated = NOW()
        WHERE center_id = (SELECT center_id FROM repair_order WHERE id = OLD.order_id);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_update_center_revenue
AFTER INSERT OR DELETE ON payment
FOR EACH ROW EXECUTE FUNCTION update_center_revenue_stats();""", cap_code='таблица статистики выручки и триггер')
    c.p('Тестирование автообновления: внесём доплату по заказ-наряду №13 (центр 3), проверим статистику, затем '
        'отменим платёж и проверим списание:')
    c.q("""SELECT * FROM center_revenue_stats WHERE center_id = 3;""", cap='статистика центра 3 до операции')
    c.q("""-- Доплата 5000 по заказ-наряду №13 (центр 3)
INSERT INTO payment (payment_date, amount, order_id, method_id)
VALUES (CURRENT_TIMESTAMP, 5000.00, 13, 3);

-- Проверяем начисление
SELECT * FROM center_revenue_stats WHERE center_id = 3;""", cap='начисление после вставки оплаты')
    c.q("""-- Отменяем платёж
DELETE FROM payment WHERE order_id = 13 AND amount = 5000.00 AND method_id = 3;

-- Проверяем списание
SELECT * FROM center_revenue_stats WHERE center_id = 3;""", cap='списание после удаления оплаты')

    c.h('Задание 2: Использование курсоров')
    c.h('Задание 2.1: Явный курсор (DECLARE / OPEN / FETCH / CLOSE)')
    c.p('Бизнес-задача: рассчитать чистую выручку сервиса по каждой оплате (сумма минус комиссия способа оплаты) '
        'с детальным построчным выводом и итоговой суммой.')
    c.q("""DO $$
DECLARE
    cur_payments CURSOR FOR
        SELECT p.id AS payment_id, sc.name AS center_name, pm.name AS method_name,
               p.amount, pm.fee_percent,
               ROUND(p.amount * (1 - pm.fee_percent / 100), 2) AS net_amount
        FROM payment p
        JOIN repair_order ro ON p.order_id = ro.id
        JOIN service_center sc ON ro.center_id = sc.id
        JOIN payment_method pm ON p.method_id = pm.id
        ORDER BY p.id;

    v_record RECORD;
    v_total_net NUMERIC := 0;
BEGIN
    OPEN cur_payments;
    RAISE NOTICE '=== ОТЧЁТ ПО ЧИСТОЙ ВЫРУЧКЕ ===';

    LOOP
        FETCH cur_payments INTO v_record;
        EXIT WHEN NOT FOUND;

        RAISE NOTICE 'Оплата #% | Центр: % | Способ: % (комиссия % %%) | Сумма: % | Чистыми: %',
            v_record.payment_id, v_record.center_name, v_record.method_name,
            v_record.fee_percent, v_record.amount, v_record.net_amount;

        v_total_net := v_total_net + v_record.net_amount;
    END LOOP;

    CLOSE cur_payments;
    RAISE NOTICE '=== ИТОГО ЧИСТАЯ ВЫРУЧКА: % ===', v_total_net;
END;
$$ LANGUAGE plpgsql;""", cap_code='явный курсор (DECLARE / OPEN / FETCH / CLOSE)', cap_res='расчёт чистой выручки в сообщениях сервера')

    c.h('Задание 2.2: Неявный курсор (цикл FOR...IN)')
    c.p('Бизнес-задача: автоматически присвоить каждому клиенту статус программы лояльности на основе суммы его '
        'оплат: VIP – от 30 000 руб., ПОСТОЯННЫЙ – от 10 000 руб., НОВИЧОК – есть оплаты, БЕЗ ЗАКАЗОВ – оплат нет.')
    c.q("""DO $$
DECLARE
    v_client RECORD;
    v_status VARCHAR(30);
BEGIN
    CREATE TEMP TABLE IF NOT EXISTS client_loyalty_status (
        client_id INT,
        client_name VARCHAR,
        total_paid NUMERIC,
        loyalty_status VARCHAR
    );
    DELETE FROM client_loyalty_status;

    RAISE NOTICE '=== РАСЧЁТ СТАТУСОВ ЛОЯЛЬНОСТИ ===';
    FOR v_client IN
        SELECT cl.id, cl.last_name || ' ' || cl.first_name AS client_name,
               COALESCE(SUM(p.amount), 0) AS total_paid
        FROM client cl
        LEFT JOIN car c ON c.client_id = cl.id
        LEFT JOIN repair_order ro ON ro.car_id = c.id
        LEFT JOIN payment p ON p.order_id = ro.id
        GROUP BY cl.id, client_name
        ORDER BY total_paid DESC
    LOOP
        IF v_client.total_paid >= 30000 THEN v_status := 'VIP';
        ELSIF v_client.total_paid >= 10000 THEN v_status := 'ПОСТОЯННЫЙ';
        ELSIF v_client.total_paid > 0 THEN v_status := 'НОВИЧОК';
        ELSE v_status := 'БЕЗ ЗАКАЗОВ';
        END IF;

        INSERT INTO client_loyalty_status VALUES (v_client.id, v_client.client_name, v_client.total_paid, v_status);
        RAISE NOTICE 'Клиент: % | Оплачено: % | Статус: %', v_client.client_name, v_client.total_paid, v_status;
    END LOOP;

    RAISE NOTICE '=== РАСЧЁТ ЗАВЕРШЁН ===';
END;
$$ LANGUAGE plpgsql;

SELECT * FROM client_loyalty_status;""", cap_code='создание неявного курсора', cap_res='результат в сообщениях сервера и итоговая таблица', show='all')

    c.h('Вывод по практической работе:')
    c.p('В ходе выполнения практической работы достигнуты все поставленные цели и решены обе предложенные задачи. '
        'Разработаны триггеры трёх типов: аудита изменения статуса клиента (AFTER UPDATE), валидации отзывов с '
        'проверкой «чёрного списка» и факта обслуживания (BEFORE INSERT) и поддержания согласованности '
        'статистики выручки сервисных центров (AFTER INSERT OR DELETE). Кроме того, приобретён опыт итеративной '
        'обработки результатов запросов с использованием явного курсора (расчёт чистой выручки за вычетом '
        'комиссий) и неявного курсора FOR...IN (присвоение статусов программы лояльности).')
