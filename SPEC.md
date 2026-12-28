# Auto-Like After Positive Reply — Technical Specification

**Version:** 0.1.0 (draft) · **Status:** Open specification · **License:** MIT

This document defines the decision logic, classifier contract, and safety rules for Auto-Like After Positive Reply. It is platform-neutral: it can guide a native platform feature or a strictly user-triggered, opt-in browser assist.

The key words **MUST**, **MUST NOT**, **SHOULD**, and **MAY** are to be interpreted as described in RFC 2119.

---

## 1. Scope

Auto-Like After Positive Reply operates **only on replies** (comments replying to another person's post or comment) for now. It decides whether to add **one** like to that parent post or comment. It never triggers on standalone top-level posts, never likes the user's own reply or own post, never writes comments, never follows accounts, never reads the feed, and never acts without a reply submitted by the user.

---

## 2. The 3-Gate State Machine

### 2.1 States

| State | Description |
|---|---|
| `IDLE_OFF` | Default state. The feature is off. No evaluation ever runs. |
| `IDLE_ON` | The user has opted in. Waiting for the user to submit a comment. |
| `EVALUATING` | A comment submitted by the user is being classified. |
| `LIKED_PENDING_UNDO` | The parent was auto-liked and the **Auto-liked · Undo** toast is visible. |
| `DONE` | The evaluation finished. The next comment submission starts a new evaluation. |

### 2.2 Transitions

| From | Event | Condition | Action | To |
|---|---|---|---|---|
| `IDLE_OFF` | User turns toggle ON | — | Store opt-in locally | `IDLE_ON` |
| `IDLE_ON` | User turns toggle OFF | — | Cancel any pending evaluation | `IDLE_OFF` |
| `IDLE_ON` | Passive activity (scroll, view, hover, page load) | — | None | `IDLE_ON` |
| `IDLE_ON` | User submits a comment | Gate 1 and Gate 2 pass | Send comment and parent context to classifier | `EVALUATING` |
| `EVALUATING` | Classifier result | `should_like == true`, parent not already liked, not authored by the user, not previously undone | Like the parent once, show toast | `LIKED_PENDING_UNDO` |
| `EVALUATING` | Classifier result | Any other result, error, or timeout | None (fail closed) | `DONE` |
| `LIKED_PENDING_UNDO` | User taps **Undo** | — | Remove the like, record "undone" for this parent | `DONE` |
| `LIKED_PENDING_UNDO` | Toast times out | — | Keep the like | `DONE` |
| `DONE` | User submits another comment | Still opted in | Start a new evaluation | `EVALUATING` |
| `DONE` | User turns toggle OFF | — | None | `IDLE_OFF` |

### 2.3 Invariants

1. **Fail closed.** If the opt-in state is unknown, the classifier errors, times out, returns malformed output, or returns confidence below the threshold, the result MUST be no action.
2. **Off by default.** The feature MUST start in `IDLE_OFF` for every user.
3. **User-initiated only.** An evaluation MUST be triggered only by a comment submission made by the user. Background timers, feed scans, and page loads MUST NOT trigger evaluation.
4. **1:1 ratio.** One submitted comment MUST produce at most one like.
5. **Never like twice.** If the parent is already liked by the user, the feature MUST NOT act.
6. **Never re-like after Undo.** If the user undid an auto-like on a parent, the feature MUST NOT auto-like that same parent again.
7. **Guardrails win.** Any triggered guardrail forces `should_like: false`, regardless of `is_positive` or confidence.
8. **Replies only; never self-like.** The feature MUST trigger only on replies to another person's post or comment (never on standalone posts). The like MUST apply only to that parent post or comment — it MUST NOT like the user's own reply, MUST NOT like a parent post or comment authored by the user themselves, and MUST NOT like any other content.

---

## 3. Classifier Contract

### 3.1 Input

| Field | Type | Required | Description |
|---|---|---|---|
| `comment` | string | Yes | The exact text the user submitted. |
| `parent_post_context` | string | Yes | Short text of the post or comment being replied to. Needed to detect sarcasm, condolences, and context-dependent humor. |
| `reply_target_type` | string | No | `"post"` or `"comment"`. Informational only. |
| `threshold` | number | No | Confidence threshold to apply. Defaults to `0.85`. |

The classifier SHOULD run locally or on-device. Input text MUST NOT be retained after the decision is returned, except for the minimal local record needed to honor the Undo rules.

### 3.2 Output

| Field | Type | Description |
|---|---|---|
| `should_like` | boolean | Final decision. `true` only if every gate and rule passes. |
| `is_positive` | boolean | Whether the comment expresses positive intent, before guardrails are applied. |
| `category` | string | One of `gratitude`, `encouragement`, `celebration`, `shared_humor`, `constructive_enthusiasm`, or `other`. |
| `guardrail` | string or null | One of `sarcasm`, `condolence_or_grief`, `neutral_question`, `polite_disagreement`, `spam_or_self_promo`, `ambiguous_low_confidence`, or `null`. |
| `confidence` | number | Confidence in the decision, from `0.0` to `1.0`. |
| `reason` | string | One short, human-readable sentence explaining the decision. |

### 3.3 Decision Rule

```text
should_like = is_positive
              AND category is a positive category
              AND guardrail is null
              AND confidence >= threshold
```

Gates 1 and 2 are checked by the host feature before the classifier is called. The classifier is responsible for Gate 3 only.

### 3.4 Examples

Positive comment, auto-like:

```json
{
  "should_like": true,
  "is_positive": true,
  "category": "gratitude",
  "guardrail": null,
  "confidence": 0.96,
  "reason": "Direct thanks and praise for a clear explanation."
}
```

Positive-sounding words, blocked by a guardrail:

```json
{
  "should_like": false,
  "is_positive": false,
  "category": "other",
  "guardrail": "sarcasm",
  "confidence": 0.91,
  "reason": "\"Oh great\" and the eye-roll emoji signal irony about a third outage."
}
```

Positive intent, but below the threshold:

```json
{
  "should_like": false,
  "is_positive": true,
  "category": "encouragement",
  "guardrail": "ambiguous_low_confidence",
  "confidence": 0.71,
  "reason": "The comment may be supportive, but the tone is unclear."
}
```

---

## 4. Confidence Threshold

The default threshold is **0.85**. Users or implementers MAY choose a strictness preset. The threshold MUST NOT be set below **0.75**.

| Preset | Threshold | Intended use |
|---|---|---|
| `strict` | `0.92` | Fewest possible mistakes; likes only very clear positive comments. |
| `balanced` | `0.85` | Default. Good balance between coverage and caution. |
| `relaxed` | `0.78` | Slightly more auto-likes, still clearly above the floor. |
| *(floor)* | `0.75` | Hard minimum. Lower values MUST be rejected or clamped to `0.75`. |

Lowering the threshold never disables guardrails. A triggered guardrail blocks the like at any threshold.

---

## 5. Guardrail Precedence

Guardrails are evaluated together with positivity, and they take precedence:

1. If **any** guardrail is triggered, the output MUST set `guardrail` to that guardrail's name and `should_like` to `false`, even if `is_positive` is `true`.
2. If several guardrails apply, the classifier SHOULD report the most protective one, in this order: `condolence_or_grief`, `sarcasm`, `spam_or_self_promo`, `polite_disagreement`, `neutral_question`, `ambiguous_low_confidence`.
3. If no guardrail applies but confidence is below the threshold, the classifier MUST set `guardrail` to `ambiguous_low_confidence` and `should_like` to `false`.
4. `should_like: true` REQUIRES `guardrail: null`.

Context matters. A warm, supportive reply to a post about loss, illness, an accident, or another serious event falls under `condolence_or_grief`, even when the words themselves are kind.

---

## 6. Undo UX and Safety Caps

### 6.1 Undo

- After every auto-like, the feature MUST show a brief, non-blocking toast: **Auto-liked · Undo**.
- The toast SHOULD stay visible for about 3 to 5 seconds and MUST be reachable by keyboard and screen readers.
- Tapping **Undo** MUST remove the like immediately.
- After an Undo, the feature MUST NOT auto-like the same parent again (Invariant 6).

### 6.2 Rate and Safety Caps

| Rule | Requirement |
|---|---|
| Scope (v0.1) | **Replies only.** Never triggers on standalone top-level posts. |
| Self-likes | **Forbidden.** MUST NOT like the user's own reply or own post. |
| Likes per reply | At most **1** like per submitted reply. |
| Background activity | **None.** No timers, polling, auto-scroll, or feed scanning. |
| Batching | **Not allowed.** Queued or bulk likes are prohibited. |
| Already liked | Skip silently. |
| Previously undone | Skip silently. |
| Edited replies | An edit MUST NOT trigger a new auto-like for the same submission. |
| Deleted replies | If the user deletes the reply while the toast is visible, the feature SHOULD undo the like. |
| Processing location | Local or on-device processing is preferred. Remote classification, if unavoidable, MUST be disclosed and MUST NOT retain comment text. |
| Telemetry | No comment content in analytics. At most, local counters the user can see and clear. |

---

## 7. Benchmark

[`examples/edge-cases.json`](examples/edge-cases.json) contains 36 labeled cases covering every positive category and every guardrail. Each case records the parent post context, the comment, the expected decision, the category, the guardrail, an optional minimum confidence, and a short rationale.

Run the validator with:

```bash
python3 examples/validate.py
```

A reference classifier SHOULD be evaluated against this benchmark and SHOULD report false positives (auto-likes on cases where `expected_should_like` is `false`) separately, because a wrong like is more harmful than a missed one.
