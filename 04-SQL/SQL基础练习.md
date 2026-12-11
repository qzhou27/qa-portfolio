# SQL 基础练习（16 题）

> 环境：本地 MySQL 8.0.39　｜　库：`shop_test`　｜　工具：命令行或 DBeaver
> 表：`user`（用户）、`product`（商品）、`orders`（订单）、`order_item`（订单明细）
> 目标：练到**面试现场能在 30 秒内写出一句正确的查询**，并且能讲清为什么这么写。

---

## 准备：先确认库还在

```sql
USE shop_test;
SELECT COUNT(*) FROM orders;      -- 应为 20
SELECT COUNT(*) FROM order_item;  -- 应为 23
```

---

## A 组　单表查询（4 题）

### A1　查深圳的用户，按注册时间倒序

```sql
SELECT id, phone, nickname, created_at
FROM `user`
WHERE city = '深圳'
ORDER BY created_at DESC;
```

判定要点：`user` 是 MySQL 关键字，**必须加反引号**，否则报语法错。这一条面试常用来试探你踩没踩过坑。

### A2　查最近 7 天注册的用户

```sql
SELECT id, nickname, created_at
FROM `user`
WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY);
```

如果结果为空，把 `NOW()` 换成固定日期再试：`created_at >= '2026-11-20'`。
**面试延伸**：为什么推荐用 `>=` 而不是 `BETWEEN`？因为 `BETWEEN` 对 `DATETIME` 是闭区间，会漏掉当天 23:59:59 之后的数据。

### A3　查昵称以「张」开头的用户

```sql
SELECT id, nickname FROM `user` WHERE nickname LIKE '张%';
```

判定要点：`%张%` 是包含，`张%` 是开头，`%张` 是结尾。含 `%` 开头的模糊查询**用不上索引**——这条是索引失效的经典考点。

### A4　分页：每页 3 条，取第 2 页

```sql
SELECT id, order_no, total_amount
FROM orders
ORDER BY created_at DESC
LIMIT 3 OFFSET 3;         -- 等价于 LIMIT 3, 3
```

**面试延伸**：`OFFSET` 越大越慢（要扫描并丢弃前面所有行）。数据量大时用「游标分页」：`WHERE id < 上一页最后一条的 id ORDER BY id DESC LIMIT 3`。

---

## B 组　聚合与分组（4 题）

### B1　每个用户下了几单

```sql
SELECT user_id, COUNT(*) AS order_cnt
FROM orders
GROUP BY user_id
ORDER BY order_cnt DESC;
```

### B2　每天的订单总额（只算已支付的）

```sql
SELECT DATE(created_at) AS day, COUNT(*) AS cnt, SUM(total_amount) AS amount
FROM orders
WHERE status IN ('PAID', 'SHIPPED', 'DONE')
GROUP BY DATE(created_at)
ORDER BY day;
```

判定要点：`GROUP BY` 后 `SELECT` 里只能出现聚合函数或分组字段，否则在 `ONLY_FULL_GROUP_BY` 模式下会报错。

### B3　各品类卖了多少件、卖了多少钱

```sql
SELECT p.category,
       SUM(i.qty)    AS qty_total,
       SUM(i.amount) AS amount_total
FROM order_item i
JOIN product p ON p.id = i.product_id
GROUP BY p.category
ORDER BY qty_total DESC;
```

### B4　下单数 ≥ 3 的用户（`HAVING` 用法）

```sql
SELECT user_id, COUNT(*) AS cnt
FROM orders
GROUP BY user_id
HAVING cnt >= 3;
```

**这一题是分水岭**：`WHERE` 过滤行，`HAVING` 过滤分组。面试官问「`WHERE` 和 `HAVING` 有什么区别」，答不出这层就等于没写过聚合。

---

## C 组　多表关联（2 题）

### C1　订单明细报表：一行一条明细，带用户名和商品名

```sql
SELECT o.order_no, u.nickname, p.name AS product,
       i.qty, i.price, i.amount, o.status
FROM orders o
JOIN `user` u       ON u.id = o.user_id
JOIN order_item i   ON i.order_id = o.id
JOIN product p      ON p.id = i.product_id
ORDER BY o.created_at, o.order_no;
```

### C2　从未下过单的用户

```sql
SELECT u.id, u.nickname
FROM `user` u
LEFT JOIN orders o ON o.user_id = u.id
WHERE o.id IS NULL;
```

等价写法：`WHERE u.id NOT IN (SELECT user_id FROM orders)`。
**面试延伸**：`NOT IN` 遇到子查询结果里有 `NULL` 会整体返回空——这是坑。`LEFT JOIN ... IS NULL` 和 `NOT EXISTS` 没有这个问题。

---

## D 组　数据校验（6 题 · 面试重点）

> 这一组是测试岗真正的考点：**不是会不会写 SQL，而是知道该查什么**。
> `shop_test` 里已经预埋了这几类脏数据，每一条都能查出结果。

### D1　订单总额与明细汇总不一致

```sql
SELECT o.id, o.order_no, o.total_amount,
       SUM(i.amount) AS item_total,
       o.total_amount - SUM(i.amount) AS diff
FROM orders o
JOIN order_item i ON i.order_id = o.id
GROUP BY o.id, o.order_no, o.total_amount
HAVING diff <> 0;
```

**应该查出订单 1004**（订单表写 199.00，明细是 2 × 199 = 398.00）。这类问题在真实系统里等于资损。

### D2　库存为负的商品

```sql
SELECT id, name, stock FROM product WHERE stock < 0;
```

**应该查出商品 205**（库存 -3）。

### D3　订单号重复的订单

```sql
SELECT order_no, COUNT(*) AS cnt, GROUP_CONCAT(id) AS order_ids
FROM orders
GROUP BY order_no
HAVING cnt > 1;
```

**应该查出 `SO20261123007`，对应订单 1007 与 1008**。订单号本该唯一，重复意味着重复下单或重复支付。

> 这题几乎是面试必问，原话通常是：「写一句 SQL 查重复数据」。记住这个 `GROUP BY ... HAVING COUNT(*) > 1` 的模板，任何表都能套。

### D4　已支付超过 48 小时仍未发货

```sql
SELECT id, order_no, pay_time,
       TIMESTAMPDIFF(HOUR, pay_time, '2026-11-28 00:00:00') AS hours
FROM orders
WHERE status = 'PAID'
  AND ship_time IS NULL
  AND pay_time < DATE_SUB('2026-11-28 00:00:00', INTERVAL 48 HOUR);
```

用固定时间点而不是 `NOW()`，**结果才可复现**——这是测试思维：一条核查 SQL 每次跑出来行数都不一样，就没法当回归基线。

### D5　金额为 0 却带明细的订单

```sql
SELECT o.id, o.order_no, o.total_amount, COUNT(i.id) AS item_cnt
FROM orders o
JOIN order_item i ON i.order_id = o.id
WHERE o.total_amount = 0
GROUP BY o.id, o.order_no, o.total_amount;
```

**应该查出订单 1015**（总额 0，但有一条 68 元的明细）。

### D6　超卖：已售数量大于当前库存

```sql
SELECT p.id, p.name, p.stock,
       SUM(i.qty) AS sold_qty
FROM product p
JOIN order_item i ON i.product_id = p.id
JOIN orders o     ON o.id = i.order_id AND o.status IN ('PAID','SHIPPED','DONE')
GROUP BY p.id, p.name, p.stock
HAVING sold_qty > p.stock;
```

**应该查出商品 203**（库存 2，已售 8 台）。

---

## 自检清单

- [ ] A 组 4 题能不看答案写出来
- [ ] B4 能讲清 `WHERE` 与 `HAVING` 的区别
- [ ] C2 能说出 `NOT IN` 遇 `NULL` 的坑
- [ ] D3 的「查重复」模板能默写
- [ ] D1、D6 能说清「这个问题在真实系统里会造成什么后果」

---

## 面试怎么答

如果被问「你的 SQL 到什么程度」，不要答「熟练」或「精通」，答具体：

> 我能写单表查询、多表 JOIN、GROUP BY 聚合和子查询，主要是用来做业务数据校验——比如核对订单总额与明细汇总是否一致、查负库存、查重复订单号。之前在一个测试库里预埋了六类脏数据，我写了对应的核查 SQL 全部找出来了。

这段话里有三样东西是加分项：**会写**、**有场景**、**有结果**。
