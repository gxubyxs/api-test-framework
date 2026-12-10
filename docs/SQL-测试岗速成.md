# SQL 最小集（测试岗）

> 上一轮我把网络排在前面的理由是"启动成本低"，那是错的标准。**SQL 是通用技能：每次笔试都考，每天工作都用，换行业也能带走。** 通用技能优先，这条判断是对的。

---

## 0. 先说清一件事

测试岗要的 SQL 和 DBA 要的 SQL 不是一回事。

- **DBA**：建表、建索引、调优、备份恢复、权限管理
- **测试岗**：**用 SELECT 证明一件事是真的或假的**

你几乎不需要写 DDL（建表建库），但你必须能在 3 分钟内写出一个查询，回答"这个数据到底对不对"。

---

## 1. 测试岗的 SQL 是四种用法

| 用法 | 典型问题 | 核心语句 |
|---|---|---|
| **验落库** | "接口返回 201 说创建成功，数据库里到底有没有？" | `SELECT ... WHERE` |
| **造数据** | "我需要一条已注销的用户来测边界" | `INSERT` / `UPDATE` |
| **查脏数据** | "线上有一批订单金额不对，帮我查出是哪些" | `LEFT JOIN` + `HAVING` |
| **对账** | "订单表的总额和明细表的合计对得上吗" | `LEFT JOIN` + `SUM` + 差集 |

**后两种是分水岭。** 会写 `SELECT * FROM users WHERE id = 1` 的人很多；能写对账查询的人，在面试里立刻属于"能干活"那一档。

---

## 2. 环境（已经给你建好了）

这台机器的 3306 端口上是**禅道自带的 MySQL 5.5**，我没有动它，只建了独立库和独立账号：

| 项 | 值 |
|---|---|
| 框架用的库 | `test_db`（`users` 表，已灌 `tester01`） |
| 练习用的库 | `sql_practice`（`users` / `products` / `orders` / `order_items`） |
| 账号 | `test_user` / `change_me` |

**权限是隔离的**，`test_user` 读禅道库会直接被拒：

```
ERROR 1142 (42000): SELECT command denied to user 'test_user'@'localhost' for table 'zt_user'
```

重灌练习数据（可反复执行，会重建表）：

```bash
mysql -u root -h 127.0.0.1 -p123456 --default-character-set=utf8mb4 < sql/02_practice_seed.sql
```

> 注意：MySQL 5.5 的服务端默认字符集是 `latin1`，所以每个库都显式指定了 `utf8mb4`，否则中文必乱码。这也是个真实坑——你在公司接到一个老库，第一件事就该确认字符集。

---

## 3. 十二条必须会的写法

下面全部基于 `sql_practice` 库，可以直接跑。

### ① 条件过滤 + 排序 + 分页

```sql
SELECT id, username, city FROM users
WHERE status = 1 AND city = '武汉'
ORDER BY id DESC
LIMIT 0, 2;          -- 第 1 页，每页 2 条；第 2 页是 LIMIT 2, 2
```

> 分页的经典 bug：`LIMIT 2, 2` 和 `LIMIT 2 OFFSET 2` 是同一件事，但很多人会写成 `LIMIT 2, 10` 然后以为自己在取"第 2 到第 10 条"。

### ② IN / BETWEEN / LIKE / IS NULL

```sql
SELECT name, price FROM products WHERE price BETWEEN 50 AND 200;
SELECT name FROM products WHERE name LIKE '%鼠标%';       -- 前后都有 % → 走不了索引
SELECT id FROM users WHERE status IS NOT NULL;
```

> `IS NULL` 不能写成 `= NULL`。这是笔试送分题，也是真实 bug 来源（`WHERE email = NULL` 永远返回空结果，不报错）。

### ③ 聚合 + GROUP BY

```sql
SELECT category, COUNT(*) AS cnt, AVG(price) AS avg_price
FROM products
GROUP BY category;
```

### ④ WHERE 和 HAVING 的区别（高频）

```sql
SELECT category, COUNT(*) AS cnt
FROM products
GROUP BY category
HAVING cnt >= 2;        -- 过滤「聚合之后」的结果
```

- `WHERE` 在分组**前**过滤行，不能引用聚合函数
- `HAVING` 在分组**后**过滤组，可以引用聚合结果

一句话记：**`WHERE` 管行，`HAVING` 管组。**

### ⑤ INNER JOIN

```sql
SELECT o.id, u.username, o.amount
FROM orders o
INNER JOIN users u ON u.id = o.user_id
WHERE o.status = 'paid';
```

### ⑥ LEFT JOIN 找"没有"（最实用的模式）

```sql
-- 一单都没下过的用户
SELECT u.id, u.username FROM users u
LEFT JOIN orders o ON o.user_id = u.id
WHERE o.id IS NULL;
```

**这个模式要背下来**：`LEFT JOIN` + 右表主键 `IS NULL` = 找"右表中不存在对应记录"的左表行。验数据、查漏、找孤立记录全靠它。

### ⑦ 子查询 / EXISTS

```sql
-- 下过单的用户
SELECT id, username FROM users u
WHERE EXISTS (SELECT 1 FROM orders o WHERE o.user_id = u.id);
```

`EXISTS` 只判断"有没有"，找到一条就停，通常比 `IN (子查询)` 快，而且对 NULL 更安全。

### ⑧ CASE WHEN 做条件聚合（对账必备）

```sql
SELECT u.username,
       SUM(CASE WHEN o.status = 'paid'     THEN o.amount ELSE 0 END) AS paid_sum,
       SUM(CASE WHEN o.status = 'refunded' THEN o.amount ELSE 0 END) AS refund_sum
FROM users u LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.id, u.username;
```

这一招把"多个口径的统计"合成一次查询，笔试里非常常见。

### ⑨ COUNT 的三个陷阱

```sql
SELECT COUNT(*)               AS all_rows,      -- 统计行数
       COUNT(email)           AS non_null,      -- 不统计 NULL
       COUNT(DISTINCT city)   AS cities         -- 去重后计数
FROM users;
```

`COUNT(字段)` 会跳过 NULL，`COUNT(*)` 不会。这个差别导致过大量"报表数字对不上"的问题。

### ⑩ UPDATE / DELETE（造数据与清理）

```sql
-- 造一条已注销用户来测边界
UPDATE users SET status = 0 WHERE username = 'alice';

-- 清理自己造的数据（务必带 WHERE，且先 SELECT 确认）
SELECT * FROM users WHERE username LIKE 'tmp_%';
DELETE  FROM users WHERE username LIKE 'tmp_%';
```

**规则：`DELETE` 之前必须先跑一遍同条件的 `SELECT`。** 这条规则救过无数人。

### ⑪ UNION ALL 拼多个统计

```sql
SELECT 'users' AS t, COUNT(*) AS n FROM users
UNION ALL SELECT 'orders', COUNT(*) FROM orders;
```

`UNION` 会去重（有性能代价），`UNION ALL` 不会。做数据概览时用 `UNION ALL`。

### ⑫ 对账：LEFT JOIN + SUM + 找出差异

```sql
SELECT o.id,
       o.amount                          AS order_amount,
       COALESCE(SUM(i.qty * i.price), 0) AS item_sum,
       o.amount - COALESCE(SUM(i.qty * i.price), 0) AS diff
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.id
GROUP BY o.id, o.amount
HAVING diff <> 0;
```

这是测试岗最有价值的一个查询。`COALESCE(..., 0)` 处理"没有明细"的情况——没有它，`NULL` 会让整个减法变成 `NULL`，你就漏掉了最严重的那类脏数据。

---

## 4. 索引与 EXPLAIN（只要这么多）

**你不需要会建索引，但你需要能验证开发说"加索引了"是不是真的。**

看 `EXPLAIN` 只盯三列：

| 列 | 看什么 |
|---|---|
| `type` | `ALL` = 全表扫描（坏），`ref`/`range`/`eq_ref` = 走索引（好） |
| `key` | 实际用了哪个索引，`NULL` 表示没用 |
| `rows` | 预估扫描行数，越大越慢 |

实测第 9 题那个查询：

```
+----+-------+------+------+----------+----------+---------+-------------------+------+
| id | table | type | key  | key_len  | ref                 | rows | Extra            |
+----+-------+------+------+----------+---------------------+------+------------------+
|  1 | u     | ALL  | NULL | NULL     | NULL                |    5 | Using temporary  |
|  1 | o     | ref  | idx_user | 4    | sql_practice.u.id   |    2 |                  |
+----+-------+------+------+----------+---------------------+------+------------------+
```

读法：`users` 全表扫（5 行，小表无所谓），`orders` 走 `idx_user` 索引、每行匹配约 2 条。**如果 `orders` 那行也是 `ALL`，就说明 `user_id` 上没索引，数据量一大就会出事。**

**两个让索引失效的写法**（面试常问）：

```sql
WHERE name LIKE '%鼠标'                 -- 前导 % 走不了索引
WHERE DATE(created_at) = '2026-11-01'   -- 对字段做函数运算，索引失效
```

第二种的正确写法是改成范围：

```sql
WHERE created_at >= '2026-11-01 00:00:00' AND created_at < '2026-11-02 00:00:00'
```

---

## 5. 二十道练习

**练习库里的数据是故意做脏的。** 第 15 题之后你会发现 4 类问题——那不是巧合，是真实项目里天天有的东西。

做完再对答案，别提前看。

### 第一档：基础（1–8）

1. 查出所有状态正常的用户
2. 查出武汉的用户，按 id 倒序
3. 查出价格在 50 到 200 之间的商品
4. 查出名字里含"鼠标"的商品
5. 查出状态为注销（`status = 0`）的用户
6. 订单表按 id 正序，每页 2 条，取第 2 页
7. 统计每个商品分类各有几个商品
8. 统计订单总数和订单金额总和

### 第二档：聚合与连接（9–14）

9. 每个用户的订单数（**没下过单的用户也要显示，计 0**）
10. 每个城市的用户数，只显示人数 ≥ 2 的城市
11. 订单总额超过 200 的用户名（按已支付计算）
12. 每个商品的总销量（`qty` 之和），按销量倒序
13. 一单都没下过的用户
14. 已退款订单里出现过的商品名（去重）

### 第三档：对账与陷阱（15–20）

15. **对账**：找出 `orders.amount` 与明细合计不一致的订单，输出订单号、账面金额、明细合计、差额
16. 找出没有任何明细的订单
17. 每个用户的已支付金额（**没下单的显示 0，不是 NULL**）
18. **口径题**：营收到底该不该算 `refunded`？分别算出"含退款"和"不含退款"两种总额，说明差多少
19. 找出下单时间早于用户注册时间的订单（数据一致性检查）
20. 用 `EXPLAIN` 看第 9 题的查询，说明走了哪个索引、为什么 `users` 是全表扫描

---

## 6. 答案

**1.**
```sql
SELECT id, username FROM users WHERE status = 1;   -- 4 行（alice/bob/carol/erin）
```

**2.**
```sql
SELECT id, username FROM users WHERE city = '武汉' ORDER BY id DESC;   -- dave(4), alice(1)
```

**3.**
```sql
SELECT name, price FROM products WHERE price BETWEEN 50 AND 200;
```
> `BETWEEN` 是**闭区间**（含两端），所以 50 和 200 本身也算。结果：机械键盘 69.00、降噪耳机 199.00。
> 鼠标 39.00 低于下界，显示器 899.00 高于上界，都不返回。边界题一定要把"恰好等于边界值"想一遍。

**4.**
```sql
SELECT name FROM products WHERE name LIKE '%鼠标%';                    -- 无线鼠标
```

**5.**
```sql
SELECT id, username FROM users WHERE status = 0;                       -- dave
```

**6.**
```sql
SELECT id, user_id, amount FROM orders ORDER BY id LIMIT 2, 2;         -- 103, 104
```
> 订单 id 是 101~105。`LIMIT 2, 2` 是"跳过 2 行、取 2 行"，所以跳过 101、102，返回 103、104。
> 分页写错的典型后果：以为自己在取第 2 页，实际取的是第 2、3 条——这类 off-by-one 在测分页接口时最容易漏。

**7.**
```sql
SELECT category, COUNT(*) AS cnt FROM products GROUP BY category;
-- 外设 2 / 显示 1 / 音频 1
```

**8.**
```sql
SELECT COUNT(*) AS order_cnt, SUM(amount) AS total FROM orders;
-- 5 单 / 1962.00
```

**9.**
```sql
SELECT u.username, COUNT(o.id) AS order_cnt
FROM users u LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.id, u.username ORDER BY u.id;
-- alice 2 / bob 1 / carol 1 / dave 1 / erin 0
```
> 关键是 `COUNT(o.id)` 而不是 `COUNT(*)`。用 `COUNT(*)` 时，erin 那行因为 LEFT JOIN 补了一个 NULL 行，会算成 1。

**10.**
```sql
SELECT city, COUNT(*) AS cnt FROM users GROUP BY city HAVING cnt >= 2;  -- 武汉 2
```

**11.**
```sql
SELECT u.username, SUM(o.amount) AS total
FROM users u JOIN orders o ON o.user_id = u.id
WHERE o.status = 'paid'
GROUP BY u.id, u.username HAVING total > 200;
-- bob 268.00 / carol 500.00
```

**12.**
```sql
SELECT p.name, SUM(i.qty) AS sold
FROM products p JOIN order_items i ON i.product_id = p.id
GROUP BY p.id, p.name ORDER BY sold DESC;
-- 无线鼠标 4 / 机械键盘 3 / 显示器 1 / 降噪耳机 1
```

**13.**
```sql
SELECT u.id, u.username FROM users u
LEFT JOIN orders o ON o.user_id = u.id WHERE o.id IS NULL;              -- erin
```

**14.**
```sql
SELECT DISTINCT p.name
FROM order_items i
JOIN orders o ON o.id = i.order_id
JOIN products p ON p.id = i.product_id
WHERE o.status = 'refunded';                                            -- 显示器
```

**15.**
```sql
SELECT o.id, o.amount AS order_amount,
       COALESCE(SUM(i.qty*i.price), 0) AS item_sum,
       o.amount - COALESCE(SUM(i.qty*i.price), 0) AS diff
FROM orders o LEFT JOIN order_items i ON i.order_id = o.id
GROUP BY o.id, o.amount
HAVING diff <> 0;
```

结果：

| id | order_amount | item_sum | diff |
|---|---|---|---|
| 104 | 500.00 | 0.00 | 500.00 |
| 105 | 118.00 | 117.00 | 1.00 |

**两条性质完全不同**：104 是"根本没有明细"，105 是"有明细但差 1 块钱"。**报缺陷时必须分开写**，因为它们的根因不同（一个是订单没落明细，一个是金额计算/舍入问题）。

**16.**
```sql
SELECT o.id, o.user_id, o.amount FROM orders o
LEFT JOIN order_items i ON i.order_id = o.id WHERE i.id IS NULL;        -- 104
```

**17.**
```sql
SELECT u.username,
       COALESCE(SUM(CASE WHEN o.status='paid' THEN o.amount END), 0) AS paid_sum
FROM users u LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.id, u.username ORDER BY u.id;
-- alice 177 / bob 268 / carol 500 / dave 0 / erin 0
```
> `SUM` 里没写 `ELSE 0`，因为 `SUM` 会自动跳过 NULL；外层再用 `COALESCE(...,0)` 兜住"整组都是 NULL"的情况。这是最稳的写法。

**18.**
```sql
SELECT SUM(amount)                                    AS 含退款,
       SUM(CASE WHEN status='paid' THEN amount END)    AS 不含退款,
       SUM(CASE WHEN status='refunded' THEN amount END) AS 退款金额
FROM orders WHERE status IN ('paid','refunded');
-- 含退款 1844.00 / 不含退款 945.00 / 退款 899.00
```
> 这题没有唯一正确答案——**这是业务口径问题，不是 SQL 问题**。测试岗的价值恰恰在于：能算出两种口径的差异，然后去问产品"到底按哪个口径"。

**19.**
```sql
SELECT o.id, o.created_at AS order_time, u.created_at AS user_time
FROM orders o JOIN users u ON u.id = o.user_id
WHERE o.created_at < u.created_at;
-- 5 行全部命中
```
> 这是灌数据时的疏漏：`users.created_at` 用了默认值（灌数据当天），而订单时间是 11 月，所以**每一单都早于用户注册**。
>
> 这题的真正价值不是"查出 5 行"，而是让你意识到：**造测试数据时，数据之间也要自洽**。否则你会拿一批不可能存在的数据去测业务逻辑，测出来的结论没有意义。

**20.**
`users` 是 `type=ALL`（全表扫描）因为 `GROUP BY u.id` 要读全表；`orders` 是 `type=ref`，用了 `idx_user` 索引，`rows=2`。5 行的小表全扫无所谓，但 `orders` 如果涨到百万级还是 `ref` 就说明索引建对了；如果变成 `ALL`，就是索引丢了。

---

## 7. 面试高频八问

1. **`WHERE` 和 `HAVING` 的区别？** → `WHERE` 分组前过滤行，不能带聚合；`HAVING` 分组后过滤组，可以带聚合。
2. **`COUNT(*)` 和 `COUNT(字段)` 的区别？** → 前者数行数，后者跳过 NULL 值。
3. **`INNER JOIN` 和 `LEFT JOIN` 的区别？** → 前者只保留两表都匹配的行，后者保留左表全部行，右表没匹配的补 NULL。
4. **怎么查"没有下过单的用户"？** → `LEFT JOIN` + 右表主键 `IS NULL`，或 `NOT EXISTS`。
5. **`DELETE` 和 `TRUNCATE` 的区别？** → `DELETE` 可按条件删、可回滚、慢；`TRUNCATE` 清空整表、不可回滚、快、重置自增。
6. **索引为什么会失效？** → 字段上做函数运算、`LIKE '%x'` 前导模糊、隐式类型转换、`OR` 连接非索引字段。
7. **怎么验证接口真的把数据写进库了？** → 调接口后按业务主键查库，比对字段值；注意查主库（读写分离下从库有延迟）。
8. **发现订单金额和明细对不上，你怎么查？** → 这条最重要，答案就是第 15 题的 SQL＋"把两类差异分开报缺陷"。

---

## 8. 一周计划（每天 40 分钟）

| 天 | 内容 | 验收标准 |
|---|---|---|
| 1 | 第 3 节的 ①②③④ | 不看资料写出"按分类统计平均价格，只显示超过 2 个商品的分类" |
| 2 | ⑤⑥⑦ | 手写"找出一单没下的用户"两种写法（LEFT JOIN / NOT EXISTS） |
| 3 | ⑧⑨⑩⑪ | 一次查询算出"已支付/已退款/待支付"三个金额 |
| 4 | 练习 1–8 | 全对 |
| 5 | 练习 9–14 | 全对，且能说出每道题为什么这么写 |
| 6 | 练习 15–20 | 全对，特别是能讲清 104 和 105 为什么是两类缺陷 |
| 7 | 第 4 节 EXPLAIN + 第 7 节八问 | 能对着自己的查询讲出 type/key/rows 的含义 |

**一周之后，SQL 这块你就能应付测试岗的笔试和面试了。** 再往上（窗口函数、执行计划深度调优）等工作中需要再学，现在投入产出比很低。

---

## 附：为什么这些练习要用"脏数据"

真实的测试工作不是"验证正确的东西是对的"，而是**"证明错误的东西确实错了"**。

所以练习库里的数据是故意做脏的：一个用户没订单、一个订单没明细、一个订单金额差 1 块钱、全部订单早于注册时间。

**能写出查这些问题的 SQL，你才是测试；只能写 `SELECT * FROM users` 的，那叫会敲键盘。**
