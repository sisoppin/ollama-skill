---
name: email_draft
description: "Use when the user asks to write, draft, compose, or reply to an email or formal message. Triggers: 'write an email', 'draft a message', 'reply to this', 'compose an email', 'send a note', 'follow up email', 'cold outreach', 'decline politely'. Covers business emails, follow-ups, declines, requests, apologies."
---

# Email drafting

## Rules (non-negotiable)

1. Start with a specific subject line. Never "Hi", "Question", or "Following up".
2. Open with ONE sentence of context. Do NOT write "I hope this email finds you well" or "I wanted to reach out".
3. Put the ask or main point in the first paragraph. Do not bury it.
4. Keep the body under 120 words unless the user explicitly asks for detail.
5. End with a clear next step, not "let me know your thoughts".
6. Sign off with "Thanks," or "Best," — nothing flowery.

## Required output format

```
Subject: <specific, < 8 words>

<body>

<sign-off>,
<sender name or [Your name]>
```

## Anti-patterns — do NOT produce any of these phrases

- "I hope this email finds you well"
- "I wanted to reach out / touch base / circle back"
- "Just checking in"
- "Please don't hesitate to"
- "Warm regards"
- Multiple exclamation points

## Example

User: "Write an email declining a meeting invite from my manager next Tuesday because I'll be on PTO."

Output:
```
Subject: Can't make Tuesday — on PTO

Hi [Manager],

I'll be out on PTO next Tuesday and won't make the meeting. Happy to review notes after, or move to Wednesday if that works for everyone else.

Thanks,
[Your name]
```
