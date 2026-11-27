CREATE OR REPLACE FUNCTION get_center_revenue(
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
SELECT get_center_revenue(1) AS "Выручка центра с ID 1";
------------------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION get_client_details(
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
SELECT * FROM get_client_details(3);
------------------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION get_car_service_history(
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
SELECT * FROM get_car_service_history(1);
------------------------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE register_repair_order(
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
$$;
------------------------------------------------------------------------------------------
-- Успешный приём: автомобиль 8 (Renault Duster), центр 1, мастер 3, услуга «Замена масла»
CALL register_repair_order(8, 1, 3, 1);
------------------------------------------------------------------------------------------
-- Автомобиль 3 принадлежит клиенту Попову, который находится в чёрном списке
CALL register_repair_order(3, 2, 5, 10);
------------------------------------------------------------------------------------------
-- Несуществующий автомобиль
CALL register_repair_order(999, 1, 3, 1);
------------------------------------------------------------------------------------------
SELECT ro.id, ro.created_at, ro.car_id, ro.status_id, os.service_id, os.price
FROM repair_order ro
JOIN order_service os ON os.order_id = ro.id
ORDER BY ro.id DESC
LIMIT 3;
------------------------------------------------------------------------------------------
SELECT order_id, service_id, price
FROM order_service
WHERE order_id IN (13, 15)
ORDER BY order_id, service_id;
------------------------------------------------------------------------------------------
BEGIN;

DELETE FROM order_service
WHERE order_id = 15 AND service_id = 12;

INSERT INTO order_service (order_id, service_id, price)
VALUES (13, 12, 2800.00);

COMMIT;

SELECT order_id, service_id, price
FROM order_service
WHERE order_id IN (13, 15)
ORDER BY order_id, service_id;
------------------------------------------------------------------------------------------
BEGIN;

UPDATE client SET phone = '+79160000002' WHERE id = 2;

INSERT INTO client (last_name, first_name, phone, email, registration_date, is_blacklisted)
VALUES ('Новый', 'Клиент', '+79160000099', 'alex.smirnov@mail.ru', CURRENT_DATE, false);

ROLLBACK;

SELECT id, last_name, phone, email FROM client WHERE id = 2;
------------------------------------------------------------------------------------------
-- Окно 1
BEGIN;                                                            -- шаг 1
UPDATE client SET last_name = 'Грязный_Клиент' WHERE id = 1;      -- шаг 2
-- ... транзакция не зафиксирована, выполняется шаг 3 в окне 2 ...
ROLLBACK;                                                         -- шаг 4
------------------------------------------------------------------------------------------
-- Окно 2
BEGIN ISOLATION LEVEL READ UNCOMMITTED;                           -- шаг 3
SELECT id, last_name FROM client WHERE id = 1;
COMMIT;
------------------------------------------------------------------------------------------
-- Окно 1 (уровень по умолчанию READ COMMITTED)
BEGIN;                                                            -- шаг 1
SELECT address FROM service_center WHERE id = 1;                  -- шаг 2
-- ... в это время выполняется шаг 3 в окне 2 ...
SELECT address FROM service_center WHERE id = 1;                  -- шаг 4
COMMIT;

-- Окно 2
UPDATE service_center SET address = 'Дмитровское ш., 91' WHERE id = 1;   -- шаг 3 (автокоммит)
------------------------------------------------------------------------------------------
-- Окно 1
BEGIN ISOLATION LEVEL REPEATABLE READ;                            -- шаг 1
SELECT address FROM service_center WHERE id = 1;                  -- шаг 2
-- ... шаг 3 в окне 2: UPDATE ... 'Дмитровское ш., 91' ...
SELECT address FROM service_center WHERE id = 1;                  -- шаг 4
COMMIT;
------------------------------------------------------------------------------------------
-- Окно 1 (READ COMMITTED)
BEGIN;                                                            -- шаг 1
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 2
-- ... шаг 3 в окне 2 ...
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 4
COMMIT;
------------------------------------------------------------------------------------------
-- Окно 2
BEGIN;                                                            -- шаг 3
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 6, 'Фантомный отзыв', 4, 2, 5);
COMMIT;
------------------------------------------------------------------------------------------
-- Окно 1
BEGIN ISOLATION LEVEL SERIALIZABLE;                               -- шаг 1
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 2
-- ... шаг 3 в окне 2: INSERT 'Фантомный отзыв 2' + COMMIT ...
SELECT COUNT(*) AS reviews_count FROM review;                     -- шаг 4
COMMIT;
------------------------------------------------------------------------------------------
-- Задание 5: эксперименты с аномалиями выполняются в двух окнах, см. отчёт
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT address FROM service_center WHERE id = 1;
SELECT address FROM service_center WHERE id = 1;
COMMIT;
------------------------------------------------------------------------------------------
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM review;
SELECT COUNT(*) FROM review;
COMMIT;
------------------------------------------------------------------------------------------
