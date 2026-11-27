SELECT *
FROM game_project AS gp
INNER JOIN build_version AS bv 
  ON gp.id = bv.game_project_id;
  ---------------------------------
  SELECT 
  e.login AS employee_login,
  COUNT(t.id) AS task_count
FROM employee AS e
LEFT JOIN task AS t 
  ON e.id = t.employee_id
GROUP BY e.login
ORDER BY task_count DESC;
-----------------------------------
SELECT 
  c.nickname, 
  c.email
FROM purchase AS p
RIGHT JOIN client AS c 
  ON p.client_id = c.id
WHERE p.id IS NULL;
-----------------------------------
SELECT 
  ts.name AS status_name, 
  COUNT(t.id) AS total_tasks
FROM task_status AS ts
FULL JOIN task AS t 
  ON ts.id = t.task_status_id
GROUP BY ts.name
ORDER BY total_tasks DESC;
----------------------------------
SELECT 
  gp.name AS game_name, 
  ds.name AS store_name
FROM game_project AS gp
CROSS JOIN digital_store AS ds;
---------------------------------
SELECT 
  t1.title AS task_1,
  t2.title AS task_2,
  ts.name AS status_name
FROM task AS t1
JOIN task AS t2 
  ON t1.task_status_id = t2.task_status_id 
  AND t1.id < t2.id
JOIN task_status AS ts 
  ON t1.task_status_id = ts.id
ORDER BY status_name;
  ----------------------------------
SELECT 
  c.nickname AS client_name,
  p.purchase_date,
  gp.name AS game_purchased,
  pi.price
FROM client AS c
JOIN purchase AS p 
  ON c.id = p.client_id
JOIN purchase_item AS pi 
  ON p.id = pi.purchase_id
JOIN game_project AS gp 
  ON pi.game_project_id = gp.id
ORDER BY p.purchase_date DESC;
-------------------------------------
SELECT 
  nickname AS user_identifier, 
  'Client' AS account_type
FROM client
UNION
SELECT 
  login AS user_identifier, 
  'Employee' AS account_type
FROM employee
ORDER BY user_identifier;
----------------------------------------
SELECT game_project_id 
FROM task
INTERSECT
SELECT game_project_id 
FROM asset;
----------------------------------------
SELECT employee_id 
FROM task
EXCEPT
SELECT employee_id 
FROM bug_report;
----------------------------------------
