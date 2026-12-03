"""Regression tests for the BridgeBot Discord Draft Agent API (health, samples, draft pipeline, identifiers, KB, runs)."""
import os
import pytest
import requests

# End-to-end against a running server with real Claude calls; offline tests are in test_unit_*.py.
if not os.environ.get("REACT_APP_BACKEND_URL"):
    pytest.skip("REACT_APP_BACKEND_URL not set: end-to-end tests need a running server", allow_module_level=True)
BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
T = 180


@pytest.fixture(scope="module")
def s():
    x = requests.Session()
    x.headers.update({"Content-Type": "application/json"})
    if os.environ.get("DRAFT_AGENT_ACCESS_KEY"):
        x.headers["X-Access-Key"] = os.environ["DRAFT_AGENT_ACCESS_KEY"]
    return x


@pytest.fixture(scope="module")
def samples(s):
    r = s.get(f"{BASE_URL}/api/samples", timeout=30)
    assert r.status_code == 200
    return {x["key"]: x for x in r.json()["samples"]}


def _draft(s, sample, dry_run=True):
    p = {**sample["payload"], "dry_run": dry_run}
    r = s.post(f"{BASE_URL}/api/draft", json=p, timeout=T)
    assert r.status_code == 200, r.text[:500]
    return r.json()


# Health
def test_health(s):
    d = s.get(f"{BASE_URL}/api/health", timeout=30).json()
    assert d["ok"] is True
    assert d["kb"]["mode"] == "mock"
    assert d["gridscan"]["mode"] == "mock"
    assert d["default_model"] == "claude-sonnet-5-5"


# Samples
def test_samples_count(samples):
    assert len(samples) == 6


# Draft pipeline - one per sample
def test_night_correction_saved(s, samples):
    d = _draft(s, samples["night-correction"], dry_run=False)
    pytest.night_run = d
    ex = {m["id"] for m in d["conversation"]["excluded"]}
    assert {"102", "104"} <= ex
    inc = {m["id"] for m in d["conversation"]["included"]}
    assert {"101", "103", "105"} <= inc
    ids = [i for i in d["identifiers"] if i["type"] == "payment_address"]
    assert len(ids) == 2 and ids[0]["valid"] is False and ids[1]["valid"] is True
    assert d["saved"] is True
    lk = d["live"]["lookups"]
    assert any(l["value"].startswith("addr1qxrnfjs") and l["intent"] in ("token_receipts", "address_balance", "address_transactions") for l in lk), lk
    assert not any(l["value"] == ids[0]["value"] for l in lk)
    print("night status", d["status"], d["draft"]["reply"][:300])
    assert d["status"] == "draft"


def test_staff_answered(s, samples):
    d = _draft(s, samples["staff-answered"])
    assert d["status"] == "skipped"
    assert d["saved"] is False


def test_tx_vs_block(s, samples):
    d = _draft(s, samples["tx-vs-block"])
    assert d["conversation"]["boundary"] == "thread"
    assert "300" in {m["id"] for m in d["conversation"]["excluded"]}
    types = sorted(i["type"] for i in d["identifiers"])
    assert types == ["block_hash", "tx_hash"]
    print("txblock status", d["status"], [ (l["kind"], l["intent"]) for l in d["live"]["lookups"]])
    assert d["status"] in ("draft", "needs_review")


def test_no_evidence(s, samples):
    d = _draft(s, samples["no-evidence"])
    print("noevid", d["status"], d["draft"]["reason"])
    assert d["status"] == "needs_review"
    assert d["draft"]["reply"] == "Needs agent review"


def test_stake_rewards(s, samples):
    d = _draft(s, samples["stake-rewards-lookup"])
    kinds = {l["kind"] for l in d["live"]["lookups"]}
    print("stake", d["status"], [(l["kind"], l["intent"]) for l in d["live"]["lookups"]])
    assert "stake_address" in kinds
    assert d["status"] in ("draft", "needs_review")


def test_truncated_address(s, samples):
    d = _draft(s, samples["truncated-address"])
    assert d["identifiers"][0]["valid"] is False
    assert d["live"]["lookups"] == []
    print("trunc", d["status"], d["draft"]["reply"][:200])
    assert d["status"] in ("draft", "needs_review")


# Validation errors
def test_bad_trigger_400(s, samples):
    p = {**samples["night-correction"]["payload"], "trigger_message_id": "nope", "dry_run": True}
    r = s.post(f"{BASE_URL}/api/draft", json=p, timeout=30)
    assert r.status_code == 400
    assert "nope" in r.json()["detail"]


def test_empty_messages_422(s):
    r = s.post(f"{BASE_URL}/api/draft", json={"trigger_message_id": "1", "messages": []}, timeout=30)
    assert r.status_code == 422


def test_unknown_model_400(s, samples):
    p = {**samples["night-correction"]["payload"], "model": "gpt-x", "dry_run": True}
    r = s.post(f"{BASE_URL}/api/draft", json=p, timeout=30)
    assert r.status_code == 400


# Identifiers
def test_identifiers(s, samples):
    from_samples = "addr1qxrnfjsv0el7amx6hkkyfgvt94gk69q6apsncfqsyrvy9uf50dqrz3fddqzrmvsu8k7p5yt0xcu2tpqwhv370nhxz5mqyp52tn"
    text = (f"addr {from_samples} and {from_samples[:-6]} stake1uy68ksp3g5kksppakgwrm0q6z9hnvw99ss8tkgl8emnp2ds9ghpxn "
            "my tx 709b55bd3da0f5a838125bd0ee20c5bfdd7caba173912d4281cae816b79a201b is pending. "
            "Explorer shows block 887152c7800bcbf02a286b8c56ecc19cb5453b163904c85c9ad59a6622ef1ad1")
    ids = s.post(f"{BASE_URL}/api/identifiers", json={"text": text}, timeout=30).json()["identifiers"]
    assert [i["type"] for i in ids] == ["payment_address", "payment_address", "stake_address", "tx_hash", "block_hash"]
    assert [i["valid"] for i in ids] == [True, False, True, True, True]


def test_identifiers_ambiguous(s):
    ids = s.post(f"{BASE_URL}/api/identifiers", json={"text": "what is " + "a" * 64}, timeout=30).json()["identifiers"]
    assert ids[0]["type"] == "ambiguous_hash" and ids[0]["valid"] is False


# KB
def test_kb_search(s):
    d = s.post(f"{BASE_URL}/api/kb/search", json={"query": "staking rewards delegation"}, timeout=30).json()
    assert d["mode"] == "mock" and len(d["results"]) > 0
    r = d["results"][0]
    assert isinstance(r["score"], float) and "rrf" in r and "bm25" in r and "similarity" in r
    scores = [x["score"] for x in d["results"]]
    assert scores == sorted(scores, reverse=True)


def test_kb_entries(s):
    d = s.get(f"{BASE_URL}/api/kb/entries", timeout=30).json()
    assert d["mode"] == "mock" and len(d["entries"]) > 0


# Runs
def test_runs_list_and_get(s):
    run = getattr(pytest, "night_run", None)
    if not run:
        pytest.skip("no saved run")
    runs = s.get(f"{BASE_URL}/api/runs", timeout=30).json()["runs"]
    assert any(r["id"] == run["run_id"] for r in runs)
    d = s.get(f"{BASE_URL}/api/runs/{run['run_id']}", timeout=30).json()
    assert d["id"] == run["run_id"] and d["result"]["status"] == run["status"]
    assert "_id" not in d


def test_run_404(s):
    assert s.get(f"{BASE_URL}/api/runs/does-not-exist", timeout=30).status_code == 404
