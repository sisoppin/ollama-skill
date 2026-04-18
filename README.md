# Ollama Skills — give your local LLM expert instructions on demand

A tiny Python router that loads `SKILL.md` files and injects the right one
into your Ollama system prompt, based on what the user asked.

This is the same pattern Claude uses internally. There is no magic —
a SKILL.md file is just Markdown with a YAML header.

## Why this helps dumb models

Small local models (7B–13B) are weak when asked to decide *how* to approach
a task. They are surprisingly good when told *exactly* what format to produce
and what rules to follow. This router does that selection for them.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
ollama serve                          # in another terminal
ollama pull llama3.1
```

## Run it

```bash
# one-shot
skill-router "write an email declining a wedding invite"

# interactive REPL
skill-router --interactive --verbose

# pick a different model
skill-router --model qwen2.5:7b "review this code: def add(a,b): return a-b"
```

## How it works

1. On every query, the router scans `./skills/**/SKILL.md`.
2. Each file's YAML frontmatter (`name`, `description`) is parsed.
3. The user query is tokenized; stopwords dropped.
4. Each skill is scored by how many tokens overlap with its description.
5. The top skill (if score ≥ 2) gets its body injected into the system prompt.
6. Ollama is called with that augmented system prompt.

If no skill scores high enough, the router falls back to a plain system prompt.
Nothing bad happens — you just get an un-specialized answer.

## Anatomy of a SKILL.md

```markdown
---
name: short_identifier
description: "Use when the user asks to X. Triggers: 'keyword one', 'keyword two', 'phrase three'."
---

# Human-readable title

## Rules
1. Specific instruction.
2. Another specific instruction.

## Output format
<exact template the model should follow>

## Anti-patterns
- Things the model should NOT do
```

### Writing good descriptions

The description does two jobs:
1. **Tells the router when to fire.** Pack it with the keywords users will actually type. The more trigger phrases, the better retrieval works.
2. **Reminds the model why it was chosen** (since the description is never shown to the model — only the body is injected).

A bad description: `"Helps with emails"`
A good description: `"Use when the user asks to write, draft, compose, or reply to an email. Triggers: 'write an email', 'draft a message', 'reply to this', 'cold outreach', 'follow up'."`

### Writing good bodies

Small models follow concrete rules far better than abstract guidance.

- ❌ "Write professional, concise emails."
- ✅ "Keep body under 120 words. Never write 'I hope this finds you well'."

Include an **output template** in a fenced block. Models mimic structure well.

Include an **anti-patterns list** of exact phrases or mistakes to avoid. Small
models especially need this — they default to the same clichés every time.

## Adding your own skills

Drop a new folder under `skills/`:

```
skills/
├── email_draft/SKILL.md
├── code_review/SKILL.md
├── sql_query/SKILL.md
└── your_new_skill/SKILL.md      ← add here
```

No restart, no registration — the router re-scans on every query.

## Limitations you should know

- **Context length.** If your skill body is 3,000 words and you're on a model
  with a 4k context window, you just ate most of it. Keep skill bodies tight.
- **Small models still hallucinate.** Skills reduce bad outputs; they don't
  eliminate them. Add post-validation (e.g. run the SQL through `sqlglot`)
  for anything critical.
- **The router is dumb on purpose.** For a handful of skills, keyword overlap
  is fine. Move to embeddings when you notice wrong-skill firings.
