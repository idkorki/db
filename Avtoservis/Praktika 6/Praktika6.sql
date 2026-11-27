CREATE TABLE client_audit_log (
    log_id BIGSERIAL PRIMARY KEY,
    client_id INT NOT NULL,
    old_blacklist_status BOOLEAN,
    new_blacklist_status BOOLEAN,
    changed_at TIMESTAMP DEFAULT NOW(),
    changed_by VARCHAR(64) DEFAULT CURRENT_USER
);
------------------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION log_client_blacklist_status() RETURNS TRIGGER AS $$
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
FOR EACH ROW EXECUTE FUNCTION log_client_blacklist_status();
------------------------------------------------------------------------------------------
UPDATE client SET is_blacklisted = true WHERE id = 6;
UPDATE client SET phone = '+79161234566' WHERE id = 5;

SELECT * FROM client_audit_log ORDER BY changed_at DESC;
------------------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION validate_review_insertion() RETURNS TRIGGER AS $$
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
FOR EACH ROW EXECUTE FUNCTION validate_review_insertion();
------------------------------------------------------------------------------------------
-- Клиент 7 находится в чёрном списке
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 10, 'Пытаюсь оставить отзыв из чёрного списка', 7, 4, 8);
------------------------------------------------------------------------------------------
-- Клиент 11 никогда не обслуживался в центре 3
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 1, 'Накрутка отзыва конкуренту', 11, 3, 6);
------------------------------------------------------------------------------------------
-- Корректный отзыв: клиент 8 обслуживался в центре 1
INSERT INTO review (created_at, rating, text, client_id, center_id, master_id)
VALUES (CURRENT_TIMESTAMP, 9, 'Повторно обратился – снова всё отлично', 8, 1, 3)
RETURNING id, client_id, center_id, rating;
------------------------------------------------------------------------------------------
CREATE TABLE center_revenue_stats (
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
FOR EACH ROW EXECUTE FUNCTION update_center_revenue_stats();
------------------------------------------------------------------------------------------
SELECT * FROM center_revenue_stats WHERE center_id = 3;
------------------------------------------------------------------------------------------
-- Доплата 5000 по заказ-наряду №13 (центр 3)
INSERT INTO payment (payment_date, amount, order_id, method_id)
VALUES (CURRENT_TIMESTAMP, 5000.00, 13, 3);

-- Проверяем начисление
SELECT * FROM center_revenue_stats WHERE center_id = 3;
------------------------------------------------------------------------------------------
-- Отменяем платёж
DELETE FROM payment WHERE order_id = 13 AND amount = 5000.00 AND method_id = 3;

-- Проверяем списание
SELECT * FROM center_revenue_stats WHERE center_id = 3;
------------------------------------------------------------------------------------------
DO $$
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
$$ LANGUAGE plpgsql;
------------------------------------------------------------------------------------------
DO $$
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

SELECT * FROM client_loyalty_status;
------------------------------------------------------------------------------------------
