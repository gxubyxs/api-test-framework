-- 练习库：模拟一个最简电商业务
-- 数据里故意埋了 4 类脏数据，用 SQL 才能发现（见 docs/SQL-测试岗速成.md 练习 15-20）
-- 可反复执行：每次重建表并重灌数据

USE sql_practice;

DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username   VARCHAR(32)  NOT NULL,
  city       VARCHAR(32)  NOT NULL,
  status     TINYINT      NOT NULL DEFAULT 1 COMMENT '1 正常 0 注销',
  created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_username (username),
  KEY idx_city (city)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE products (
  id       INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name     VARCHAR(64)   NOT NULL,
  category VARCHAR(32)   NOT NULL,
  price    DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE orders (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id    INT UNSIGNED NOT NULL,
  amount     DECIMAL(10,2) NOT NULL COMMENT '订单总额，业务侧记账用',
  status     VARCHAR(16)  NOT NULL COMMENT 'paid/refunded/pending',
  created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_user (user_id),
  KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE order_items (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  order_id   INT UNSIGNED NOT NULL,
  product_id INT UNSIGNED NOT NULL,
  qty        INT UNSIGNED NOT NULL,
  price      DECIMAL(10,2) NOT NULL COMMENT '下单时单价，不与商品现价联动',
  PRIMARY KEY (id),
  KEY idx_order (order_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO users (id, username, city, status) VALUES
  (1, 'alice', '武汉', 1),
  (2, 'bob',   '北京', 1),
  (3, 'carol', '上海', 1),
  (4, 'dave',  '武汉', 0),
  (5, 'erin',  '深圳', 1);

INSERT INTO products (id, name, category, price) VALUES
  (1, '机械键盘', '外设', 69.00),
  (2, '无线鼠标', '外设', 39.00),
  (3, '显示器',   '显示', 899.00),
  (4, '降噪耳机', '音频', 199.00);

INSERT INTO orders (id, user_id, amount, status, created_at) VALUES
  (101, 1, 177.00, 'paid',     '2026-11-01 10:00:00'),
  (102, 1, 899.00, 'refunded', '2026-11-05 11:30:00'),
  (103, 2, 268.00, 'paid',     '2026-11-06 09:15:00'),
  (104, 3, 500.00, 'paid',     '2026-11-07 20:40:00'),
  (105, 4, 118.00, 'pending',  '2026-11-08 08:05:00');

INSERT INTO order_items (order_id, product_id, qty, price) VALUES
  (101, 1, 2, 69.00),
  (101, 2, 1, 39.00),
  (102, 3, 1, 899.00),
  (103, 4, 1, 199.00),
  (103, 1, 1, 69.00),
  (105, 2, 3, 39.00);

SELECT 'users' AS t, COUNT(*) AS n FROM users
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'orders',   COUNT(*) FROM orders
UNION ALL SELECT 'items',    COUNT(*) FROM order_items;
