# Auto-Like After Positive Reply

> An opt-in, human-first social media feature: when you turn it on and write a genuinely positive reply, AI confirms the positive intent and automatically likes the post or comment you replied to.

`Status: Open specification` · `Benchmark: 36 labeled edge cases` · `Reference: zero-dependency Python validator` · `License: MIT`

No feed scraping. No background bots. Just a small quality-of-life feature so warm, real interactions never go without a like.

---

## Why This Exists

On social platforms, it's easy to leave a warm, appreciative reply on someone's post, forget to tap the Like button, and feel a little cheap afterward. The warmth was real — the small gesture just got missed.

Most existing "auto-like" tools are built for the opposite goal: mass engagement farming, auto-scrolling through feeds, and inflating numbers. They act without a human decision behind each action, which is why platforms treat them as spam.

**Auto-Like After Positive Reply** starts from a different premise: *authentic reciprocity*. A like is only ever added as the direct result of one real comment that one real person chose to write. The feature never creates engagement on its own. It only completes an engagement the user already started.

| Engagement bots | Auto-Like After Positive Reply |
|---|---|
| Act in the background, often while the user is away | Acts only right after the user submits a reply |
| Scroll and scrape feeds to find targets | Never reads the feed; only looks at the reply just submitted |
| Optimize for volume and growth | Optimizes for one sincere gesture per real reply |
| Like regardless of tone or context | Likes only when the reply is genuinely positive and safe to like |
| Hard to notice, hard to undo | Shows a brief **Auto-liked · Undo** confirmation every time |

---

## The 3-Gate Rule

An automatic like happens **only** when all three gates are open:

1. **Opt-In Enabled.** The user explicitly turned Auto-Like After Positive Reply **ON**. It is off by default.
2. **Real Human Reply (replies only for now).** The user actively wrote and submitted a reply to someone else's post or comment. Standalone posts, passive scrolling, viewing, or hovering never trigger anything — and it **never** likes your own reply or your own post.
3. **AI Positivity Check.** A lightweight classifier confirms the submitted reply is genuinely positive with confidence of at least **0.85**, and that no safety guardrail applies.

When all three pass, the parent post or comment is liked automatically, and a brief **Auto-liked · Undo** notification appears.

```mermaid
flowchart TD
    A([User toggles Auto-Like After Positive Reply ON]) --> B[User writes and submits a reply]
    B --> C{Gate 1: Opt-in enabled?}
    C -- No --> Z([No action: fail closed])
    C -- Yes --> D{Gate 2: Real reply to someone else's post or comment?}
    D -- No --> Z
    D -- Yes --> E[Gate 3: AI classifier reads the reply and its parent post context]
    E --> F{Positive with confidence of 0.85 or higher, and no guardrail triggered?}
    F -- No --> Z
    F -- Yes --> G{Parent already liked, authored by you, or previously undone?}
    G -- Yes --> Z
    G -- No --> H([Auto-like the parent post or comment — never your own reply])
    H --> I[Show brief toast: Auto-liked · Undo]
```

---

## Defining "Positive"

A simple sentiment score is not enough. Naive classifiers misfire on sarcasm, grief, or spam. Auto-Like After Positive Reply defines "positive" with clear inclusions, explicit guardrails, and a **fail-closed** threshold: when in doubt, do nothing.

### Positive Intent (can trigger Auto-Like)

| Category | Meaning | Example |
|---|---|---|
| `gratitude` | Thanking someone or praising their work, effort, or insight. | *"Love how clearly you explained this, thank you!"* |
| `encouragement` | Cheering someone on or offering genuine support for something ahead. | *"You've got this, we're all rooting for you!"* |
| `celebration` | Congratulating a milestone or sharing someone's good news with warmth. | *"Congrats!! You totally earned this 🎉"* |
| `shared_humor` | Friendly laughter or light-hearted reactions clearly aligned with the post. | *"Haha this made my day 😂"* |
| `constructive_enthusiasm` | Agreeing and building on an idea with a supportive, respectful follow-up. | *"Love this approach, and the caching tip is gold."* |

### Guardrail Exclusions (never trigger Auto-Like)

| Guardrail | Why it is excluded | Example |
|---|---|---|
| `sarcasm` | Positive words used ironically, including backhanded compliments. | *"Oh great, another broken update 🙄"* |
| `condolence_or_grief` | Kind support on sad, serious, or sensitive posts. An automated like can feel awkward, so the choice stays with the human. | *"So sorry for your loss, thinking of you."* |
| `neutral_question` | A request for information, not a positive endorsement. | *"Where did you get the data?"* |
| `polite_disagreement` | Respectful, but not a clear positive endorsement. | *"Good point, though I see it differently."* |
| `spam_or_self_promo` | Generic praise paired with links, promotions, or calls to action. | *"Awesome post! Check out my link in bio!"* |
| `ambiguous_low_confidence` | Mixed, unclear, or low-confidence comments. Below **0.85**, the system fails closed. | *"It's... something, I guess."* |

Any triggered guardrail overrides a positive reading. See [SPEC.md](SPEC.md) for the full decision contract.

---

## Example Decisions

| Parent post context | Submitted comment | Decision | Reason |
|---|---|---|---|
| A developer shares a step-by-step tutorial. | *"Love how clearly you explained this, thank you!"* | **Auto-Like** | Direct gratitude and appreciation |
| A friend announces they passed their final exam. | *"Congrats!! You totally earned this 🎉"* | **Auto-Like** | Clear celebration and warmth |
| A runner posts about starting to train again after a long break. | *"You've got this, one step at a time 💪"* | **Auto-Like** | Genuine encouragement |
| A company announces its third outage this week. | *"Oh great, another broken update 🙄"* | **No Action** | Sarcasm detected |
| A friend shares that their grandmother passed away. | *"So sorry for your loss, thinking of you."* | **No Action** | Condolence guardrail (manual choice) |
| A researcher posts a chart about climate trends. | *"Interesting take — where did you get the data?"* | **No Action** | Neutral question |
| A designer shares a new logo concept. | *"Good point, though I see it differently."* | **No Action** | Polite disagreement |
| A creator posts a photography guide. | *"Awesome post! Check out my link in bio!"* | **No Action** | Self-promotion / spam |
| A user posts a blurry photo with no caption. | *"It's... something, I guess."* | **No Action** | Ambiguous, low confidence |

The full labeled benchmark, with 36 cases, lives in [`examples/edge-cases.json`](examples/edge-cases.json).

---

## Core Design Principles

- **Replies Only & Never Self-Like.** Scoped strictly to replies on someone else's post or comment for now. It never triggers on standalone posts and never likes your own reply or your own post.
- **1:1 Human Ratio.** One real reply can trigger at most one like. No loops, no batching, no background activity, no feed scraping.
- **Always Reversible.** Every auto-like shows a quick **Undo** option. An undone like is never re-applied automatically.
- **Fail Closed.** If any gate is closed, any guardrail applies, or confidence is below the threshold, nothing happens.
- **Privacy-First.** Classification should run locally or on-device whenever possible. Comment text is not stored, profiled, or sold.
- **Platform-Respectful.** Designed as a native accessibility and UX feature proposal, or as a strictly user-triggered, opt-in browser assist. Never a growth-hacking bot.
- **Context-Aware.** The classifier reads the parent post as well as the comment, because the same words can be kind, sarcastic, or inappropriate depending on context.

---

## Repository Structure

```text
auto-like-after-positive-reply/
├── README.md                 # Overview, the 3-gate rule, and the definition of "positive"
├── SPEC.md                   # Technical specification and classifier contract
├── LICENSE                   # MIT License
└── examples/
    ├── edge-cases.json       # 36 labeled benchmark cases across all categories
    └── validate.py           # Zero-dependency validator for the benchmark
```

---

## Quick Start

Requires Python 3.8 or newer. No packages to install.

```bash
git clone https://github.com/Darvo-cell/auto-like-after-positive-reply.git
cd auto-like-after-positive-reply
python3 examples/validate.py
```

The validator checks that the benchmark is valid JSON, that every case has the required fields and valid labels, and that the decision invariants hold. It then prints a summary of case counts by category and exits with code `0` on success.

To validate a different file:

```bash
python3 examples/validate.py path/to/other-cases.json
```

---

## Roadmap

1. **Open Specification and Test Suite.** Finalize the positivity rubric and publish the labeled benchmark of positive, sarcastic, condolence, neutral, and spam edge cases. *(Included in this repository.)*
2. **Lightweight Classifier.** Build a fast, small reference classifier (local JavaScript/WebGPU or Python) tuned to minimize false positives, evaluated against the benchmark.
3. **Minimal Browser Extension (Manifest V3).** Prototype the opt-in toggle and the Undo toast on one platform first (for example X or YouTube), with no external servers.
4. **Native Feature Proposal.** Package the specification, benchmark results, and demo as an open UX proposal for social platforms.

---

## Contributing

Contributions are welcome, especially new edge cases. When adding a case to `examples/edge-cases.json`:

- Include a short `parent_post_context` so sarcasm, condolences, and humor make sense.
- Use one of the category and guardrail names defined above.
- Explain the expected decision in one crisp `rationale` sentence.
- Run `python3 examples/validate.py` before opening a pull request.

Cases that reasonable people would judge differently are valuable. Label them `ambiguous_low_confidence` and say why in the rationale.

---

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Dany Desjardins.
