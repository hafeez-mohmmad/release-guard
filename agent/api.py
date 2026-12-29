"""Risk agent API and dashboard."""
import os
import secrets
from contextlib import asynccontextmanager
from html import escape
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

import agent
import db
from path import path_to_deploy
from scoring import Release


class AssessRequest(Release):
    version: str = Field(min_length=1, max_length=100)


class Approval(BaseModel):
    approved: bool
    approver: str = Field(min_length=1, max_length=100)


class Outcome(BaseModel):
    outcome: Literal["success", "failed"]


def login(given: HTTPBasicCredentials = Depends(HTTPBasic())):
    """Username and password check. With no password set, nobody gets in."""
    user = os.getenv("AGENT_USER", "admin")
    password = os.getenv("AGENT_PASSWORD", "")
    ok = (secrets.compare_digest(given.username.encode(), user.encode())
          & secrets.compare_digest(given.password.encode(), password.encode()))
    if not (password and ok):
        raise HTTPException(401, "Wrong login", headers={"WWW-Authenticate": "Basic"})


@asynccontextmanager
async def lifespan(_):
    db.init()
    yield


app = FastAPI(title="Release Guard Agent", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)
protected = [Depends(login)]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/assess", dependencies=protected)
def assess(request: AssessRequest):
    failures = db.recent_failures()
    result = agent.assess(request, failures)
    status = {"deploy": "approved", "approval": "pending", "block": "blocked"}
    details = {key: result[key] for key in
               ("base_score", "reasons", "llm_points", "llm_reason")}
    if result["score"] > 30:  # say how to get to an automatic deploy
        details["path"] = path_to_deploy(request, failures, result["llm_points"] or 0)
    return db.add(request.version, result["score"], result["decision"],
                  status[result["decision"]], details)


@app.post("/releases/{release_id}/approval", dependencies=protected)
def approval(release_id: int, body: Approval):
    status = "approved" if body.approved else "rejected"
    row = db.approve(release_id, status, body.approver)
    if not row:
        raise HTTPException(409, "Release is not waiting for approval")
    return row


@app.post("/releases/{release_id}/outcome", dependencies=protected)
def outcome(release_id: int, body: Outcome):
    row = db.set_outcome(release_id, body.outcome)
    if not row:
        raise HTTPException(409, "Release was not approved or already has an outcome")
    return row


@app.get("/releases", dependencies=protected)
def releases():
    return db.latest()


STYLE = """
:root{--bg:#f4f6fb;--card:#fff;--text:#1b2333;--muted:#667085;--line:#e4e7ec}
@media (prefers-color-scheme:dark){:root{--bg:#0f1420;--card:#19202f;--text:#e8ecf4;--muted:#98a2b3;--line:#2b3447}}
body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--text)}
header{padding:28px 32px;color:#fff;background:linear-gradient(120deg,#4338ca,#0e7490)}
header h1{margin:0}header p{margin:6px 0 0;opacity:.85}
main{padding:24px 32px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:16px}
.card,.table{background:var(--card);border:1px solid var(--line);border-radius:12px}
.card{padding:16px;color:var(--muted)}.card b{display:block;font-size:30px;color:var(--text)}
.table{margin-top:24px;overflow-x:auto}
table{border-collapse:collapse;width:100%}
th,td{padding:12px 14px;text-align:left;border-bottom:1px solid var(--line);font-size:14px}
th{color:var(--muted)}
.badge{padding:3px 10px;border-radius:99px;color:#fff;font-weight:600}
.deploy{background:#15803d}.approval{background:#a16207}.block{background:#b91c1c}
.bar{width:90px;height:6px;border-radius:9px;background:var(--line);margin-top:4px}
.bar div{height:6px;border-radius:9px}
.path{margin-top:8px}.path ol{margin:4px 0;padding-left:20px}
"""


@app.get("/", response_class=HTMLResponse, dependencies=protected)
def dashboard():
    releases = db.latest()
    rows = ""
    for r in releases:
        d = r["details"]
        why = "; ".join(d["reasons"] + [f"LLM +{d['llm_points'] or 0}: {d['llm_reason']}"])
        # escape() stops text from a release running as HTML
        advice = ""
        path = d.get("path")  # older releases have none
        if path:
            note = "" if path["reachable"] else " (above 30, so no automatic deploy)"
            steps = "".join(f"<li>{escape(step)}</li>" for step in path["steps"])
            advice = (f"<div class='path'><b>Path to deploy</b><ol>{steps}</ol>"
                      f"Predicted score: {path['score']}{note}</div>")
        rows += (f"<tr><td>#{r['id']}</td><td>{r['created_at']:%d %b %H:%M} UTC</td>"
                 f"<td><b>{escape(r['version'])}</b></td>"
                 f"<td>{r['score']}<div class='bar'><div class='{r['decision']}' "
                 f"style='width:{r['score']}%'></div></div></td>"
                 f"<td><span class='badge {r['decision']}'>{r['decision']}</span></td>"
                 f"<td>{r['status']}</td><td>{r['outcome'] or '-'}</td>"
                 f"<td>{escape(why)}{advice}</td></tr>")

    # Summary cards, counted from the releases shown (latest 50)
    totals = [("Releases", len(releases))]
    totals += [(label, sum(r["decision"] == key for r in releases)) for label, key in
               (("Deploy", "deploy"), ("Needed approval", "approval"), ("Blocked", "block"))]
    cards = "".join(f"<div class='card'>{label}<b>{n}</b></div>" for label, n in totals)

    return f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="30"><title>Release Guard</title><style>{STYLE}</style>
<header><h1>Release Guard</h1><p>Risk decisions for every release</p></header>
<main><div class="cards">{cards}</div><div class="table">
<table><tr><th>ID</th><th>Time</th><th>Version</th><th>Score</th><th>Decision</th>
<th>Status</th><th>Outcome</th><th>Why</th></tr>
{rows or '<tr><td colspan="8">No releases yet</td></tr>'}</table></div></main>"""
