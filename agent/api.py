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


# ---------- Dashboard: dark "neon glass" style, plain HTML, CSS and SVG ----------
STYLE = """
:root{--text:#f4f2ff;--muted:#9d98bd;--line:rgba(255,255,255,.09);--pink:#ff4fd8;--violet:#8b5cf6;--cyan:#22d3ee}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;font-family:system-ui,sans-serif;color:var(--text);
 background:radial-gradient(700px 500px at 8% -5%,rgba(139,92,246,.38),transparent 70%),
 radial-gradient(700px 500px at 100% 15%,rgba(34,211,238,.20),transparent 70%),
 radial-gradient(800px 600px at 55% 110%,rgba(255,79,216,.22),transparent 70%),#07060f;background-attachment:fixed}
.wrap{max-width:1200px;margin:auto;padding:28px 20px}
h1{margin:0;font-size:44px;font-weight:800;letter-spacing:5px;text-transform:uppercase;color:#fff;
 text-shadow:0 0 6px #fff,0 0 14px var(--pink),0 0 30px var(--pink),0 0 55px var(--violet),0 0 80px var(--cyan);
 animation:glow 3s ease-in-out infinite alternate}
@keyframes glow{from{filter:brightness(.85)}to{filter:brightness(1.2)}}
@media (prefers-reduced-motion:reduce){h1{animation:none}}
h2{margin:0 0 12px;font-size:16px;font-weight:600}
.muted{color:var(--muted);font-size:13px}
.glass{background:linear-gradient(145deg,rgba(255,255,255,.07),rgba(255,255,255,.02));border:1px solid var(--line);
 border-radius:20px;padding:20px;box-shadow:0 10px 40px rgba(0,0,0,.45)}
.top{display:grid;grid-template-columns:minmax(280px,1fr) 1.4fr;gap:16px;margin:22px 0 16px}
.hero{display:flex;gap:20px;align-items:center}
.ring{flex:none;width:128px;height:128px;border-radius:50%;display:grid;place-items:center;
 background:conic-gradient(var(--c) calc(var(--s)*1%),rgba(255,255,255,.08) 0);box-shadow:0 0 34px -6px var(--c)}
.ring div{width:104px;height:104px;border-radius:50%;background:#100d1f;display:grid;place-items:center;font-size:34px;font-weight:700}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}
.stats .glass b{display:block;font-size:34px;margin-top:4px;text-shadow:0 0 18px var(--c)}
.stats .glass{border-top:2px solid var(--c)}
svg{width:100%;height:auto;display:block}
.table{margin-top:16px;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:12px 10px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:500}
tr:hover td{background:rgba(139,92,246,.08)}
.badge{display:inline-block;padding:4px 12px;border-radius:99px;font-weight:600;color:var(--c);
 border:1px solid var(--c);box-shadow:0 0 14px -3px var(--c)}
.deploy{--c:#34f5a4}.approval{--c:#ffc247}.block{--c:#ff4d6d}
.chart{position:relative}
.point{position:absolute;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;cursor:pointer}
.point:hover,.point:focus{box-shadow:0 0 0 2px var(--c),0 0 18px var(--c);z-index:2}
.tip{display:none;position:absolute;bottom:34px;left:50%;transform:translateX(-50%);white-space:nowrap;
 padding:10px 14px;border-radius:12px;background:#141027;border:1px solid var(--c);box-shadow:0 0 20px -4px var(--c);
 font-size:13px;line-height:1.6}
.point:hover .tip,.point:focus .tip{display:block}
.tip.left{left:0;transform:none}.tip.right{left:auto;right:0;transform:none}
.tip.below{bottom:auto;top:34px}
.path{margin-top:8px;color:var(--muted)}.path ol{margin:4px 0;padding-left:20px}
@media (max-width:760px){.top{grid-template-columns:1fr}}
"""


def chart(releases):
    """Line chart of the last 20 risk scores, oldest on the left."""
    points = sorted(releases, key=lambda r: r["id"])[-20:]
    if not points:
        return "<p class='muted'>No releases yet</p>"
    # One x position per release; score 0 is at the bottom, 100 at the top
    step = 1000 / max(len(points) - 1, 1)
    xy = [(40 + (i * step if len(points) > 1 else 500), 200 - r["score"] * 1.8)
          for i, r in enumerate(points)]
    line = " ".join(f"{x:.0f},{y:.0f}" for x, y in xy)
    guides = "".join(
        f"<line x1='40' x2='1040' y1='{200 - v * 1.8:.0f}' y2='{200 - v * 1.8:.0f}' "
        f"stroke='{color}' stroke-dasharray='4 6' opacity='.45'/>"
        f"<text x='0' y='{204 - v * 1.8:.0f}' fill='#9d98bd' font-size='12'>{v}</text>"
        for v, color in ((30, "#34f5a4"), (70, "#ff4d6d")))
    dots = "".join(
        f"<circle class='{r['decision']}' cx='{x:.0f}' cy='{y:.0f}' r='5' fill='var(--c)'/>"
        for (x, y), r in zip(xy, points))
    # An invisible hover area over each dot, holding its details box
    hovers = ""
    for (x, y), r in zip(xy, points):
        # keep the box inside the chart near the edges and the top
        side = "left" if x < 200 else "right" if x > 850 else ""
        side += " below" if y < 90 else ""
        hovers += (f"<div class='point {r['decision']}' tabindex='0' "
                   f"style='left:{x / 10.5:.2f}%;top:{y / 2.15:.2f}%'>"
                   f"<div class='tip {side}'><b>{escape(r['version'])}</b><br>Score: {r['score']}<br>"
                   f"Decision: {r['decision']}<br>Status: {r['status']}<br>"
                   f"Outcome: {r['outcome'] or '-'}</div></div>")
    return f"""<div class="chart"><svg viewBox="0 0 1050 215" role="img" aria-label="Risk score trend">
<defs>
 <linearGradient id="stroke" x1="0" x2="1050" y1="0" y2="0" gradientUnits="userSpaceOnUse">
  <stop offset="0" stop-color="#ff4fd8"/><stop offset=".5" stop-color="#8b5cf6"/><stop offset="1" stop-color="#22d3ee"/>
 </linearGradient>
 <linearGradient id="fill" x1="0" x2="0" y1="0" y2="1">
  <stop offset="0" stop-color="#8b5cf6" stop-opacity=".45"/><stop offset="1" stop-color="#8b5cf6" stop-opacity="0"/>
 </linearGradient>
</defs>
{guides}
<polygon points="{xy[0][0]:.0f},200 {line} {xy[-1][0]:.0f},200" fill="url(#fill)"/>
<polyline points="{line}" fill="none" stroke="url(#stroke)" stroke-width="3" stroke-linejoin="round"
 style="filter:drop-shadow(0 0 6px #8b5cf6)"/>
{dots}</svg>{hovers}</div>"""


def latest_card(releases):
    """Big score ring for the newest release."""
    if not releases:
        return "<div class='glass'><h2>Latest release</h2><p class='muted'>Nothing assessed yet</p></div>"
    r = max(releases, key=lambda item: item["id"])
    return (f"<div class='glass hero {r['decision']}'>"
            f"<div class='ring' style='--s:{r['score']}'><div>{r['score']}</div></div>"
            f"<div><div class='muted'>Latest release</div><h2>{escape(r['version'])}</h2>"
            f"<span class='badge'>{r['decision']}</span>"
            f"<p class='muted'>Status: {r['status']}<br>Outcome: {r['outcome'] or '-'}</p></div></div>")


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
                 f"<td><b>{escape(r['version'])}</b></td><td>{r['score']}</td>"
                 f"<td><span class='badge {r['decision']}'>{r['decision']}</span></td>"
                 f"<td>{r['status']}</td><td>{r['outcome'] or '-'}</td>"
                 f"<td>{escape(why)}{advice}</td></tr>")

    # Summary cards, counted from the releases shown (latest 50)
    totals = [("Releases", len(releases), "#8b5cf6")]
    totals += [(label, sum(r["decision"] == key for r in releases), color) for label, key, color in
               (("Deploy", "deploy", "#34f5a4"), ("Needed approval", "approval", "#ffc247"),
                ("Blocked", "block", "#ff4d6d"))]
    cards = "".join(f"<div class='glass' style='--c:{color}'><span class='muted'>{label}</span><b>{n}</b></div>"
                    for label, n, color in totals)

    return f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="30"><title>Release Guard</title><style>{STYLE}</style>
<div class="wrap">
<header><h1>Release Guard</h1><div class="muted">Risk decisions for every release</div></header>
<div class="top">{latest_card(releases)}<div class="stats">{cards}</div></div>
<section class="glass"><h2>Risk score trend</h2>{chart(releases)}</section>
<section class="glass table"><h2>Releases</h2>
<table><tr><th>ID</th><th>Time</th><th>Version</th><th>Score</th><th>Decision</th>
<th>Status</th><th>Outcome</th><th>Why</th></tr>
{rows or '<tr><td colspan="8">No releases yet</td></tr>'}</table></section></div>"""
