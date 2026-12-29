# Stellar Shift — an approval-gated payment agent on Stellar

An agent that earns its keep should also be able to *pay* its way — safely.
Stellar Shift scores paid tasks by expected value, prepares payouts to
workers/reviewers, and stops in a **human approval queue**. Only after a
human approves does it pay, on Stellar, with the task id in the transaction
memo — and it can never pay out more than it has earned.

Built for **Stellar Hacks: Full Orbit** (DoraHacks, Dec 2026). It reuses the
policy core of [Second Shift](https://github.com/kavirostudio-create/second-shift)
(EV scoring, earned-only ledger, approval queue) and adds real Stellar
execution via the official `stellar-sdk`.

## Why Stellar

Agent payouts are small, frequent and cross-border — exactly where Stellar
shines: ~5-second finality, sub-cent fees, and a memo field that ties every
payment to the task it settles. The ledger rule ("only earned capital may
be risked") is enforced in code *before* a transaction is even built.

## Safety model

1. **No approval, no money.** `check_payable()` refuses any payout a human
   has not approved.
2. **Earned-only budget.** Payouts cannot exceed net earned XLM.
3. **Single-payout cap** (100 XLM) and address/memo validation.
4. **Testnet by default.** The demo uses throwaway friendbot accounts;
   testnet XLM has no value. No real funds are touched.

## Proof it runs (Stellar testnet, 2026-12-29)

Agent account: `GDLREXBFXL3TGEES57SUD6DSGIETSMGN6R2HRI25EZ25RAPZIPJ46SIQ`

| Task | Amount | Memo | Transaction |
|---|---|---|---|
| task-001 worker payout | 25 XLM | `shift:task-001` | [`090f535d…95199`](https://stellar.expert/explorer/testnet/tx/090f535de30e656939001a2ba293fd6627d0d0644ca9ee90d1fa9b8cef295199) |
| task-002 reviewer payout | 10 XLM | `shift:task-002` | [`e89ec85b…ef4e`](https://stellar.expert/explorer/testnet/tx/e89ec85b537ce1ace304c205d905f4605d1c993cd153a26a6576998802d1ef4e) |

The demo also attempts a 50 XLM payout against 40 XLM earned — policy
refuses it before any transaction exists. Full record: `demo_result.json`.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_agent.py     # policy unit tests (offline)
.venv/bin/python stellar_shift/demo.py   # live testnet end-to-end demo
```

The demo creates fresh testnet accounts, funds them via friendbot, ranks
tasks, refuses an overspend, pays two approved payouts and verifies both
on Horizon. Secrets of the throwaway accounts are written to
`demo_accounts.json` (gitignored, testnet-only, no value).

## Layout

- `stellar_shift/agent.py` — policy core (tasks, EV scoring, ledger,
  approval queue) + `StellarPayer` (Horizon testnet execution)
- `stellar_shift/demo.py` — end-to-end live demo
- `tests/test_agent.py` — offline policy tests
- `demo_result.json` — recorded proof of the run above

## Roadmap

- USDC payouts via trustlines for stable-value task settlement
- Soroban escrow contract: funds lock on approval, release on delivery
- Path payments so workers receive their preferred asset
- Mainnet mode behind explicit opt-in and hardware-backed signing

## Disclosure

Built with AI assistance (Muse Spark 1.3) during the hackathon period;
policy core adapted from our own Second Shift project, Stellar integration
written for this event. All demo funds are testnet-only.
