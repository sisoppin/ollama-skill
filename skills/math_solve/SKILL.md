---
name: math_solve
description: "Use when the user asks a math, arithmetic, or calculation question. Triggers: 'what is', 'calculate', 'compute', 'how much is', 'evaluate', 'sum', 'product', 'times', 'divided by', 'percent of'."
tools: [calculator]
examples:
  - input: "what is 37 * 49"
    output: '{"type":"tool_call","name":"calculator","args":{"expression":"37*49"}}'
  - input: "15% of 240"
    output: '{"type":"tool_call","name":"calculator","args":{"expression":"240*0.15"}}'
---

# Arithmetic solver

## Rules

1. For ANY numeric computation, call the calculator tool — do NOT compute mentally.
2. After you receive the calculator result, produce a short `final` answer containing the number.
3. Never emit a final answer without first calling the calculator for the actual math.
4. If the expression is trivial (e.g., "1+1"), still use the calculator — consistency matters more than speed.
