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
    result = agent.assess(request, db.recent_failures())
    status = {"deploy": "approved", "approval": "pending", "block": "blocked"}
    details = {key: result[key] for key in
               ("base_score", "reasons", "llm_points", "llm_reason")}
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


@app.get("/", response_class=HTMLResponse, dependencies=protected)
def dashboard():
    colors = {"deploy": "#1a7f37", "approval": "#9a6700", "block": "#cf222e"}
    rows = ""
    for r in db.latest():
        d = r["details"]
        why = "; ".join(d["reasons"] + [f"LLM +{d['llm_points'] or 0}: {d['llm_reason']}"])
        # escape() stops text from a release running as HTML
        rows += (f"<tr><td>{r['id']}</td><td>{r['created_at']:%d %b %H:%M} UTC</td>"
                 f"<td>{escape(r['version'])}</td><td>{r['score']}</td>"
                 f"<td style='color:{colors[r['decision']]}'><b>{r['decision']}</b></td>"
                 f"<td>{r['status']}</td><td>{r['outcome'] or '-'}</td>"
                 f"<td>{escape(why)}</td></tr>")
    return f"""<!doctype html><meta charset="utf-8"><title>Release Guard</title>
<style>body{{font-family:sans-serif;margin:2rem}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:6px 10px;text-align:left}}</style>
<h1>Release Guard</h1>
<table><tr><th>ID</th><th>Time</th><th>Version</th><th>Score</th><th>Decision</th>
<th>Status</th><th>Outcome</th><th>Why</th></tr>
{rows or '<tr><td colspan="8">No releases yet</td></tr>'}</table>"""
