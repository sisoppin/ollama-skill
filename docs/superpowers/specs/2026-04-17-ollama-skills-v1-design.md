# Ollama Skills v1 — Design

**Date:** 2026-04-17
**Status:** Draft, pending user review
**Owner:** siddeshs1@verifone.com

## 1. Context

An existing minimal Ollama "skills" stack lives in this repo:

- `skill_router.py` (~190 LOC) — monolith that scans `./skills/**/SKILL.md`, picks the best match for a query via keyword overlap, and injects the skill body into the system prompt sent to Ollama's `/api/chat`.
- Three SKILL.md files today: `email_draft` (repo root), `sql_query` and `code_review` (under `mnt/user-data/outputs/ollama-skills/skills/`).

The goal of v1 is to raise local-7B-class output quality toward large-API-model quality, without taking on open-ended engineering (RAG, agentic tool use, persistent memory). The user's primary frustration spans **all four** quality dimensions — format fidelity, factual accuracy, reasoning, and personalization — so v1 prioritizes a measurement substrate and a tight set of high-ROI quality multipliers.

Hardware target: workstation-class (32–64GB RAM, ~24GB VRAM) — 2–3 quantised 7B models can stay resident.

Latency target: ≤10s for interactive REPL path. Longer paths (tool use) are acceptable.

## 2. Goals

1. Every code change is measurable via a golden-set eval harness.
2. Structured skills produce schema-valid output 100% of the time.
3. Reasoning-sensitive skills can call a calculator with grammar-constrained tool invocation.
4. Router picks the right skill even when query wording doesn't share keywords with the skill description.
5. Small, single-purpose modules replace the current monolith — each testable and swappable.

## 3. Non-goals (parking lot)

Explicitly deferred; revisit only if evals show they'd close a specific gap:

- Self-critique loop
- Self-consistency voting (majority-at-temp)
- RAG over personal documents
- Persistent user-memory store
- Automatic model routing between specialised models
- Retrieval-based example selection (embedding over an `examples/` bank)
- Multi-skill chaining within a single turn

## 4. Pressure-test of the original 8 proposals

| # | Proposal | v1 Decision | Reasoning |
|---|---|---|---|
| 1 | Grammar-constrained decoding | **KEEP** | Highest ROI, smallest surface. Makes structured skills dependable at the decoder level. |
| 2 | Few-shot example banks | **KEEP, scaled down** | Inline 3–5 examples per SKILL.md. No separate `examples/` folder + retrieval until ~10+ skills. |
| 3 | Self-critique loop | **CUT** | Largely obsoleted by #1 for structured output. Small models are unreliable self-critics on semantic quality. |
| 4 | RAG over personal docs | **DEFER** | Own sub-project; not the fastest path to quality lift. |
| 5 | ReAct tool use | **KEEP, narrowed** | One tool (`calculator`) with grammar-constrained invocation. Defer `search_web`, `read_file`, `run_python` — each has real setup or sandboxing cost. |
| 6 | Model routing | **DEFER** | Manual override (`--model deepseek-coder`) suffices for now. |
| 7 | Persistent memory | **DEFER** | Fact-extraction is hard; revisit via RAG-over-notes later. |
| 8 | Self-consistency voting | **CUT** | 5× latency for narrow applicability. Evals will decide if it ever earns inclusion. |

Two additions not in the original 8, elevated above most of it:

- **Eval harness** — prerequisite for every other claim of "quality improved."
- **Embedding-based skill routing** — the README already sketches it; retires token-overlap mis-fires.

## 5. Architecture

Split the monolith into small, single-purpose modules. Each has a clear input and output and knows nothing about modules further down the chain.

```
skill_router/
├── skills/
│   ├── email_draft/SKILL.md
│   ├── sql_query/SKILL.md
│   ├── code_review/SKILL.md
│   └── math_solve/SKILL.md            # new, introduced in P5
├── skill_router/                      # python package
│   ├── loader.py                      # parse SKILL.md, validate frontmatter
│   ├── router.py                      # embedding cosine-similarity skill picker
│   ├── ollama_client.py               # /api/chat, /api/embeddings
│   ├── tools/
│   │   ├── __init__.py                # tool registry + JSON-schema export
│   │   └── calculator.py              # the one v1 tool
│   ├── react_loop.py                  # model ↔ tool orchestration
│   ├── answer.py                      # top-level: load → route → path A/B/C → return
│   └── cli.py                         # argparse entry
├── evals/
│   ├── cases/<skill>.yaml             # golden cases per skill
│   ├── rubrics.py                     # check_schema, check_contains, check_banned, ...
│   └── run.py                         # harness entry, diff vs. last run
└── pyproject.toml
```

**Boundaries (the load-bearing ones):**

- `loader` only knows filesystem + YAML. No Ollama, no embeddings.
- `router` only knows vectors. Takes embeddings in, returns a skill.
- `ollama_client` is the **only** module that speaks HTTP to Ollama. All callers go through it.
- `tools/` is a registry of plain Python callables with JSON-schema-describable inputs. Adding a tool = one file.
- `evals` does not import `skill_router` internals — it calls the CLI or `answer.answer()`. This forces the harness to exercise the real entry point, not a stub.

## 6. Data flow

Three paths through `answer()`:

### Path A — plain

```
query → router.pick() → no skill, or skill without schema/tools
      → ollama_client.chat(system=base_or_skill_body, user=query)
      → return text
```

### Path B — structured skill (`output_schema` present)

```
query → router.pick() → skill with output_schema
      → ollama_client.chat(system=skill.body, user=query, format=skill.output_schema)
      → model cannot emit schema-violating tokens
      → return (schema-valid) text
```

### Path C — skill permits tools (`tools: [...]` present)

```
query → router.pick() → skill with tools
      → react_loop.run():
          loop up to N=4 iterations:
            ollama_client.chat(
                system=skill.body + tool_descriptions,
                user=query,
                format=TOOL_CALL_OR_FINAL_SCHEMA
            )
            if response.type == "tool_call":
                result = tools.registry[response.name](**response.args)
                append to message history, continue
            if response.type == "final":
                return response.content
          on exhaustion: return last assistant content (graceful degradation)
```

### Key design choices

- **Grammar is the glue for tool use.** The ReAct response is always constrained to `{"type": "tool_call" | "final", ...}`. Eliminates "did the model try to call a tool or not?" parsing ambiguity.
- **Tool-call loop is bounded** (N=4). On exhaustion, return the last assistant content rather than raise — small models occasionally loop.
- **Tool descriptions auto-generated from JSON schemas** — no drift between Python signature and system-prompt text.
- **A skill may have either `output_schema` or `tools`, not both, in v1.** Mixing means the loop's grammar is the union of `{tool_call, final}` plus the skill's own schema; not worth v1 complexity.

## 7. SKILL.md extensions

New optional frontmatter fields. Existing SKILL.md files keep working unchanged.

```yaml
---
name: code_review
description: "Use when the user asks to review..."

# NEW — optional. If present, Path B fires.
output_schema:
  type: object
  required: [summary, must_fix, should_fix, nit, whats_good]
  properties:
    summary: {type: string}
    must_fix:
      type: array
      items:
        type: object
        required: [location, issue]
        properties:
          location: {type: string}
          issue: {type: string}
    should_fix: {type: array, items: {type: object, required: [location, issue], properties: {location: {type: string}, issue: {type: string}}}}
    nit:        {type: array, items: {type: object, required: [location, issue], properties: {location: {type: string}, issue: {type: string}}}}
    whats_good: {type: array, items: {type: string}}

# NEW — optional. If present, Path C fires.
tools: [calculator]

# NEW — optional. Injected into the system prompt as demonstrations.
examples:
  - input: "review: def add(a,b): return a-b"
    output: '{"summary":"needs work — wrong operator","must_fix":[{"location":"add:1","issue":"returns a-b but named add"}],"should_fix":[],"nit":[],"whats_good":[]}'
---

# Human body, rules, anti-patterns — unchanged.
```

**Per existing skill, v1 targets:**

- `email_draft` — no schema (prose); 3 inline examples (decline, apology, cold outreach).
- `sql_query` — no schema (SQL is prose-embedded); 4 inline examples (SELECT / JOIN / aggregate / fix a broken query).
- `code_review` — schema as above; 2 inline examples (clean file, bad file).
- `math_solve` (new in P5) — `tools: [calculator]`; demonstrates Path C.

**Loader responsibilities:**

- Validate `output_schema` is a legal JSON Schema at load time (fail loudly, not at inference).
- Validate every name in `tools` exists in the registry.
- Enforce the XOR: reject any SKILL.md with both `output_schema` and `tools`.

**System-prompt assembly:**

```
<skill.body>

## Examples                   # omitted if skill has no `examples` frontmatter
Input: <examples[0].input>
Output: <examples[0].output>
...

## Tools available            # Path C only
- calculator(expression: str) -> number: evaluates a math expression.
```

Tool descriptions are generated from each tool's JSON-schema signature (exported from the tool registry — see Section 5). The Python implementation uses type hints + a small `@tool` decorator that captures the JSON schema at registration time, so there's one source of truth per tool.

## 8. Eval harness

### Case format (`evals/cases/<skill>.yaml`)

```yaml
- id: wrong_operator
  query: "review this: def add(a,b): return a-b"
  checks:
    - {type: schema,       against: code_review.output_schema}
    - {type: contains,     path: must_fix[*].issue, substring: "operator"}
    - {type: not_contains, field: summary,          substring: "ship it"}

- id: clean_function
  query: "review this: def add(a,b): return a+b"
  checks:
    - {type: schema,   against: code_review.output_schema}
    - {type: len_lte,  path: must_fix, value: 0}
    - {type: contains, field: summary, substring: "ship"}
```

### Rubrics (`evals/rubrics.py`)

Pure functions, each returns `(passed: bool, detail: str)`:

- `check_schema(output, schema)` — JSON Schema validation.
- `check_contains(output, path, substring)` — JSONPath extraction + substring.
- `check_not_contains(output, field, substring)`.
- `check_banned(output, phrases)` — reuses each skill's anti-pattern list.
- `check_template_sections(output, required_headers)` — for markdown-structured skills.
- `check_similarity(output, golden)` — cosine over `nomic-embed-text`. Soft signal; flags regressions >0.15 vs. last green run. Never fails a build on its own.

The `against: <skill>.output_schema` shorthand in a check block resolves at eval time to the live schema loaded from that skill's SKILL.md — so schema changes to a skill automatically propagate into its eval cases without duplication.

### Harness CLI (`evals/run.py`)

```
python -m evals.run                     # run all skills, print pass/fail table
python -m evals.run --skill=sql_query --verbose
python -m evals.run --diff=last         # compare to last run, highlight regressions
```

Each run writes `evals/results/<timestamp>.json` with pass/fail, embeddings, full outputs. `--diff=last` loads the most recent run and flags any green→red flips or similarity-score drops past threshold. Exit code is nonzero on any hard-check failure, so the harness can wire into a pre-commit hook or CI step.

Target: ~15 cases per skill. Start with 5 each to unblock, grow as failure modes surface.

## 9. Phasing

Each phase is a mergeable unit. Stopping at any phase leaves the stack strictly better than today.

| Phase | Scope | Exit gate |
|---|---|---|
| **P1 — Refactor** | Split monolith into `loader`, `router` (keyword logic preserved, no behavior change), `ollama_client`, `answer`, `cli`. | Current 3 skills produce identical outputs to pre-refactor on ~5 smoke cases each. |
| **P2 — Eval harness** | `evals/run.py`, rubrics (`check_schema`, `check_contains`, `check_banned`, `check_similarity`). 5 cases per skill captured against current outputs. | `evals/run` green — the measurement floor. |
| **P3 — Embedding router** | Replace keyword matcher with cosine similarity over `nomic-embed-text`. Cache skill-description embeddings at load. Tunable threshold. Mis-fire test set lives at `evals/cases/_router.yaml` — 20 queries with `expected_skill` (or `null` for below-threshold). | Router picks the expected skill on the mis-fire set. Eval pass rate does not drop. |
| **P4 — Grammar + examples** | Wire `format` param through `ollama_client`. Add `output_schema` to `code_review`. Add inline `examples` blocks to all three existing skills. | 100% schema-valid outputs for `code_review` across its eval cases. |
| **P5 — Tools + ReAct** | `tools/__init__.py` registry, `tools/calculator.py`, `react_loop.py`, new `math_solve` SKILL.md. | `math_solve` passes a 10-case arithmetic set that the plain model fails on. |

## 10. Risks and open questions

- **Ollama `format` parameter capability:** the design assumes Ollama exposes JSON-schema-constrained decoding via the `format` field on `/api/chat`. This should be verified against the installed Ollama version in P4. If only `format: "json"` (generic) is supported, the capability fallback is (in order): (a) pass the schema as text inside the system prompt and wrap with llama.cpp's `grammar:` param via Ollama's `options` field, (b) validate-and-reject — retry the call up to twice with the schema error appended to the system prompt, fail closed after. This is a capability workaround, not the `#3 self-critique` loop cut above.
- **Token budget with examples:** 3-5 inline examples can add 500–1500 tokens to the system prompt. For 4k-context models this is meaningful. Worth measuring; may need to trim skill bodies or examples to stay under a budget.
- **Embedding threshold:** the right cosine-similarity threshold for "skill matched" is empirical. P3 should log near-misses so the threshold can be tuned against the eval suite.
- **Grammar-degraded fluency:** heavily constrained outputs sometimes feel stilted. Monitor via `check_similarity` against human-authored golden outputs.
- **Test set construction:** golden outputs for the eval suite are themselves model-generated at first. Bootstrapping risk — "the eval says pass because the current model's output is what we called golden." Mitigate by reviewing each case's golden output by hand on creation.

## 11. Out of scope — do not build in v1

- Self-critique, self-consistency voting.
- RAG over personal notes or codebase.
- Persistent user memory (`~/.ollama_memory.json`).
- Automatic model routing.
- Retrieval-based example selection.
- Multi-skill chaining within a turn.
- Web search, file read, Python execution tools.
