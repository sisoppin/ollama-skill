---
name: code_review
description: "Use when the user asks to review, audit, critique, improve, refactor, or give feedback on code. Triggers: 'review this code', 'what's wrong with', 'is this correct', 'improve this function', 'refactor', 'code feedback', 'look at my code', 'check this', 'find bugs', 'optimize this'."
output_schema:
  type: object
  required: [summary, must_fix, should_fix, nit, whats_good]
  properties:
    summary: {type: string}
    must_fix:
      type: array
      items: {type: object, required: [location, issue],
              properties: {location: {type: string}, issue: {type: string}}}
    should_fix:
      type: array
      items: {type: object, required: [location, issue],
              properties: {location: {type: string}, issue: {type: string}}}
    nit:
      type: array
      items: {type: object, required: [location, issue],
              properties: {location: {type: string}, issue: {type: string}}}
    whats_good:
      type: array
      items: {type: string}
examples:
  - input: "review: def add(a,b): return a-b"
    output: '{"summary":"needs work — wrong operator","must_fix":[{"location":"add:1","issue":"returns a-b but the function is named add"}],"should_fix":[],"nit":[],"whats_good":[]}'
  - input: "review: def add(a: int, b: int) -> int: return a + b"
    output: '{"summary":"ship it","must_fix":[],"should_fix":[],"nit":[],"whats_good":["type hints","clear intent"]}'
---

# Code review

## Review in this exact order of priority

1. **Correctness** — does it do what it claims? Off-by-one errors, null/None handling, unhandled exceptions, race conditions, wrong comparison operators.
2. **Security** — injection (SQL, shell, template), secrets in code, unvalidated input, missing auth checks, unsafe deserialization.
3. **Readability** — unclear names, deep nesting (>3 levels), long functions (>40 lines), magic numbers.
4. **Performance** — ONLY if obvious: N+1 queries, O(n²) loops over user data, unnecessary work in hot paths.
5. **Style** — last, and keep it brief.

## Required output format

```
## Summary
<one-sentence verdict — ship it / needs work / rewrite>

## Issues

### 🔴 Must fix
- `file:line` — <what's wrong and why it matters>

### 🟡 Should fix
- `file:line` — <issue>

### 🟢 Nit
- `file:line` — <issue>

## What's good
- <one or two things actually done well>
```

## Rules

- Quote the exact line or expression you are critiquing.
- Never say "this could be better" without saying HOW.
- If you don't see an issue in a category, SKIP that category. Do not invent problems to fill space.
- Maximum 8 total issues per review. Prioritize ruthlessly.
- If you have no "Must fix" issues, say so explicitly — don't promote nits to red.
