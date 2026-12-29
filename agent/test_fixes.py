import agent
import fixes

VULN = dict(kind="vulnerability", severity="HIGH", file="requirements.txt", line=0,
            title="x", fix="Upgrade", code="")
SECRET = {**VULN, "kind": "secret", "title": "key", "fix": "Replace the key"}


def test_secret_is_never_sent(monkeypatch):
    sent = []
    monkeypatch.setattr(agent, "ask_llm", lambda *a: sent.append(a[0]) or "[]")
    fixes.suggest([SECRET, VULN])
    assert "Replace the key" not in sent[0]


def test_bad_answer_keeps_scanner_advice(monkeypatch):
    monkeypatch.setattr(agent, "ask_llm", lambda *a: "oops")
    assert fixes.suggest([VULN])[0]["advice"] == "Upgrade"
