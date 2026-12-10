-- 一次性运维动作：建测试账号并授权（需要 root 执行）
--
-- 执行：
--   mysql -u root -p --default-character-set=utf8mb4 < sql/00_create_user.sql
--
-- 只跑一次。重复执行会报 ERROR 1396 (CREATE USER 用户已存在)，属于预期，
-- 因为 MySQL 5.5 不支持 CREATE USER IF NOT EXISTS（5.7.6+ 才有）。
--
-- 权限只授到 test_db 和 sql_practice 两个库。这台机器若已有业务库（例如禅道
-- 自带的 zentao / zentaopro 就在同一个实例里），test_user 访问它们会被直接拒绝，
-- 这是刻意的隔离。

CREATE DATABASE IF NOT EXISTS test_db
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS sql_practice
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER 'test_user'@'localhost' IDENTIFIED BY 'change_me';
CREATE USER 'test_user'@'127.0.0.1' IDENTIFIED BY 'change_me';

GRANT ALL PRIVILEGES ON test_db.*      TO 'test_user'@'localhost';
GRANT ALL PRIVILEGES ON test_db.*      TO 'test_user'@'127.0.0.1';
GRANT ALL PRIVILEGES ON sql_practice.* TO 'test_user'@'localhost';
GRANT ALL PRIVILEGES ON sql_practice.* TO 'test_user'@'127.0.0.1';
FLUSH PRIVILEGES;

SELECT user, host FROM mysql.user WHERE user = 'test_user';
