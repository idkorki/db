SELECT *
FROM car_brand AS cb
INNER JOIN car AS c
  ON cb.id = c.brand_id;
------------------------------------------------------------------------------------------
SELECT
  e.login AS employee_login,
  COUNT(ro.id) AS orders_count
FROM employee AS e
LEFT JOIN repair_order AS ro
  ON e.id = ro.master_id
GROUP BY e.login
ORDER BY orders_count DESC;
------------------------------------------------------------------------------------------
SELECT
  cl.last_name,
  cl.first_name,
  cl.phone
FROM car AS c
RIGHT JOIN client AS cl
  ON c.client_id = cl.id
WHERE c.id IS NULL;
------------------------------------------------------------------------------------------
SELECT
  os.name AS status_name,
  COUNT(ro.id) AS total_orders
FROM order_status AS os
FULL JOIN repair_order AS ro
  ON os.id = ro.status_id
GROUP BY os.name
ORDER BY total_orders DESC;
------------------------------------------------------------------------------------------
SELECT
  s.name AS service_name,
  pm.name AS payment_method,
  s.base_price,
  ROUND(s.base_price * (1 - pm.fee_percent / 100), 2) AS net_income
FROM service AS s
CROSS JOIN payment_method AS pm
ORDER BY s.name, pm.name;
------------------------------------------------------------------------------------------
SELECT
  (e1.name).last_name AS employee_1,
  (e2.name).last_name AS employee_2,
  sc.name AS center_name
FROM employee AS e1
JOIN employee AS e2
  ON e1.center_id = e2.center_id
  AND e1.id < e2.id
JOIN service_center AS sc
  ON e1.center_id = sc.id
ORDER BY center_name;
------------------------------------------------------------------------------------------
SELECT
  cl.last_name AS client,
  c.plate_number,
  ro.created_at,
  s.name AS service_name,
  os.price
FROM client AS cl
JOIN car AS c
  ON cl.id = c.client_id
JOIN repair_order AS ro
  ON c.id = ro.car_id
JOIN order_service AS os
  ON ro.id = os.order_id
JOIN service AS s
  ON os.service_id = s.id
ORDER BY ro.created_at DESC;
------------------------------------------------------------------------------------------
SELECT
  email AS user_identifier,
  'Клиент' AS account_type
FROM client
UNION
SELECT
  login AS user_identifier,
  'Сотрудник' AS account_type
FROM employee
ORDER BY account_type, user_identifier;
------------------------------------------------------------------------------------------
SELECT center_id
FROM repair_order
INTERSECT
SELECT center_id
FROM spare_part
ORDER BY center_id;
------------------------------------------------------------------------------------------
SELECT master_id
FROM repair_order
EXCEPT
SELECT master_id
FROM review
ORDER BY master_id;
------------------------------------------------------------------------------------------
