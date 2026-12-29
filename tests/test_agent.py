import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stellar_shift.agent import Ledger, PaymentAgent, PolicyError, Task

DEST = "G" + "A" * 55

def make():
    a = PaymentAgent(Ledger([{"kind": "earned", "amount": 40.0, "label": "x"}]))
    a.add_task(Task("t1", "demo", 25, 0.8, 1.0))
    return a

def test_ranking_by_ev():
    a = make(); a.add_task(Task("t2", "moon", 500, 0.02, 10))
    assert a.ranked_tasks()[0].id == "t1"

def test_unapproved_cannot_pay():
    a = make(); r = a.prepare_payout("t1", DEST, 10)
    try: a.check_payable(r); assert False
    except PolicyError: pass

def test_overspend_refused():
    a = make(); r = a.prepare_payout("t1", DEST, 50); a.approve(r)
    try: a.check_payable(r); assert False
    except PolicyError: pass

def test_approved_within_budget_ok():
    a = make(); r = a.prepare_payout("t1", DEST, 25); a.approve(r); a.check_payable(r)

def test_cap_and_address():
    a = make()
    for bad in [("t1", "notakey", 5), ("t1", DEST, 101), ("t1", DEST, 0), ("nope", DEST, 5)]:
        try: a.prepare_payout(*bad); assert False
        except PolicyError: pass

def test_memo_fits_stellar_limit():
    a = make(); r = a.prepare_payout("t1", DEST, 5)
    assert len(r.memo.encode()) <= 28 and r.memo == "shift:t1"

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"): fn(); print("ok", name)
    print("ALL TESTS PASS")
