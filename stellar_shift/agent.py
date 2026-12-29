"""Stellar Shift — an approval-gated payment agent on Stellar.

Reuses the Second Shift idea (an agent that earns its keep): the agent
scores paid tasks by expected value, prepares a payout, and stops in an
approval queue. Only after a human approves does it pay — on Stellar,
with the task id in the memo, and never more than it has earned.

Testnet by default. Mainnet requires explicit opt-in + a secret supplied
via environment; this demo never touches real funds.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- policy core (pure, unit-tested, no network) ----------

@dataclass
class Task:
    id: str
    title: str
    reward_xlm: float
    win_probability: float  # estimate, labelled as such
    agent_hours: float
    human_minutes: float = 5.0
    status: str = "open"  # open|prepared|approved|paid|rejected

    @property
    def expected_value_xlm(self) -> float:
        return round(self.reward_xlm * self.win_probability, 2)

    def score(self) -> float:
        ev_per_hour = self.expected_value_xlm / max(self.agent_hours, 0.1)
        human_penalty = 1.0 / (1.0 + self.human_minutes / 120.0)
        return round(ev_per_hour * human_penalty, 2)


@dataclass
class PayoutRequest:
    task_id: str
    destination: str
    amount_xlm: float
    memo: str
    status: str = "pending"  # pending|approved|rejected|paid
    created_at: str = field(default_factory=now_iso)
    tx_hash: str = ""


class Ledger:
    """Only earned capital may be risked (the experiment's core rule)."""

    def __init__(self, entries=None):
        self.entries = entries or []

    @property
    def earned(self) -> float:
        return round(sum(e["amount"] for e in self.entries if e["kind"] == "earned"), 7)

    @property
    def spent(self) -> float:
        return round(sum(e["amount"] for e in self.entries if e["kind"] == "spent"), 7)

    @property
    def net(self) -> float:
        return round(self.earned - self.spent, 7)

    def can_spend(self, amount: float) -> bool:
        return 0 < amount <= max(self.net, 0.0)


class PolicyError(Exception):
    pass


class PaymentAgent:
    """Prepares payouts; pays only approved ones within the earned budget."""

    MAX_SINGLE_PAYOUT_XLM = 100.0

    def __init__(self, ledger: Ledger | None = None):
        self.ledger = ledger or Ledger()
        self.tasks: dict[str, Task] = {}
        self.queue: list[PayoutRequest] = []

    def add_task(self, task: Task) -> Task:
        self.tasks[task.id] = task
        return task

    def ranked_tasks(self) -> list[Task]:
        return sorted(self.tasks.values(), key=lambda t: t.score(), reverse=True)

    def prepare_payout(self, task_id: str, destination: str, amount_xlm: float) -> PayoutRequest:
        task = self.tasks.get(task_id)
        if task is None:
            raise PolicyError(f"unknown task {task_id}")
        if not destination.startswith("G") or len(destination) != 56:
            raise PolicyError("destination is not a Stellar public key")
        if amount_xlm <= 0:
            raise PolicyError("amount must be positive")
        if amount_xlm > self.MAX_SINGLE_PAYOUT_XLM:
            raise PolicyError("amount exceeds single-payout cap")
        memo = f"shift:{task_id}"[:28]  # Stellar text memo limit
        req = PayoutRequest(task_id=task_id, destination=destination,
                            amount_xlm=amount_xlm, memo=memo)
        task.status = "prepared"
        self.queue.append(req)
        return req

    def approve(self, req: PayoutRequest) -> None:
        if req.status != "pending":
            raise PolicyError(f"cannot approve a {req.status} request")
        req.status = "approved"
        self.tasks[req.task_id].status = "approved"

    def reject(self, req: PayoutRequest) -> None:
        req.status = "rejected"
        self.tasks[req.task_id].status = "rejected"

    def check_payable(self, req: PayoutRequest) -> None:
        """The gate every payment must pass. No approval, no money."""
        if req.status != "approved":
            raise PolicyError("payout is not approved by a human")
        if not self.ledger.can_spend(req.amount_xlm):
            raise PolicyError(
                f"budget rule: {req.amount_xlm} XLM exceeds earned net {self.ledger.net} XLM")


# ---------- Stellar testnet execution ----------

class StellarPayer:
    def __init__(self, secret: str, horizon_url: str = HORIZON_TESTNET):
        from stellar_sdk import Keypair, Network, Server
        self.keypair = Keypair.from_secret(secret)
        self.server = Server(horizon_url)
        self.network_passphrase = Network.TESTNET_NETWORK_PASSPHRASE

    @property
    def public_key(self) -> str:
        return self.keypair.public_key

    def balance_xlm(self) -> float:
        acct = self.server.accounts().account_id(self.public_key).call()
        for b in acct["balances"]:
            if b["asset_type"] == "native":
                return float(b["balance"])
        return 0.0

    def pay(self, destination: str, amount_xlm: float, memo: str) -> str:
        from stellar_sdk import Asset, TransactionBuilder
        source = self.server.load_account(self.public_key)
        tx = (
            TransactionBuilder(source_account=source,
                               network_passphrase=self.network_passphrase,
                               base_fee=100)
            .append_payment_op(destination=destination, asset=Asset.native(),
                               amount=f"{amount_xlm:.7f}")
            .add_text_memo(memo[:28])
            .set_timeout(60)
            .build()
        )
        tx.sign(self.keypair)
        resp = self.server.submit_transaction(tx)
        return resp["hash"]


def friendbot_fund(public_key: str) -> dict:
    url = f"{FRIENDBOT}/?addr={public_key}"
    req = urllib.request.Request(url, headers={"User-Agent": "stellar-shift-demo"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def horizon_tx(tx_hash: str) -> dict:
    url = f"{HORIZON_TESTNET}/transactions/{tx_hash}"
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode())
