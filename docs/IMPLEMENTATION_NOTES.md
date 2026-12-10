# NIGHT WATCH — Implementation Notes

Source of truth:
- `Night_Watch_Problem_Statement.pdf` (PS)
- `Night_Watch_Rule_Language.pdf` (RL)
- `Night_Watch_Night_0.json` (Night 0 practice dataset)

---

## 1. Public HTTP Endpoints (PS §5)

- `GET /health` -> HTTP 200 `{"status": "ok"}` (must respond within 90s on cold start).
- `POST /decide` -> Accepts one JSON event object, processes synchronously within 8s timeout, returns HTTP 200 decision JSON or HTTP 400 / 409 / 422 `{"error": "<CODE>"}`.

---

## 2. Event Envelope & All 15 Event Types (PS §7)

### Envelope (required on every event)
- `session_id`: `str` (non-empty)
- `seq`: `int` (>= 1, strictly not `bool`)
- `type`: `str` (one of the 15 event types)
- `ts`: `str` (`YYYY-MM-DDTHH:MM:SS+06:00`, whole seconds, Bangladesh time, strictly increasing with `seq`)
- `received_at`: `str` (`YYYY-MM-DDTHH:MM:SS+06:00`, never used for ordering or feature windows)
- Unknown extra fields may appear on any event and MUST be ignored.

### Event Types & Required Fields (PS §7.3–7.7)
All listed fields are required and non-null, EXCEPT:
- `memo` on `TRANSFER` and `MFS_CASHOUT` (may be absent or `null`)
- `counterparty.first_seen` on `TRANSFER` (key is required, value is `YYYY-MM-DD` string or `null`)

1. `SESSION_START`: `config`
   - `config.night_start`: timestamp
   - `config.night_end`: timestamp
   - `config.hold_capacity_per_hour`: int (>= 0)
   - `config.gap_timeout_ms`: int (>= 0, 1500 ms in every night)
   - `config.accounts`: list of `{account_id: str, customer_id: str, balance: int}`
   - `config.rules`: ruleset `{version: str, default: {decision: "APPROVE"|"HOLD"|"DECLINE", reason: reason_code}, rules: [{id: str, priority: int, enabled: bool, text: str}]}`
2. `SESSION_END`: (no extra fields)
3. `LOGIN`: `customer`, `device_id` (str), `geo` (str), `success` (bool)
4. `SIM_SWAP`: `customer`
5. `DEVICE_CHANGE`: `customer`, `old_device_id` (str), `new_device_id` (str)
6. `PASSWORD_RESET`: `customer`, `device_id` (str), `method` (str)
7. `BENEFICIARY_ADD`: `customer`, `beneficiary` (`{account_id: str, bank: str, name: str}`)
8. `TRANSFER`: `customer`, `account_id` (str), `amount` (int > 0), `rail` (`NPSB|BEFTN|RTGS|INTERNAL`), `device_id` (str), `geo` (str), `counterparty` (`{account_id: str, bank: str, name: str, first_seen: YYYY-MM-DD|null}`), `memo` (optional str|null)
9. `MFS_CASHOUT`: `customer`, `account_id` (str), `amount` (int > 0), `agent_id` (str), `geo` (str), `memo` (optional str|null)
10. `CARD_TXN`: `customer`, `account_id` (str), `amount` (int > 0), `card_id` (str), `merchant` (`{id: str, category: str, country: str}`), `entry_mode` (`ONLINE|POS`)
11. `BILL_PAY`: `customer`, `account_id` (str), `amount` (int > 0), `biller_category` (str)
12. `SALARY_CREDIT`: `customer`, `account_id` (str), `amount` (int > 0), `source` (str)
13. `REMITTANCE_IN`: `customer`, `account_id` (str), `amount` (int > 0), `source_country` (str)
14. `RULES_UPDATE`: `rules` (ruleset object)
15. `ANALYST_VERDICT`: `ref_seq` (int >= 1), `verdict` (`FRAUD|LEGIT`)

### Customer Block (PS §7.5)
- `id`: `str`
- `segment`: `STUDENT | SALARIED | BUSINESS | ELDERLY | EXPAT_FAMILY | GENERAL`
- `age_band`: `18-25 | 26-35 | 36-45 | 46-59 | 60+`
- `account_age_days`: `int` (>= 0)
- `last_active_days`: `int` (>= 0)
- `avg_monthly_out`: `int` (>= 0)
- `home_geo`: `str`

---

## 3. Error Responses & Validation Rules (PS §8.4, RL §1.8)

| HTTP | Code | Condition | Consumes seq? | Mutates state? |
|---|---|---|---|---|
| 400 | `MALFORMED_JSON` | Body is not valid JSON or not a JSON object | No | No |
| 400 | `MISSING_FIELD` | Required field absent or `null` (except `memo` and `counterparty.first_seen` value) | No | No |
| 400 | `INVALID_FIELD` | Wrong type or impossible value (bool as int, amount <= 0, seq <= 0, unknown enum, bad timestamp/date) | No | No |
| 400 | `UNKNOWN_TYPE` | `type` not one of the 15 types | No | No |
| 400 | `UNKNOWN_SESSION` | `session_id` has had no `SESSION_START` | No | No |
| 400 | `UNKNOWN_ACCOUNT` | Money event `account_id` or `INTERNAL` transfer `counterparty.account_id` not in `config.accounts` | No | No |
| 409 | `PAYLOAD_MISMATCH` | Same `seq` already seen (processed or pending) with a different JSON payload | No | No |
| 409 | `STALE_SEQ` | Event arrives after night already moved past its `seq` without it | No | No |
| 422 | `COMPILATION_FAILED` | Failed to compile English rules in valid `SESSION_START` or `RULES_UPDATE` | **Yes** | `SESSION_START`: creates session with config & accounts and empty rules (`[]`); `RULES_UPDATE`: keeps previous ruleset |

---

## 4. Event Ordering, Idempotency & Concurrency (PS §6, §6.2)

- Each `session_id` has completely isolated state and its own `asyncio.Lock`.
- `SESSION_START` (`seq = 1`) initializes the session.
- Duplicate with same `seq` and identical payload returns exact stored status & body (even 422, and even if rules changed later).
- Duplicate with same `seq` and different payload returns `409 PAYLOAD_MISMATCH`.
- Out-of-order (`seq > next_seq`): buffered in `pending[seq]`, starts/maintains a gap timer for `gap_timeout_ms` (1500 ms). HTTP request awaits completion outside the lock.
- When `next_seq` arrives: processed immediately, then all contiguous buffered `pending` entries (`next_seq, next_seq+1, ...`) are drained and processed in `seq` order, waking their waiting HTTP requests.
- When gap timer expires: `next_seq` is marked skipped/given up, `next_seq` advances past the gap, and contiguous `pending` entries are drained. Any later arrival for a skipped `seq` returns `409 STALE_SEQ`.
- Consecutive gaps: gap deadline is anchored to `earliest_pending.arrived_at + gap_timeout_ms` so multiple consecutive gaps do not exceed the 8s HTTP request timeout.

---

## 5. Banking Mechanics & Decision Pipeline (PS §10)

### Money-In vs Money-Out
- Money-in: `SALARY_CREDIT`, `REMITTANCE_IN`.
- Money-out: `TRANSFER`, `MFS_CASHOUT`, `CARD_TXN`, `BILL_PAY`.
- Money events: both kinds together.

### Exact Pipeline Order (PS §10.2)
For valid, non-duplicate money events processed in `seq` order:
1. **Money coming in**: Credit `amount` to `account_id` (even if frozen). Respond `APPROVE`, `reason_codes: ["NONE"]`, `matched_rules: []`, `actions: []`, `balance_after`, `explanation`. Skip steps 2–6.
2. **Frozen account**: If `account_id` is frozen -> `DECLINE`, `reason_codes: ["ACCOUNT_FROZEN"]`, `matched_rules: []`, `actions: []`, `balance_after`, `explanation`.
3. **Funds**: If `available_balance < amount` -> `DECLINE`, `reason_codes: ["INSUFFICIENT_FUNDS"]`, `matched_rules: []`, `actions: []`, `balance_after`, `explanation`.
4. **Rule engine**: Evaluate enabled rules of live ruleset sorted by `(priority, id)`. Compute all `facts` read by enabled rules of live ruleset.
5. **Hold capacity**: If step 4 decision is `HOLD` and `holds_taken_in_dhaka_hour[(date, hour)] >= config.hold_capacity_per_hour`:
   - `decision` becomes `APPROVE`
   - `reason_codes` becomes `["HOLD_CAPACITY_EXCEEDED"]`
   - `matched_rules` does NOT change.
   - Else if `HOLD`: increment hour's hold count (never decremented when resolved).
6. **Freeze**: If final decision is `DECLINE` and any matched `DECLINE` rule has `freeze == true`:
   - `actions = [{"type": "FREEZE", "account_id": account_id}]`
   - Mark `account_id` frozen permanently for the rest of the night.
   - Otherwise `actions = []`.
7. **Apply and store**:
   - `APPROVE`: `available_balance -= amount`; if `TRANSFER` with `rail == "INTERNAL"`, credit `counterparty.account_id` immediately.
   - `HOLD`: `available_balance -= amount` (reserved); record open hold under `seq`. Do NOT credit `INTERNAL` receiver yet.
   - `DECLINE`: no balance change.
   - Set `balance_after = account.available_balance`, store response under `seq`, append event to history.

### Analyst Verdicts (PS §10.4)
- Always returns `ACK` response.
- If `ref_seq` is an earlier processed `TRANSFER` and `verdict == "FRAUD"`, mark `counterparty.account_id` as `confirmed_fraud` for the rest of the night (regardless of the transfer's decision).
- If stored decision for `ref_seq` was `HOLD` and still open:
  - `FRAUD`: release reserved amount back to sender (`available_balance += amount`), close hold.
  - `LEGIT`: capture hold (sender balance stays reduced); if `INTERNAL` `TRANSFER`, credit receiving `A-` account; close hold.
- Otherwise no money effect.

---

## 6. Rule Language, Operators & Compilation (RL §1)

- Rules sorted by `(priority, id)` ascending (code-point order). `enabled == false` rules are skipped.
- Operators: `eq`, `neq`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `contains_any`, `is_missing`.
- Strict JSON types: `bool` is NOT `int` (`isinstance(x, bool)` rejected for numeric).
- Missing/null/type-mismatch -> `false` for ALL operators except `is_missing` (including `neq` and `not_in`!). `not` flips `false` to `true`.
- `eq`/`neq` strings: exact case-sensitive, no trimming.
- `contains_any`: Unicode NFC normalization + `.lower()` on both sides; empty-string element matches any present string; empty array is `false`; non-string fact is `false`.
- Undefined concepts (not in Keyword Table RL §2) compile into a missing-fact reference so they evaluate as missing (`false` or `is_missing -> true`) and are omitted from `facts` in responses.

---

## 7. Complete Facts & Features Inventory (RL §2)

- **Event fields (`event.<path>`)**: dotted lookup on current event; absent or `null` -> missing; `""` -> present; never echoed in `facts`.
- **8 Built-in facts**:
  1. `account.balance` (money-out)
  2. `txn.hour` (money-out, Dhaka hour 0–23)
  3. `txn.geo_is_home` (money-out with `geo`)
  4. `txn.amount_pct_of_monthly_avg` (`(amount * 100) // max(1, avg_monthly_out)`, money-out)
  5. `counterparty.is_new` (`TRANSFER` only)
  6. `counterparty.first_seen_days` (`TRANSFER` with non-null `first_seen`, calendar days in Dhaka)
  7. `counterparty.confirmed_fraud` (`TRANSFER` only)
  8. `counterparty.mins_since_beneficiary_add` (`TRANSFER` only, full minutes since customer's latest `BENEFICIARY_ADD` for same `account_id`)
- **45 Concrete Features (`f.<name>`)**:
  - `f.agents_90m` *(includes current)*
  - `f.bills_20m`
  - `f.card_30m`, `f.card_cnt_5m`, `f.card_count_10m`, `f.card_max_120m` *(includes current)*, `f.card_max_30m`, `f.card_txn_15m`
  - `f.cash_count_60m`, `f.cash_max_45m`, `f.cashouts_10m`
  - `f.cp_senders_30m` *(includes current)*
  - `f.cust_amt_60m`
  - `f.dev_big_60m`, `f.dev_fail_30m`, `f.dev_people_60m`, `f.devices_60m`
  - `f.failed_25m`, `f.failed_logins_20m`, `f.failed_logins_30m`, `f.failed_logins_45m`, `f.failed_logins_60m`
  - `f.last_memo`, `f.last_out_memo`, `f.last_reset_method`
  - `f.mins_since_device_change`, `f.mins_since_fail`, `f.mins_since_login`, `f.mins_since_out`, `f.mins_since_reset`, `f.mins_since_sim_swap`
  - `f.new_device`
  - `f.out_cnt_60m`, `f.out_count_10m`, `f.out_count_15m`, `f.out_count_20m`, `f.out_count_25m`, `f.out_count_30m`
  - `f.out_new_sum_90m`, `f.out_sum_30m_inc` *(includes current)*, `f.out_sum_15m`, `f.out_sum_30m`, `f.out_sum_60m`, `f.out_sum_90m`
  - `f.payers_60m`, `f.senders_15m` *(includes current)*, `f.senders_to_cp_60m` *(includes current)*
  - `f.small_card_10m`, `f.tr_max_60m`

---

## 8. Documented Ambiguities & Design Choices

1. **Multiple matched rules (`stop: false`) decision precedence**:
   - PS §10.2 step 6 states: *"The final decision is DECLINE and any matched DECLINE rule has 'freeze': true"*. This implies multiple rules (possibly with different decisions) can match when `stop` is `false`, and a `DECLINE` decision is preserved even if other rules matched. We use severity precedence `DECLINE > HOLD > APPROVE`.
   - `reason_codes`: collected in rule evaluation order; `"NONE"` is excluded when non-`"NONE"` codes exist, and duplicate reason codes are deduplicated preserving first-seen order (or `["NONE"]` if empty).
2. **Consecutive gap timeouts**:
   - PS §6.2 specifies `gap_timeout_ms = 1500` and `HTTP timeout = 8 s`. Anchoring each gap deadline to `earliest_pending.arrived_at + gap_timeout_ms` ensures an event waiting behind multiple gaps does not wait `k * 1500 ms` and exceed the 8s timeout, while still giving every wave the full 1500 ms from arrival.
3. **Undefined keywords in English rule texts**:
   - RL §1.6 item 5 and §1.4 state that anything not in the Keyword Table counts as a missing fact rather than raising `422 COMPILATION_FAILED` (since PS §8.4 says `422` is *"Never the expected answer"*). Our compiler emits a non-table placeholder fact (evaluated as missing) and excludes non-table names from `facts` in the response.
