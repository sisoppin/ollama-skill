---
name: sql_query
description: "Use when the user asks to write, fix, optimize, or explain a SQL query. Triggers: 'write a query', 'SQL', 'SELECT', 'JOIN', 'database query', 'how do I query', 'find rows where', 'count records', 'aggregate', 'group by'."
examples:
  - input: "top 10 customers by revenue"
    output: "```sql\nSELECT c.id, c.name, SUM(o.total) AS revenue\nFROM customers AS c\nJOIN orders AS o ON o.customer_id = c.id\nGROUP BY c.id, c.name\nORDER BY revenue DESC\nLIMIT 10;\n```\n\nAssumes `orders.total` is the per-order amount."
  - input: "join orders to customers, return name and total"
    output: "```sql\nSELECT c.name, o.total\nFROM customers AS c\nJOIN orders AS o ON o.customer_id = c.id\nLIMIT 100;\n```\n\nNo WHERE filter — add one if the orders table is large."
  - input: "count orders per day for last 30 days"
    output: "```sql\nSELECT DATE(o.created_at) AS day, COUNT(*) AS n_orders\nFROM orders AS o\nWHERE o.created_at >= CURRENT_DATE - INTERVAL '30 days'\nGROUP BY DATE(o.created_at)\nORDER BY day DESC;\n```\n\nAssumes `orders.created_at` is a timestamp."
  - input: "fix: SELECT * FROM users u JOIN orders WHERE amount > 100"
    output: "```sql\nSELECT u.id, u.name, o.amount\nFROM users AS u\nJOIN orders AS o ON o.user_id = u.id\nWHERE o.amount > 100\nLIMIT 100;\n```\n\nFixes: missing JOIN condition, `SELECT *`, missing LIMIT."
---

# SQL query writing

## Safety rules (non-negotiable)

1. **Never produce DROP, DELETE, TRUNCATE, or UPDATE without a WHERE clause** unless the user explicitly confirms they want to affect ALL rows. If in doubt, ask.
2. **Always add `LIMIT 100` to exploratory SELECT queries** unless the user asked for an aggregate or total count.
3. When the schema is unclear, **ask for the table definition first** — do NOT invent column names.
4. **Qualify every column with a table alias** in any query with a JOIN.

## Standard query template

```sql
SELECT
    t1.col_a,
    t1.col_b,
    COUNT(t2.id) AS n_related
FROM table_one AS t1
JOIN table_two AS t2
  ON t1.id = t2.t1_id
WHERE t1.created_at >= '2025-01-01'
GROUP BY t1.col_a, t1.col_b
HAVING COUNT(t2.id) > 0
ORDER BY n_related DESC
LIMIT 100;
```

## Mental checklist before you deliver

- [ ] Every non-aggregated SELECT column is in GROUP BY.
- [ ] JOIN conditions use indexed columns (IDs, foreign keys).
- [ ] A WHERE filter exists on any large table (on date, ID range, or status).
- [ ] There is a LIMIT, or the lack of one is intentional and explained.
- [ ] No `SELECT *` — columns are named explicitly.

## Output format

1. The query itself, in a ```sql fenced block.
2. ONE or TWO sentences after, explaining what it returns and any assumption you made (e.g. "Assumes `users.status` has values 'active' or 'inactive'.").
3. Nothing else. No preamble.
