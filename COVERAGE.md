# Requirements → Current-LangGraph Coverage (validation)

Source of requirements: 233 clean requirements extracted from Carlos's 2 winin
walkthrough videos (Mongo `winin_requirements.requirements_clean`), classified
against the current implementation (Mongo `.coverage`).

Raw classifier tally (7B, directional — some noise): **27 covered · 62 partial · 144 missing**.
Curated capability-level matrix below (grounded in code, not the raw tally).

## Capability coverage matrix

| Process / requirement (video evidence) | Current LangGraph | Verdict |
|---|---|---|
| Email → deposit **detection** ("AI analyzes emails to detect deposits") | `deposit-ingest-graph.ts` | ✅ Covered |
| Deposit **execution** (Adjust Balance / financial-adjustment top-up) | `deposit-graph.ts` + `deposit_subgraph.py` | ✅ Covered |
| **Ledger / non-repudiation** ("builds a local ledger", "non-repudiation") | `audit_store.ts` (strict-zero) | ✅ Covered |
| **Strict-zero** balance verification (drift = stop) | `balance_drift_check` + `strict_zero_check` | ✅ Covered |
| **Customer verification** (name/phone match) | `verify_customer` | ✅ Covered |
| **Reconciliation** local ledger ↔ IWCS | `reconcile-graph.ts` | ✅ Covered |
| **Idempotency** (by email messageId / txn ref) | `idempotency.ts` | ✅ Covered |
| Customer **notifications** (deposit + voucher confirm) | `notify.ts` | ✅ Covered |
| Balance / history **reads** | `/customer-balance-history`, `/list-recent-deposits` | ✅ Covered |
| **Duplicate-deposit rule by amount+person+same-day/second** ("same value twice same day won't post" ×12+5+3) | dedups by **messageId only** — not amount+person+time | ⚠️ **GAP** |
| **Anti-duplicate via gaming-platform history + time-difference** ("check time difference", "analyze gaming platform + historical data") | none | ❌ **Missing** |
| **Rollback / detect-already-posted** ("realized already processed, rolled it back" ×4+3) | no rollback — subgraph is no-retry by design | ❌ **Missing** |
| **Voucher (FTDM) entry automation** (Manage Vouchers / FTDM-2026 screen) | `/voucher` route + `notify` only — **no IWCS voucher-entry subgraph** | ⚠️ **Partial/GAP** |
| **AML enforcement gate** (refuse if excluded/suspended/failed-clawbacks) | fields **captured** (`iwcs-driver.ts`) but **not gated** | ⚠️ **Partial** |
| **Role-based page access** ("operator only accesses page for their name" ×7) | `/role-check` verifies role | ⚠️ Partial |
| **Card / operator management** (Operators/Cards Management screen ×55+) | none | ❌ Missing — **scope?** |

## Verdict
The current LangGraphs **solidly capture the core deposit pipeline**:
detect → verify → dedup(messageId) → execute(adjust-balance) → strict-zero ledger →
reconcile → notify. That path is well-covered and money-safe.

The videos reveal **material processes/rules not yet captured** — these become the
RPA implementation backlog.

## RPA implementation backlog (gaps, prioritised by evidence weight)
1. **Duplicate-deposit business-rule gate** — amount+person+same-day (and same-second)
   refusal, incl. gaming-platform-history + time-difference check. *Highest citation
   count; a money-safety rule the bot does not currently enforce.* — OPEN QUESTION:
   is this enforced by IWCS itself (bot must detect+handle the refusal) or must the
   bot pre-check? Determines design.
2. **Rollback / detect-already-posted** — detect a double-post and roll it back.
   Current subgraph is explicitly no-rollback; needs a compensating flow.
3. **Voucher (FTDM) entry RPA subgraph** — mirror `deposit_subgraph.py` for the
   Manage-Vouchers form (voucher type, original amount, description, expiry, reason).
4. **AML enforcement gate** — refuse/hold deposit when excludedAreas/suspension/
   failedClawbacks indicate a blocked account (data already captured).
5. **Card / operator management** — entire workflow, unimplemented. Likely a
   *separate* scope from the deposit bot — confirm before building.

## Provenance
Every requirement row carries `sources:[{video_id,t_start,evidence_quote}]`.
Query e.g. `db.coverage.find({coverage:"missing"}).sort({n_sources:-1})`.
