"""End-to-end testnet demo: fund -> score -> approve -> pay -> verify.

Creates throwaway testnet accounts (friendbot XLM has no value), runs the
agent policy, executes two real testnet payments and prints explorer links.
Secrets are written to demo_accounts.json locally and never committed.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from stellar_sdk import Keypair
from stellar_shift.agent import (Ledger, PaymentAgent, StellarPayer, Task,
                                 friendbot_fund, horizon_tx, now_iso)

ROOT = Path(__file__).resolve().parent.parent


def main() -> dict:
    agent_kp, worker_kp, reviewer_kp = Keypair.random(), Keypair.random(), Keypair.random()
    for name, kp in [("agent", agent_kp), ("worker", worker_kp), ("reviewer", reviewer_kp)]:
        friendbot_fund(kp.public_key)
        print(f"funded {name}: {kp.public_key}")

    # The agent "earned" 40 XLM earlier (testnet demo income) — only that
    # may be risked. A 50 XLM payout must be refused by policy.
    ledger = Ledger([{"kind": "earned", "amount": 40.0, "label": "demo bounty win"}])
    agent = PaymentAgent(ledger)
    agent.add_task(Task("task-001", "Fix AsyncAPI studio changeset", 25, 0.8, 1.5))
    agent.add_task(Task("task-002", "Review Prism Arena build", 10, 0.9, 0.5))
    agent.add_task(Task("task-003", "Moonshot grant application", 500, 0.02, 10))
    print("ranked:", [(t.id, t.score()) for t in agent.ranked_tasks()])

    payer = StellarPayer(agent_kp.secret)
    print("agent balance before:", payer.balance_xlm())

    results = {"network": "stellar-testnet", "at": now_iso(),
               "agent_account": agent_kp.public_key,
               "worker_account": worker_kp.public_key,
               "reviewer_account": reviewer_kp.public_key, "payments": []}

    # 1) Overspend attempt — policy must refuse before any tx is built.
    big = agent.prepare_payout("task-003", worker_kp.public_key, 50.0)
    agent.approve(big)
    try:
        agent.check_payable(big)
        print("ERROR: overspend was allowed")
    except Exception as e:
        print("policy refused overspend:", e)
        results["policy_refusal"] = str(e)
    agent.reject(big)

    # 2) Two approved payouts within budget: worker 25 XLM, reviewer 10 XLM.
    for task_id, dest, amount in [("task-001", worker_kp.public_key, 25.0),
                                  ("task-002", reviewer_kp.public_key, 10.0)]:
        req = agent.prepare_payout(task_id, dest, amount)
        agent.approve(req)          # human gate
        agent.check_payable(req)    # budget gate
        tx_hash = payer.pay(dest, amount, req.memo)
        req.status, req.tx_hash = "paid", tx_hash
        agent.tasks[task_id].status = "paid"
        ledger.entries.append({"kind": "spent", "amount": amount, "label": task_id})
        verified = horizon_tx(tx_hash)
        print(f"paid {amount} XLM for {task_id}: {tx_hash} "
              f"(horizon successful={verified.get('successful')}, memo={verified.get('memo')})")
        results["payments"].append({
            "task_id": task_id, "amount_xlm": amount, "memo": req.memo,
            "destination": dest, "tx_hash": tx_hash,
            "explorer": f"https://stellar.expert/explorer/testnet/tx/{tx_hash}",
            "horizon_successful": verified.get("successful")})

    results["ledger"] = {"earned": ledger.earned, "spent": ledger.spent, "net": ledger.net}
    results["agent_balance_after"] = payer.balance_xlm()
    print("ledger:", results["ledger"], "balance after:", results["agent_balance_after"])

    (ROOT / "demo_result.json").write_text(json.dumps(results, indent=2))
    (ROOT / "demo_accounts.json").write_text(json.dumps({
        "note": "throwaway testnet keys, no value, do not commit",
        "agent_secret": agent_kp.secret, "worker_secret": worker_kp.secret,
        "reviewer_secret": reviewer_kp.secret}, indent=2))
    return results


if __name__ == "__main__":
    main()
