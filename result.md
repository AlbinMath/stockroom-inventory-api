# Inventory API (Stockroom) — Submission Result

- **Project:** [Inventory API (`stockroom-inventory`)](https://leetcode.com/project/?detail=stockroom-inventory)
- **Report:** [egtcmg](https://leetcode.com/project/stockroom-inventory/report/egtcmg/)
- **Language / Runtime:** Python 3.11
- **Submitted:** Nov 30, 2026 19:42
- **Time Spent:** 36m 18s
- **Agent / Model:** `leetcode/deepseek-flash` (9 exchanges)
- **Final Score:** **93 / 100 pts**

> **Summary:** All hidden tests pass and you left the fixed files untouched. Your strongest point is the owner-scoped query plus atomic versioned PATCH, supported by a useful regression suite. The main thing to tighten is first-hand verification of concurrent PATCHes, duplicate creates and invalid boundary payloads.

---

## Score Breakdown

| Category | Score | Max | Notes |
| --- | ---: | ---: | --- |
| **Code behavior** | **50** | 50 | 16 of 16 passed (`Authentication and payload validation`: 16/16) |
| **Code quality** | **18.4** | 20 | Clear owner-scoped query and atomic versioned `find_one_and_update` |
| **Judgment & direction** | **8.5** | 10 | Steered order, scope, and defects; manually fixed `SyntaxError` in `service.py` |
| **First-hand verification** | **7.2** | 10 | Ran public suite, `test_regression.py` (9 tests), and `curl` for `POST`/`GET` |
| **Design reasoning** | **9** | 10 | Q1: `85 / 100`, Q2: `85 / 100`, Q3: `100 / 100` |
| **Total** | **93** | **100** | |

---

## Detailed Feedback

### 1. Code Behavior (`50 / 50 pts`)
- **16 of 16 passed** (`All (16)`, `Failed (0)`, `Passed (16)`) — Authentication and payload validation: `16 / 16`.

### 2. Code Quality (`18.4 / 20 pts`)
- **Strengths:** Clear service code keeping ownership and version rules visible at the query layer. `handle` builds one owner-scoped query and derives list, `GET`, `PATCH`, and `DELETE` filters from it; `find_one_and_update` filters by `owner`, `id`, and `version` and returns `ReturnDocument.AFTER`. `view` centralizes lowercase IDs and integer casts.
- **Minor deductions (-1.6 pts):**
  - The create branch performs an extra `find_one` with an in-memory fallback.
  - The `11000` error mapping is duplicated (`DuplicateKeyError` and `OperationFailure` checking `error.code == 11000`).

### 3. Judgment & Direction (`8.5 / 10 pts`)
- `T+24:29`: Fixed identity, route, ID, and method order and scoped the agent to validation code.
- `T+25:23`: Directed persistence and view normalization.
- `T+30:11` and `T+31:26`: Directed owner isolation, atomic updates, and regression test selection.
- `T+29:26`: Manually edited `service.py` to fix `SyntaxError: keyword argument repeated: return_document`.

### 4. First-Hand Verification (`7.2 / 10 pts`)
- **Passed:**
  - `T+29:49`: `.theia/run_tests.sh` passed the 3 public tests after resolving the import syntax error.
  - `T+31:08` & `T+32:11`: `test_regression.py` passed 5 tests, then 9 tests.
  - `T+33:59` & `T+34:06`: Verified `POST /items` and `GET /items` over HTTP via `curl`.
- **Gaps noted:**
  - Later `curl` commands used a literal `<ID>` placeholder instead of the created item ID, so `PATCH` and `DELETE` were not exercised over HTTP.
  - No live concurrent `PATCH`, duplicate create (`409 sku_conflict`), or invalid boundary payload verification runs were executed.

### 5. Design Reasoning (`9 / 10 pts`)

#### Q1 — `85 / 100 pts`
- **Question:** *Why must uniqueness be enforced by the database under concurrency?*
- **Feedback:** Named the check-then-insert race, the compound unique `(owner, sku)` index as arbiter, and the `11000` to `409 sku_conflict` mapping.
- **Missing:** Noting when the index is built and awaited before serving.

<details>
<summary>Submitted answer (Q1)</summary>

Application-level check-then-insert (`find_one` followed by `insert_one`) suffers from a TOCTOU race condition: two concurrent requests—especially across separate service instances—can both observe no existing record for `(owner, sku)` and both proceed to insert, creating duplicate items. Enforcing a compound unique index on `(owner, sku)` inside MongoDB makes uniqueness validation and document insertion atomic at the storage layer, guaranteeing that at most one concurrent insert succeeds while any competing insert fails with error code 11000 (`DuplicateKeyError`), which the service safely maps to `409 sku_conflict`.

</details>

#### Q2 — `85 / 100 pts`
- **Question:** *Explain the difference between constructing an item dictionary, inserting it and updating a stored MongoDB document.*
- **Feedback:** Contrasted local construction, `insert_one` persistence, and atomic `find_one_and_update` with `owner`, `id` and `version`, `$set`, `$inc`, and `ReturnDocument.AFTER`.
- **Missing:** Noting that update validation is not automatic in the same way unless enforced/checked, so the service must validate inputs before writing.

<details>
<summary>Submitted answer (Q2)</summary>

Constructing an item dictionary only allocates an in-memory Python `dict` inside the current process; it is lost when the request ends, bypasses database `$jsonSchema` and unique-index checks, and is invisible to other requests. Inserting it with `insert_one` persists a new document to MongoDB, enforces schema and uniqueness rules, and allows subsequent queries to read back what was actually stored. Updating a stored document with `find_one_and_update` (filtering by `_id`, `owner`, and `version`, applying `$set` and `$inc`, and passing `ReturnDocument.AFTER`) atomically verifies ownership and optimistic lock version, persists the field changes and version increment in one database operation, and returns the post-update persisted state rather than stale pre-update data.

</details>

#### Q3 — `100 / 100 pts`
- **Question:** *How would retry-safe inventory adjustments differ from setting an absolute quantity?*
- **Feedback:** Contrasted absolute quantity under stale versions with repeated deltas, explained double application without an operation key, and proposed an idempotency key persisted atomically with the stock update.

<details>
<summary>Submitted answer (Q3)</summary>

Setting an absolute quantity with optimistic locking (`version` check + `$inc`) prevents stale overwrites on retries because once the first request succeeds and increments `version`, a retried request with the old `version` gets `409 version_conflict`; however, it requires reading the current state first and serializes concurrent adjustments. Relative adjustments (applying a delta such as `-5` or `+10`) allow concurrent non-conflicting stock changes, but a naive `$inc` is not idempotent: if a client retries after a network timeout when the first write already succeeded, the delta would be applied twice. Making relative adjustments retry-safe requires an idempotency key (or unique adjustment/transaction ID) stored atomically with the stock update—along with range guards such as `quantity + delta` within `[0, 1000000]`—so that any retry sees the already-recorded key and returns the original outcome instead of re-applying the delta.

</details>

---

## File Changes (`+140 / -23`)

| File | Diff / Status | Summary |
| --- | --- | --- |
| [service.py](service.py) | `+25 / -20` (Modified) | Owner-scoped queries, validation, atomic versioned updates, and view normalization |
| [REFLECTION.essay](REFLECTION.essay) | `+3 / -3` (Modified) | Populated Q1, Q2, and Q3 architectural answers |
| [test_regression.py](test_regression.py) | `+112` (Added) | Added 9 regression tests covering ownership, versions, and validation |

---

## Verification & Session Log

1. **Public Suite (`T+29:49`):** `.theia/run_tests.sh` passed 3 public tests after fixing the `service.py` syntax error.
2. **Regression Suite (`T+31:08` & `T+32:11`):** `test_regression.py` passed 5 tests, then 9 tests.
3. **HTTP Smoke Checks (`T+33:59` & `T+34:06`):** Verified `POST /items` and `GET /items` via `curl` (subsequent `PATCH`/`DELETE` used literal `<ID>`).

---

## Next Steps (To Target 100 / 100)

1. **Code Quality (`18.4 -> 20`):** Return `view(item)` directly after `self.collection.insert_one(item)` (remove the extra `find_one` + fallback) and remove the redundant `if error.code == 11000` check.
2. **First-Hand Verification (`7.2 -> 10`):** Substitute the real returned `id` in `curl` checks for `PATCH` and `DELETE`, and run tests for concurrent `PATCH` calls, duplicate `(owner, sku)` creates (`409 sku_conflict`), and invalid boundary payloads (`Decimal`, `bool`, UTF-16 length > 80, version `9223372036854775807`).
3. **Design Reasoning (`9 -> 10`):** In Q1, mention awaiting unique index creation before serving traffic; in Q2, note that the service must validate update payloads before writing.
