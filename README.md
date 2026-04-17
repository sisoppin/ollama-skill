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
pip install pyyaml
ollama serve                          # in another terminal
ollama pull llama3.1                  # or qwen2.5:7b, mistral, etc.
```

## Run it

```bash
# one-shot
python skill_router.py "write an email declining a wedding invite"

# interactive REPL
python skill_router.py --interactive --verbose

# pick a different model
python skill_router.py --model qwen2.5:7b "review this code: def add(a,b): return a-b"
```

With `--verbose` you'll see which skill fired, e.g.:
```
[loaded 3 skills: email_draft, code_review, sql_query]
[→ using skill: email_draft]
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

## Upgrade path: smarter retrieval with embeddings

The keyword matcher is deliberately simple. When you have 20+ skills, it
starts picking wrong ones. Upgrade by using Ollama's embedding endpoint:

```bash
ollama pull nomic-embed-text
```

Then replace `pick_skill()` with:

```python
def embed(text, host="http://localhost:11434"):
    req = Request(f"{host}/api/embeddings",
        data=json.dumps({"model": "nomic-embed-text", "prompt": text}).encode(),
        headers={"Content-Type": "application/json"})
    with urlopen(req) as r:
        return json.loads(r.read())["embedding"]

def cosine(a, b):
    dot = sum(x*y for x, y in zip(a, b))
    na = sum(x*x for x in a) ** 0.5
    nb = sum(x*x for x in b) ** 0.5
    return dot / (na * nb) if na and nb else 0

def pick_skill(query, skills, threshold=0.55):
    # Cache skill embeddings once at startup for speed
    q_vec = embed(query)
    scored = [(cosine(q_vec, s["embedding"]), s) for s in skills]
    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best = scored[0]
    return best if best_score >= threshold else None
```

You'll need to embed each skill's description once at load time and cache it.
This catches semantic matches like "clean up my inbox message" → `email_draft`
that pure keyword overlap misses.

## Beyond one skill per query

Real Claude skills sometimes chain — a docx skill might call an image skill.
For local models, keep it to **one skill per turn** until you have a bigger
model. Chaining needs reliable tool-calling, and most 7B models are flaky at it.

## Limitations you should know

- **Context length.** If your skill body is 3,000 words and you're on a model
  with a 4k context window, you just ate most of it. Keep skill bodies tight.
- **Small models still hallucinate.** Skills reduce bad outputs; they don't
  eliminate them. Add post-validation (e.g. run the SQL through `sqlglot`)
  for anything critical.
- **The router is dumb on purpose.** For a handful of skills, keyword overlap
  is fine. Move to embeddings when you notice wrong-skill firings.
