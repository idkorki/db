CREATE TABLE client_audit_log (
    log_id BIGSERIAL PRIMARY KEY,
    client_id INT NOT NULL,
    old_ban_status BOOLEAN,
    new_ban_status BOOLEAN,
    changed_at TIMESTAMP DEFAULT NOW(),
    changed_by VARCHAR(64) DEFAULT CURRENT_USER
);
---------------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION log_client_ban_status() RETURNS TRIGGER AS $$
BEGIN
    IF OLD.is_banned IS DISTINCT FROM NEW.is_banned THEN
        INSERT INTO client_audit_log (client_id, old_ban_status, new_ban_status)
        VALUES (OLD.id, OLD.is_banned, NEW.is_banned);
        
        RAISE NOTICE 'Статус блокировки клиента % изменён с % на %', NEW.id, OLD.is_banned, NEW.is_banned;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_log_client_ban_status
AFTER UPDATE ON client
FOR EACH ROW EXECUTE FUNCTION log_client_ban_status();
---------------------------------------------------------------------------------------
UPDATE client SET is_banned = true WHERE id = 2;

SELECT * FROM client_audit_log ORDER BY changed_at DESC;
---------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION validate_review_insertion() RETURNS TRIGGER AS $$
DECLARE
    v_is_banned BOOLEAN;
BEGIN
    SELECT is_banned INTO v_is_banned FROM client WHERE id = NEW.client_id;
    
    IF v_is_banned THEN
        RAISE EXCEPTION 'Невозможно оставить отзыв: клиент с ID = % заблокирован', NEW.client_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_review_insertion
BEFORE INSERT ON review
FOR EACH ROW EXECUTE FUNCTION validate_review_insertion();
---------------------------------------------------------------------------------------
INSERT INTO review (date, rating, text, digital_store_id, game_project_id, client_id)
VALUES (CURRENT_TIMESTAMP, 10, 'Пытаюсь обойти бан', 1, 1, 3);

INSERT INTO review (date, rating, text, digital_store_id, game_project_id, client_id)
VALUES (CURRENT_TIMESTAMP, 10, 'Отличная игра', 1, 1, 1);
---------------------------------------------------------------------------------------
CREATE TABLE game_sales_stats (
    game_project_id INT PRIMARY KEY,
    total_copies_sold INT DEFAULT 0,
    total_revenue NUMERIC(12, 2) DEFAULT 0,
    last_updated TIMESTAMP DEFAULT NOW()
);
INSERT INTO game_sales_stats (game_project_id) SELECT id FROM game_project;

CREATE OR REPLACE FUNCTION update_game_sales_stats() RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'INSERT') THEN
        UPDATE game_sales_stats
        SET total_copies_sold = total_copies_sold + 1,
            total_revenue = total_revenue + NEW.price,
            last_updated = NOW()
        WHERE game_project_id = NEW.game_project_id;
        RETURN NEW;
    ELSIF (TG_OP = 'DELETE') THEN
        UPDATE game_sales_stats
        SET total_copies_sold = total_copies_sold - 1,
            total_revenue = total_revenue - OLD.price,
            last_updated = NOW()
        WHERE game_project_id = OLD.game_project_id;
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_update_game_sales
AFTER INSERT OR DELETE ON purchase_item
FOR EACH ROW EXECUTE FUNCTION update_game_sales_stats();
---------------------------------------------------------------------------------------
-- Добавляем тестовую покупку игры с id = 1 в чек с id = 5 (цена 500)
INSERT INTO purchase_item (purchase_id, game_project_id, price) VALUES (5, 1, 500.00);

-- Проверяем начисление
SELECT * FROM game_sales_stats WHERE game_project_id = 1;

-- Удаляем покупку
DELETE FROM purchase_item WHERE purchase_id = 5 AND game_project_id = 1;

-- Проверяем списание
SELECT * FROM game_sales_stats WHERE game_project_id = 1;
---------------------------------------------------------------------------------------
DO $$
DECLARE
    cur_sales CURSOR FOR
        SELECT pi.purchase_id, gp.name AS game_name, ds.name AS store_name,
               pi.price, ds.commission,
               pi.price * (1 - ds.commission / 100) AS net_revenue
        FROM purchase_item pi
        JOIN purchase p ON pi.purchase_id = p.id
        JOIN digital_store ds ON p.digital_store_id = ds.id
        JOIN game_project gp ON pi.game_project_id = gp.id;
        
    v_record RECORD;
    v_total_net NUMERIC := 0;
BEGIN
    OPEN cur_sales;
    RAISE NOTICE '=== ОТЧЕТ ПО ЧИСТОЙ ПРИБЫЛИ ===';
    
    LOOP
        FETCH cur_sales INTO v_record;
        EXIT WHEN NOT FOUND;
        
        RAISE NOTICE 'Чек #% | Игра: % | Магазин: % (Комиссия %%%) | Цена: % | Чистая прибыль: %', 
            v_record.purchase_id, v_record.game_name, v_record.store_name, v_record.commission, v_record.price, v_record.net_revenue;
            
        v_total_net := v_total_net + v_record.net_revenue;
    END LOOP;
    
    CLOSE cur_sales;
    RAISE NOTICE '=== ИТОГО ЧИСТАЯ ПРИБЫЛЬ: % ===', v_total_net;
END;
$$ LANGUAGE plpgsql;
---------------------------------------------------------------------------------------
DO $$
DECLARE
    v_client RECORD;
    v_status VARCHAR(30);
BEGIN
    CREATE TEMP TABLE IF NOT EXISTS client_loyalty_status (
        client_id INT,
        nickname VARCHAR,
        total_spent NUMERIC,
        loyalty_status VARCHAR
    );
    DELETE FROM client_loyalty_status;

    RAISE NOTICE '=== РАСЧЕТ СТАТУСОВ ИГРОКОВ ===';
    FOR v_client IN
        SELECT c.id, c.nickname, COALESCE(SUM(pi.price), 0) AS total_spent
        FROM client c
        LEFT JOIN purchase p ON c.id = p.client_id
        LEFT JOIN purchase_item pi ON p.id = pi.purchase_id
        GROUP BY c.id, c.nickname
        ORDER BY total_spent DESC
    LOOP
        IF v_client.total_spent >= 5000 THEN v_status := 'WHALE';
        ELSIF v_client.total_spent >= 1500 THEN v_status := 'HARDCORE';
        ELSIF v_client.total_spent > 0 THEN v_status := 'CASUAL';
        ELSE v_status := 'F2P_PLAYER';
        END IF;

        INSERT INTO client_loyalty_status VALUES (v_client.id, v_client.nickname, v_client.total_spent, v_status);
        RAISE NOTICE 'Игрок: % | Потрачено: % | Статус: %', v_client.nickname, v_client.total_spent, v_status;
    END LOOP;
    
    RAISE NOTICE '=== РАСЧЕТ ЗАВЕРШЕН ===';
END;
$$ LANGUAGE plpgsql;

-- Проверка
SELECT * FROM client_loyalty_status;