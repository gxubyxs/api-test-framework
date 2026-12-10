-- test_db：框架落库校验依赖的表（可反复执行）
--
-- 执行：
--   先跑一次 sql/00_create_user.sql 建库建账号，然后：
--   mysql -u root -p --default-character-set=utf8mb4 < sql/01_init_framework_db.sql
--
-- 建完之后，common/db.py 的默认配置（test_user / change_me / test_db）无需修改即可连上，
-- testcases 里带 expected.db_check 的用例会从 skipped 变成真正执行。
--
-- 注意：MySQL 5.5 的 DATETIME 不支持 DEFAULT CURRENT_TIMESTAMP（5.6.5+ 才有），
-- 这里必须用 TIMESTAMP，否则报 ERROR 1067 Invalid default value。

USE test_db;

DROP TABLE IF EXISTS users;
CREATE TABLE users (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username   VARCHAR(32)  NOT NULL,
  password   VARCHAR(64)  NOT NULL,
  email      VARCHAR(128) DEFAULT NULL,
  status     TINYINT      NOT NULL DEFAULT 1 COMMENT '1 正常 0 禁用',
  created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- mock 服务预置的账号，登录类用例依赖它
INSERT INTO users (username, password, email, status)
VALUES ('tester01', 'pass1234', 'tester01@example.com', 1);

SELECT id, username, email, status, created_at FROM users;
