CREATE OR REPLACE FUNCTION get_game_revenue(
    p_game_id INT
)
RETURNS NUMERIC AS $$
DECLARE
    v_revenue NUMERIC;
BEGIN
    SELECT COALESCE(SUM(pi.price), 0)
    INTO v_revenue
    FROM purchase_item pi
    WHERE pi.game_project_id = p_game_id;
    
    RETURN v_revenue;
END;
$$ LANGUAGE plpgsql;

-- Проверка:
SELECT get_game_revenue(1) AS "Выручка игры с ID 1";
-----------------------------------------------------------------
CREATE OR REPLACE FUNCTION get_client_details(
    p_client_id INT,
    OUT p_nickname VARCHAR,
    OUT p_email VARCHAR,
    OUT p_is_banned BOOLEAN
) AS $$
BEGIN
    SELECT nickname, email, is_banned
    INTO p_nickname, p_email, p_is_banned
    FROM client
    WHERE id = p_client_id;
    
    IF NOT FOUND THEN
        RAISE WARNING 'Клиент с ID = % не найден', p_client_id;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Проверка:
SELECT * FROM get_client_details(1);
-----------------------------------------------------------------
CREATE OR REPLACE FUNCTION get_client_purchase_history(
    p_client_id INT
)
RETURNS TABLE (
    purchase_date TIMESTAMPTZ,
    game_name VARCHAR,
    price NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        p.purchase_date,
        gp.name,
        pi.price
    FROM purchase p
        JOIN purchase_item pi ON p.id = pi.purchase_id
        JOIN game_project gp ON pi.game_project_id = gp.id
    WHERE p.client_id = p_client_id
    ORDER BY p.purchase_date DESC;
END;
$$ LANGUAGE plpgsql;

-- Проверка:
SELECT * FROM get_client_purchase_history(1);
-----------------------------------------------------------------
CREATE OR REPLACE PROCEDURE process_game_purchase(
    p_client_id INT,
    p_game_id INT,
    p_price NUMERIC,
    p_store_id INT
)
LANGUAGE plpgsql AS $$
DECLARE
    v_is_banned BOOLEAN;
    v_new_purchase_id INT;
BEGIN
    SELECT is_banned INTO v_is_banned
    FROM client
    WHERE id = p_client_id
    FOR UPDATE;
        
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ошибка: клиент с ID % не существует', p_client_id;
    END IF;
    
    IF v_is_banned THEN
        RAISE EXCEPTION 'Ошибка: клиент с ID % заблокирован, покупка запрещена', p_client_id;
    END IF;
    
    INSERT INTO purchase (purchase_date, digital_store_id, client_id)
    VALUES (CURRENT_TIMESTAMP, p_store_id, p_client_id)
    RETURNING id INTO v_new_purchase_id;
    
    INSERT INTO purchase_item (purchase_id, game_project_id, price)
    VALUES (v_new_purchase_id, p_game_id, p_price);
    
    RAISE NOTICE 'Покупка % для клиента % успешно оформлена', p_game_id, p_client_id;
END;
$$;
CALL process_game_purchase(1, 2, 1999.00, 1);
------------------------------------------------------------------
BEGIN;

UPDATE client SET nickname = 'CODE80_PRO' WHERE id = 2;

INSERT INTO client (nickname, email, registration_date, is_banned)
VALUES ('New_Player', 'scgenius@mail.ru', CURRENT_DATE, false); 

ROLLBACK;

SELECT id, nickname, email FROM client WHERE id = 2;
------------------------------------------------------------------
BEGIN;
UPDATE client 
SET nickname = 'Грязный_Читер' 
WHERE id = 1;
SELECT pg_sleep(10);
ROLLBACK;
------------------------------------------------------------------
UPDATE game_project SET description = 'Старое описание' WHERE id = 1;
-----------------------------------------------------------------
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT description FROM game_project WHERE id = 1;
SELECT pg_sleep(10);
SELECT description FROM game_project WHERE id = 1;
COMMIT;
------------------------------------------------------------------
BEGIN;
SELECT COUNT(*) FROM review;
SELECT pg_sleep(10);
SELECT COUNT(*) FROM review;
COMMIT;
------------------------------------------------------------------
BEGIN;
INSERT INTO review (date, rating, text, digital_store_id, game_project_id, client_id)
VALUES (CURRENT_TIMESTAMP, 5, 'Фантомный отзыв', 1, 1, 3);
COMMIT;
------------------------------------------------------------------
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM review;
SELECT pg_sleep(10);
SELECT COUNT(*) FROM review;
COMMIT;
------------------------------------------------------------------
