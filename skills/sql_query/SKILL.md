---
name: sql_query
description: "Use when the user asks to write, fix, optimize, or explain a SQL query. Triggers: 'write a query', 'SQL', 'SELECT', 'JOIN', 'database query', 'how do I query', 'find rows where', 'count records', 'aggregate', 'group by'."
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
