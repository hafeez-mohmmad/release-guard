"""Risk agent API and dashboard."""
import hashlib
import hmac
import os
import secrets
from contextlib import asynccontextmanager
from html import escape
from typing import Literal
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

import agent
import db
from fixes import Finding, fixes_html, suggest
from path import path_to_deploy
from scoring import Release


class AssessRequest(Release):
    version: str = Field(min_length=1, max_length=100)
    findings: list[Finding] = Field(default=[], max_length=10)


class Approval(BaseModel):
    approved: bool
    approver: str = Field(min_length=1, max_length=100)


class Outcome(BaseModel):
    outcome: Literal["success", "failed"]
    reason: str = Field("", max_length=600)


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
    if request.findings:
        details["fixes"] = suggest([f.model_dump() for f in request.findings])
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
    row = db.set_outcome(release_id, body.outcome, body.reason)
    if not row:
        raise HTTPException(409, "Release was not approved or already has an outcome")
    return row


@app.get("/releases", dependencies=protected)
def releases():
    return db.latest()


@app.get("/releases/{release_id}", dependencies=protected)
def release(release_id: int):
    """One release. Jenkins reads this while it waits for a decision."""
    rows = db.query("SELECT * FROM releases WHERE id = %s", (release_id,))
    if not rows:
        raise HTTPException(404, "No such release")
    return rows[0]


def form_token(release_id):
    """Secret value in each button form, so other websites cannot fake a click."""
    key = os.getenv("AGENT_PASSWORD", "").encode()
    return hmac.new(key, f"decide:{release_id}".encode(), hashlib.sha256).hexdigest()


@app.post("/decide/{release_id}", dependencies=protected)
async def decide(release_id: int, request: Request):
    """Handle the Approve and Reject buttons."""
    form = parse_qs((await request.body()).decode())
    token = form.get("token", [""])[0]
    choice = form.get("choice", [""])[0]
    if not secrets.compare_digest(token.encode(), form_token(release_id).encode()):
        raise HTTPException(403, "Reload the dashboard and try again")
    if choice not in ("approved", "rejected"):
        raise HTTPException(422, "Unknown choice")
    if not db.approve(release_id, choice, "dashboard"):
        raise HTTPException(409, "Release is not waiting for approval")
    return RedirectResponse("/", status_code=303)


def buttons(r):
    """Approve and Reject buttons, only for a release waiting for a decision."""
    if r["status"] != "pending":
        return ""
    return (f"<form class='decide' method='post' action='/decide/{r['id']}'>"
            f"<input type='hidden' name='token' value='{form_token(r['id'])}'>"
            "<button class='deploy' name='choice' value='approved'>Approve</button> "
            "<button class='block' name='choice' value='rejected'>Reject</button></form>")


# ---------- Dashboard: dark "neon glass" style, plain HTML, CSS and SVG ----------
STYLE = """
:root{--text:#f4f2ff;--muted:#9d98bd;--line:rgba(255,255,255,.09);--pink:#ff4fd8;--violet:#8b5cf6;--cyan:#22d3ee}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;font-family:system-ui,sans-serif;color:var(--text);
 background:radial-gradient(700px 500px at 8% -5%,rgba(139,92,246,.38),transparent 70%),
 radial-gradient(700px 500px at 100% 15%,rgba(34,211,238,.20),transparent 70%),
 radial-gradient(800px 600px at 55% 110%,rgba(255,79,216,.22),transparent 70%),#07060f;background-attachment:fixed}
.wrap{max-width:1200px;margin:auto;padding:28px 20px}
h1{display:inline-block;margin:0;font-size:40px;font-weight:800;letter-spacing:-.5px;
 background:linear-gradient(90deg,#ff4fd8,#8b5cf6,#22d3ee);-webkit-background-clip:text;background-clip:text;color:transparent}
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
.tip{display:none;position:absolute;bottom:34px;left:50%;transform:translateX(-50%);white-space:nowrap;text-align:center;
 padding:10px 16px;border-radius:14px;background:#141027;border:1px solid var(--line);box-shadow:0 8px 30px rgba(0,0,0,.6)}
.tip strong{display:block;font-size:26px;color:var(--c)}
.point:hover .tip,.point:focus .tip{display:block}
.tip.left{left:0;transform:none}.tip.right{left:auto;right:0;transform:none}
.tip.below{bottom:auto;top:34px}
a{color:inherit;text-decoration:none}
tbody tr{position:relative;cursor:pointer}
td{vertical-align:middle;padding:16px 10px}
.open::after{content:"";position:absolute;inset:0}
.mini{width:70px;height:4px;border-radius:9px;background:var(--line);margin-top:6px}
.mini div{height:4px;border-radius:9px;background:var(--c)}
.pill{display:inline-flex;gap:6px;padding:5px 12px;border-radius:99px;font-size:13px;font-weight:600;
 color:var(--c);background:color-mix(in srgb,var(--c) 14%,transparent)}
.good{--c:#34f5a4}.bad{--c:#ff4d6d}.wait{--c:#ffc247}.idle{--c:#9d98bd}
.modal{display:none;position:fixed;inset:0;z-index:10;padding:20px}
.modal:target{display:grid;place-items:center}
.shade{position:absolute;inset:0;background:rgba(4,3,10,.75);backdrop-filter:blur(6px)}
.sheet{position:relative;width:min(520px,100%);max-height:88vh;overflow:auto;background:#121024;
 border:1px solid var(--line);border-radius:22px;padding:26px;box-shadow:0 0 60px -10px rgba(139,92,246,.6)}
.close{position:absolute;top:16px;right:20px;font-size:26px;color:var(--muted)}
.sheet h3{margin:22px 0 10px;font-size:13px;color:var(--muted);font-weight:600}
.factor{display:flex;justify-content:space-between;font-size:14px;margin-top:10px}
.big{display:flex;align-items:center;gap:14px;margin-top:10px}.big strong{font-size:48px;color:var(--c)}
.note{margin:0;padding:12px 14px;border-radius:12px;background:rgba(255,255,255,.05);font-size:14px;line-height:1.6}
.sheet ol{margin:0;padding-left:20px;font-size:14px;line-height:1.8}
.decide{position:relative;z-index:2;margin-top:8px;white-space:nowrap}
.decide button{cursor:pointer;padding:6px 14px;border-radius:99px;font-weight:600;
 color:var(--c);background:transparent;border:1px solid var(--c)}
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
    # A hover area over each dot: short summary, click for the full details
    hovers = ""
    for (x, y), r in zip(xy, points):
        # keep the box inside the chart near the edges and the top
        side = "left" if x < 200 else "right" if x > 850 else ""
        side += " below" if y < 100 else ""
        hovers += (f"<a class='point {r['decision']}' href='#rel-{r['id']}' "
                   f"style='left:{x / 10.5:.2f}%;top:{y / 2.15:.2f}%'>"
                   f"<span class='tip {side}'><b>{escape(r['version'])}</b>"
                   f"<strong>{r['score']}</strong>{r['decision']}</span></a>")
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


def result_pill(r):
    """One coloured label saying how the release ended."""
    if r["outcome"] == "success":
        kind, text = "good", "&#10003; Success"
    elif r["outcome"] == "failed":
        kind, text = "bad", "&#10007; Failed"
    else:  # no outcome yet, so show where it stands
        kind = {"blocked": "bad", "rejected": "bad", "pending": "wait"}.get(r["status"], "idle")
        text = {"pending": "Waiting"}.get(r["status"], r["status"].capitalize())
    return f"<span class='pill {kind}'>{text}</span>"


def factors(details):
    """Turn reasons like 'Coverage: 15' into (name, points), biggest first."""
    pairs = [reason.rsplit(": ", 1) for reason in details["reasons"]]
    items = [(name, int(points)) for name, points in pairs]
    if details["llm_points"]:
        items.append(("AI review", details["llm_points"]))
    return sorted(items, key=lambda item: -item[1])


def short_why(details):
    """The biggest reason only, for the table."""
    items = factors(details)
    if not items:
        return "<span class='muted'>No risk found</span>"
    name, points = items[0]
    more = f" <span class='muted'>+{len(items) - 1} more</span>" if len(items) > 1 else ""
    return f"{escape(name)}{more}"


def details_popup(r):
    """Full story of one release. Opens when its link is clicked (no JavaScript)."""
    d = r["details"]
    bars = "".join(
        f"<div class='factor'><span>{escape(name)}</span><b>+{points}</b></div>"
        f"<div class='mini' style='width:100%'><div style='width:{min(points, 100)}%'></div></div>"
        for name, points in factors(d)) or "<p class='note'>No risk points</p>"
    note = d["llm_reason"] or "No comment from the AI review"
    advice = ""
    path = d.get("path")  # older releases have none
    if path:
        extra = "" if path["reachable"] else " (above 30, so no automatic deploy)"
        steps = "".join(f"<li>{escape(step)}</li>" for step in path["steps"])
        advice = (f"<h3>Path to deploy</h3><ol>{steps}</ol>"
                  f"<p class='muted'>Predicted score: {path['score']}{extra}</p>")
    advice += fixes_html(d)
    if d.get("rollback"):
        advice += f"<h3>Why it failed</h3><p class='note'>{escape(d['rollback'])}</p>"
    # escape() stops text from a release running as HTML
    return (f"<div class='modal' id='rel-{r['id']}'><a class='shade' href='#_'></a>"
            f"<div class='sheet {r['decision']}'><a class='close' href='#_'>&times;</a>"
            f"<div class='muted'>#{r['id']} &middot; {r['created_at']:%d %b %H:%M} UTC</div>"
            f"<h2>{escape(r['version'])}</h2>"
            f"<div class='big'><strong>{r['score']}</strong><span class='badge'>{r['decision']}</span>"
            f"{result_pill(r)}</div>{buttons(r)}"
            f"<h3>What added to the score</h3>{bars}"
            f"<h3>AI review</h3><p class='note'>{escape(note)}</p>{advice}</div></div>")


def latest_card(releases):
    """Big score ring for the newest release."""
    if not releases:
        return "<div class='glass'><h2>Latest release</h2><p class='muted'>Nothing assessed yet</p></div>"
    r = max(releases, key=lambda item: item["id"])
    return (f"<a href='#rel-{r['id']}' class='glass hero {r['decision']}'>"
            f"<div class='ring' style='--s:{r['score']}'><div>{r['score']}</div></div>"
            f"<div><div class='muted'>Latest release</div><h2>{escape(r['version'])}</h2>"
            f"<span class='badge'>{r['decision']}</span> {result_pill(r)}"
            f"<p class='muted'>Click for details</p></div></a>")


@app.get("/", response_class=HTMLResponse, dependencies=protected)
def dashboard():
    releases = db.latest()
    rows = "".join(
        f"<tr><td><a class='open' href='#rel-{r['id']}'><b>{escape(r['version'])}</b></a>"
        f"<div class='muted'>{r['created_at']:%d %b %H:%M} UTC</div></td>"
        f"<td class='{r['decision']}'>{r['score']}<div class='mini'><div style='width:{r['score']}%'></div></div></td>"
        f"<td><span class='badge {r['decision']}'>{r['decision']}</span></td>"
        f"<td>{result_pill(r)}{buttons(r)}</td><td>{short_why(r['details'])}</td>"
        f"<td class='muted'>View &rsaquo;</td></tr>"
        for r in releases)
    popups = "".join(details_popup(r) for r in releases)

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
<table><thead><tr><th>Release</th><th>Score</th><th>Decision</th><th>Result</th><th>Main reason</th><th></th></tr></thead>
<tbody>{rows or '<tr><td colspan="6">No releases yet</td></tr>'}</tbody></table></section></div>{popups}"""
