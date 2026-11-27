import csv
import io
from datetime import datetime, timezone
import html
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse

from app.routers.dependencies import require_roles
from app.schemas import PlatformSettingsUpdate, RegisterRequest, Role, UserRoleUpdate
from app.store import audit, audit_logs, hackathons, judge_assignments, platform_settings, save_store, submissions, teams, users
from app.core.security import hash_password

router = APIRouter(tags=["Dashboards"])


@router.get("/leaderboard/{hackathon_id}")
def leaderboard(
    hackathon_id: str,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE))],
) -> dict:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    if user["role"] in {Role.ORGANIZER.value, Role.JUDGE.value}:
        from app.routers.dependencies import require_hackathon_access

        require_hackathon_access(user, hackathon_id)
    entries = [item for item in submissions.values() if item["hackathon_id"] == hackathon_id and item.get("score") is not None]
    if user["role"] == Role.PARTICIPANT.value:
        own_team_ids = {
            team["id"] for team in teams.values()
            if team["hackathon_id"] == hackathon_id and user["id"] in team.get("members", [])
        }
        entries = [item for item in entries if item["team_id"] in own_team_ids]
    entries.sort(key=lambda item: item["score"], reverse=True)
    return {"hackathon": hackathons[hackathon_id]["name"], "entries": [{"rank": index, "team": item["team_name"], "project": item["project_name"], "score": item["score"], "risk": item["risk"], "status": item["status"]} for index, item in enumerate(entries, start=1)]}


@router.get("/dashboard/organizer")
def organizer_dashboard(user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))]) -> dict:
    owned_hackathons = {
        event["id"] for event in hackathons.values()
        if user["role"] == Role.ADMIN.value or event.get("host_admin_id") == user["id"]
    }
    scoped_submissions = [item for item in submissions.values() if item["hackathon_id"] in owned_hackathons]
    evaluated = [item for item in scoped_submissions if item["status"] in {"EVALUATED", "ACCEPTED", "FLAGGED"}]
    scores = [float(item["score"]) for item in evaluated if item.get("score") is not None]
    total_submissions = len(scoped_submissions)
    evaluation_progress = round(len(evaluated) / total_submissions * 100) if total_submissions else 0
    owned = [hackathons[event_id] for event_id in owned_hackathons]
    return {"total_participants": sum(item["participants"] for item in owned), "total_teams": sum(item["teams"] for item in owned), "total_submissions": total_submissions, "evaluated_projects": len(evaluated), "flagged_projects": len([item for item in scoped_submissions if item["status"] == "FLAGGED"]), "average_score": round(sum(scores) / len(scores), 1) if scores else 0, "evaluation_progress": evaluation_progress, "recent_audit_logs": audit_logs[-10:]}


@router.get("/dashboard/judge")
def judge_dashboard(user: Annotated[dict, Depends(require_roles(Role.JUDGE, Role.ADMIN))]) -> dict:
    assigned_hackathon_ids = {
        assignment["hackathon_id"] for assignment in judge_assignments.values()
        if user["role"] == Role.ADMIN.value or assignment["judge_id"] == user["id"]
    }
    assigned = [
        item for item in submissions.values()
        if item["hackathon_id"] in assigned_hackathon_ids
        and item["status"] in {"UNDER_REVIEW", "FLAGGED", "SUBMITTED"}
    ]
    return {"assigned_submissions": assigned, "pending_count": len(assigned), "message": "AI scores are recommendations; submit a manual evaluation for any final decision."}


@router.get("/dashboard/admin")
def admin_dashboard(user: Annotated[dict, Depends(require_roles(Role.ADMIN))]) -> dict:
    return {
        "users": len(users),
        "host_admins": sum(item["role"] == Role.ORGANIZER.value for item in users.values()),
        "judges": sum(item["role"] == Role.JUDGE.value for item in users.values()),
        "students": sum(item["role"] == Role.PARTICIPANT.value for item in users.values()),
        "hackathons": len(hackathons),
        "teams": sum(item["teams"] for item in hackathons.values()),
        "submissions": len(submissions),
        "flagged_submissions": len([item for item in submissions.values() if item["status"] == "FLAGGED"]),
        "audit_events": len(audit_logs),
    }


@router.get("/admin/users")
def list_users(user: Annotated[dict, Depends(require_roles(Role.ADMIN))]) -> list[dict]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "email": item["email"],
            "role": item["role"],
            "is_active": item.get("is_active", True),
            "created_at": item.get("created_at"),
        }
        for item in users.values()
    ]


@router.post("/admin/users", status_code=201)
def create_managed_user(
    payload: RegisterRequest,
    user: Annotated[dict, Depends(require_roles(Role.ADMIN))],
) -> dict:
    email = str(payload.email).lower()
    if any(item["email"].lower() == email for item in users.values()):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    now = datetime.now(timezone.utc).isoformat()
    created = {
        "id": str(uuid4()),
        "name": payload.name,
        "email": email,
        "role": payload.role.value,
        "password_hash": hash_password(payload.password),
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    users[created["id"]] = created
    save_store()
    audit(user["id"], "CREATE_USER", "user", created["id"], f"Created {payload.role.value} account")
    return {key: value for key, value in created.items() if key != "password_hash"}


@router.patch("/admin/users/{user_id}")
def update_managed_user(
    user_id: str,
    payload: UserRoleUpdate,
    user: Annotated[dict, Depends(require_roles(Role.ADMIN))],
) -> dict:
    target = users.get(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    updates = payload.model_dump(exclude_unset=True)
    if not updates or all(value is None for value in updates.values()):
        raise HTTPException(status_code=422, detail="Provide a role or account status to update")
    if user_id == user["id"] and (updates.get("role") not in {None, Role.ADMIN} or updates.get("is_active") is False):
        raise HTTPException(status_code=409, detail="You cannot remove your own administrator access")
    new_role = updates.get("role")
    if new_role is not None:
        target["role"] = new_role.value
    if updates.get("is_active") is not None:
        target["is_active"] = updates["is_active"]
    target["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_store()
    audit(user["id"], "UPDATE_USER", "user", user_id, "Updated user role or account status")
    return {key: value for key, value in target.items() if key != "password_hash"}


@router.get("/admin/audit")
def list_audit_logs(user: Annotated[dict, Depends(require_roles(Role.ADMIN))]) -> list[dict]:
    return list(reversed(audit_logs))


@router.get("/admin/settings")
def get_platform_settings(user: Annotated[dict, Depends(require_roles(Role.ADMIN))]) -> dict[str, object]:
    return dict(platform_settings)


@router.patch("/admin/settings")
def update_platform_settings(
    payload: PlatformSettingsUpdate,
    user: Annotated[dict, Depends(require_roles(Role.ADMIN))],
) -> dict[str, object]:
    platform_settings["student_registration_enabled"] = payload.student_registration_enabled
    save_store()
    audit(user["id"], "UPDATE_SETTINGS", "platform", "settings", "Updated platform registration setting")
    return dict(platform_settings)


@router.get("/exports/{hackathon_id}.csv")
def export_results(hackathon_id: str, user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))]) -> StreamingResponse:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    if user["role"] == Role.ORGANIZER.value and hackathons[hackathon_id].get("host_admin_id") != user["id"]:
        raise HTTPException(status_code=403, detail="You do not manage this hackathon")
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=["rank", "team", "project", "score", "risk", "status"])
    writer.writeheader()
    rows = [item for item in submissions.values() if item["hackathon_id"] == hackathon_id]
    rows.sort(key=lambda item: item.get("score") or 0, reverse=True)
    for rank, item in enumerate(rows, start=1):
        writer.writerow({"rank": rank, "team": item["team_name"], "project": item["project_name"], "score": item.get("score"), "risk": item.get("risk"), "status": item["status"]})
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{hackathons[hackathon_id]["name"]}-results.csv"'})


@router.get("/exports/{hackathon_id}/report.html")
def export_printable_report(
    hackathon_id: str,
    user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN, Role.JUDGE))],
) -> HTMLResponse:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    event = hackathons[hackathon_id]
    rows = [item for item in submissions.values() if item["hackathon_id"] == hackathon_id]
    rows.sort(key=lambda item: item.get("score") or 0, reverse=True)

    evaluated_count = sum(1 for item in rows if item.get("score") is not None)
    flagged_count = sum(1 for item in rows if item.get("status") == "FLAGGED")
    scores = [item["score"] for item in rows if item.get("score") is not None]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0

    table_rows = []
    for rank, item in enumerate(rows, start=1):
        badge_color = "#10b981" if item.get("status") == "ACCEPTED" else "#f59e0b" if item.get("status") == "EVALUATED" else "#ef4444" if item.get("status") == "FLAGGED" else "#6b7280"
        score_display = f"{item.get('score'):.1f}" if item.get('score') is not None else "Pending"
        risk_display = f"{item.get('risk')}%" if item.get('risk') is not None else "N/A"
        table_rows.append(f"""
        <tr>
            <td style="text-align: center; font-weight: bold;">#{rank}</td>
            <td style="font-weight: 600;">{html.escape(item.get('team_name', ''))}</td>
            <td>{html.escape(item.get('project_name', ''))}</td>
            <td style="text-align: center; font-weight: bold; color: #2563eb;">{score_display}</td>
            <td style="text-align: center;">{risk_display}</td>
            <td style="text-align: center;"><span style="background: {badge_color}18; color: {badge_color}; padding: 3px 8px; border-radius: 9999px; font-size: 12px; font-weight: bold;">{item.get('status', '')}</span></td>
        </tr>
        """)

    content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{html.escape(event.get('name', 'Hackathon'))} - Final Official Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1f2937; margin: 0; padding: 40px; background: #fff; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #e5e7eb; padding-bottom: 20px; margin-bottom: 30px; }}
        .logo {{ font-size: 24px; font-weight: 800; color: #4f46e5; letter-spacing: -0.5px; }}
        .badge {{ background: #e0e7ff; color: #4338ca; padding: 4px 12px; border-radius: 20px; font-size: 13px; font-weight: 600; }}
        .metrics {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 32px; }}
        .card {{ background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px; text-align: center; }}
        .card-val {{ font-size: 28px; font-weight: bold; color: #111827; margin-top: 4px; }}
        .card-lbl {{ font-size: 13px; color: #6b7280; text-transform: uppercase; letter-spacing: 0.5px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
        th {{ background: #f3f4f6; color: #374151; font-weight: 600; text-align: left; padding: 12px 14px; border-bottom: 2px solid #d1d5db; font-size: 13px; text-transform: uppercase; }}
        td {{ padding: 12px 14px; border-bottom: 1px solid #e5e7eb; font-size: 14px; }}
        .actions {{ margin-bottom: 24px; text-align: right; }}
        .btn-print {{ background: #4f46e5; color: white; border: none; padding: 10px 20px; border-radius: 6px; font-weight: 600; cursor: pointer; }}
        .signatures {{ margin-top: 60px; display: flex; justify-content: space-between; padding-top: 20px; }}
        .sig-block {{ width: 220px; border-top: 1px solid #9ca3af; text-align: center; padding-top: 8px; font-size: 13px; color: #4b5563; }}
        @media print {{
            .no-print {{ display: none !important; }}
            body {{ padding: 0; }}
        }}
    </style>
</head>
<body>
    <div class="actions no-print">
        <button class="btn-print" onclick="window.print()">🖨️ Print / Save as PDF</button>
    </div>
    <div class="header">
        <div>
            <div class="logo">⚡ HackEval AI</div>
            <h1 style="margin: 8px 0 4px 0; font-size: 22px;">{html.escape(event.get('name', 'Hackathon'))}</h1>
            <p style="margin: 0; color: #6b7280; font-size: 14px;">{html.escape(event.get('description', ''))}</p>
        </div>
        <div style="text-align: right;">
            <span class="badge">Official Evaluation Report</span>
            <div style="font-size: 13px; color: #6b7280; margin-top: 8px;">Generated: {datetime.now(timezone.utc).strftime('%d %B %Y')}</div>
        </div>
    </div>

    <div class="metrics">
        <div class="card"><div class="card-lbl">Total Teams</div><div class="card-val">{event.get('teams', 0)}</div></div>
        <div class="card"><div class="card-lbl">Submissions</div><div class="card-val">{len(rows)}</div></div>
        <div class="card"><div class="card-lbl">Average Score</div><div class="card-val">{avg_score}</div></div>
        <div class="card"><div class="card-lbl">Flagged / Under Review</div><div class="card-val">{flagged_count}</div></div>
    </div>

    <h2 style="font-size: 18px; margin-bottom: 8px; border-bottom: 1px solid #e5e7eb; padding-bottom: 8px;">Final Leaderboard & Score Standings</h2>
    <table>
        <thead>
            <tr>
                <th style="text-align: center;">Rank</th>
                <th>Team Name</th>
                <th>Project Title</th>
                <th style="text-align: center;">Score</th>
                <th style="text-align: center;">Plagiarism Risk</th>
                <th style="text-align: center;">Status</th>
            </tr>
        </thead>
        <tbody>
            {"".join(table_rows) if table_rows else "<tr><td colspan='6' style='text-align:center;'>No submissions recorded.</td></tr>"}
        </tbody>
    </table>

    <div class="signatures">
        <div class="sig-block">Hackathon Host Administrator</div>
        <div class="sig-block">Chief Evaluation Judge</div>
        <div class="sig-block">HackEval AI Verification Engine</div>
    </div>
</body>
</html>"""
    return HTMLResponse(content=content)
