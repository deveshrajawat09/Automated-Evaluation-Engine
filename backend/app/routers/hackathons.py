from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.routers.dependencies import (
    ensure_registration_open,
    has_hackathon_access,
    require_hackathon_manager,
    require_roles,
)
from app.schemas import HackathonCreate, HackathonOut, HackathonUpdate, Role, TeamCreate
from app.store import audit, hackathons, judge_assignments, save_store, teams, users

router = APIRouter(prefix="/hackathons", tags=["Hackathons"])


@router.get("/judges/directory")
def judge_directory(
    user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))],
) -> list[dict[str, str]]:
    return [
        {"id": item["id"], "name": item["name"], "email": item["email"]}
        for item in users.values()
        if item["role"] == Role.JUDGE.value and item.get("is_active", True)
    ]


@router.get("/{hackathon_id}/judges")
def list_assigned_judges(
    hackathon_id: str,
    user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))],
) -> list[dict[str, str]]:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    require_hackathon_manager(user, hackathon_id)
    assigned = {
        row["judge_id"] for row in judge_assignments.values()
        if row["hackathon_id"] == hackathon_id
    }
    return [
        {"id": judge_id, "name": users[judge_id]["name"], "email": users[judge_id]["email"]}
        for judge_id in assigned if judge_id in users
    ]


@router.get("", response_model=list[HackathonOut])
def list_hackathons(
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE))],
) -> list[dict]:
    if user["role"] == Role.ADMIN.value:
        return list(hackathons.values())
    if user["role"] == Role.ORGANIZER.value:
        return [item for item in hackathons.values() if item.get("host_admin_id") == user["id"]]
    if user["role"] == Role.JUDGE.value:
        assigned_ids = {
            assignment["hackathon_id"]
            for assignment in judge_assignments.values()
            if assignment["judge_id"] == user["id"]
        }
        return [item for item in hackathons.values() if item["id"] in assigned_ids]
    return list(hackathons.values())


@router.get("/{hackathon_id}", response_model=HackathonOut)
def get_hackathon(
    hackathon_id: str,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE))],
) -> dict:
    item = hackathons.get(hackathon_id)
    if not item:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    if user["role"] in {Role.ORGANIZER.value, Role.JUDGE.value} and not has_hackathon_access(user, hackathon_id):
        raise HTTPException(status_code=403, detail="You are not assigned to this hackathon")
    return item


@router.post("", response_model=HackathonOut, status_code=status.HTTP_201_CREATED)
def create_hackathon(payload: HackathonCreate, user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))]) -> dict:
    if payload.end_date <= payload.start_date or payload.registration_deadline > payload.start_date:
        raise HTTPException(status_code=422, detail="Check that the registration deadline precedes the start and end date")
    item = {"id": str(uuid4()), "name": payload.name, "description": payload.description, "status": "UPCOMING", "participants": 0, "teams": 0, "submissions": 0, "start_date": payload.start_date, "end_date": payload.end_date, "registration_deadline": payload.registration_deadline, "max_participants": payload.max_participants, "max_team_size": payload.max_team_size, "rules": payload.rules, "rubric": [row.model_dump() for row in payload.rubric], "host_admin_id": user["id"] if user["role"] == Role.ORGANIZER.value else None}
    hackathons[item["id"]] = item
    save_store()
    audit(user["id"], "CREATE", "hackathon", item["id"], f"Created {item['name']}")
    return item


@router.patch("/{hackathon_id}", response_model=HackathonOut)
def update_hackathon(
    hackathon_id: str,
    payload: HackathonUpdate,
    user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))],
) -> dict:
    item = hackathons.get(hackathon_id)
    if not item:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    require_hackathon_manager(user, hackathon_id)
    updates = payload.model_dump(exclude_unset=True)
    start_date = updates.get("start_date", item["start_date"])
    end_date = updates.get("end_date", item["end_date"])
    registration_deadline = updates.get("registration_deadline", item["registration_deadline"])
    if end_date <= start_date or registration_deadline > start_date:
        raise HTTPException(status_code=422, detail="Check that the registration deadline precedes the start and end date")
    item.update({key: value for key, value in updates.items() if value is not None})
    save_store()
    audit(user["id"], "UPDATE", "hackathon", hackathon_id, f"Updated {item['name']}")
    return item


@router.post("/{hackathon_id}/judges/{judge_id}", status_code=status.HTTP_201_CREATED)
def assign_judge(
    hackathon_id: str,
    judge_id: str,
    user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))],
) -> dict:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    require_hackathon_manager(user, hackathon_id)
    judge = users.get(judge_id)
    if not judge or judge["role"] != Role.JUDGE.value or not judge.get("is_active", True):
        raise HTTPException(status_code=422, detail="An active judge account is required")
    if any(row["judge_id"] == judge_id and row["hackathon_id"] == hackathon_id for row in judge_assignments.values()):
        raise HTTPException(status_code=409, detail="Judge is already assigned to this hackathon")
    assignment_id = str(uuid4())
    assignment = {"id": assignment_id, "judge_id": judge_id, "hackathon_id": hackathon_id}
    judge_assignments[assignment_id] = assignment
    save_store()
    audit(user["id"], "ASSIGN_JUDGE", "hackathon", hackathon_id, f"Assigned judge {judge_id}")
    return assignment


@router.delete("/{hackathon_id}/judges/{judge_id}")
def unassign_judge(
    hackathon_id: str,
    judge_id: str,
    user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.ADMIN))],
) -> dict[str, str]:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    require_hackathon_manager(user, hackathon_id)
    assignment_id = next(
        (key for key, row in judge_assignments.items()
         if row["judge_id"] == judge_id and row["hackathon_id"] == hackathon_id),
        None,
    )
    if not assignment_id:
        raise HTTPException(status_code=404, detail="Judge assignment not found")
    judge_assignments.pop(assignment_id)
    save_store()
    audit(user["id"], "UNASSIGN_JUDGE", "hackathon", hackathon_id, f"Unassigned judge {judge_id}")
    return {"message": "Judge unassigned"}


@router.patch("/{hackathon_id}/host/{host_admin_id}")
def assign_host(
    hackathon_id: str,
    host_admin_id: str,
    user: Annotated[dict, Depends(require_roles(Role.ADMIN))],
) -> dict:
    item = hackathons.get(hackathon_id)
    if not item:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    host = users.get(host_admin_id)
    if not host or host["role"] != Role.ORGANIZER.value or not host.get("is_active", True):
        raise HTTPException(status_code=422, detail="An active host administrator account is required")
    item["host_admin_id"] = host_admin_id
    save_store()
    audit(user["id"], "ASSIGN_HOST", "hackathon", hackathon_id, f"Assigned host {host_admin_id}")
    return item


@router.delete("/{hackathon_id}/host")
def unassign_host(
    hackathon_id: str,
    user: Annotated[dict, Depends(require_roles(Role.ADMIN))],
) -> dict[str, str]:
    item = hackathons.get(hackathon_id)
    if not item:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    item["host_admin_id"] = None
    save_store()
    audit(user["id"], "UNASSIGN_HOST", "hackathon", hackathon_id, "Removed host assignment")
    return {"message": "Host administrator unassigned"}


@router.post("/{hackathon_id}/teams", status_code=status.HTTP_201_CREATED)
def create_team(hackathon_id: str, payload: TeamCreate, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT))]) -> dict:
    if hackathon_id != payload.hackathon_id or hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    if any(user["id"] in team.get("members", []) and team["hackathon_id"] == hackathon_id for team in teams.values()):
        raise HTTPException(status_code=409, detail="You already belong to a team for this hackathon")
    if any(team["name"].lower() == payload.name.lower() and team["hackathon_id"] == hackathon_id for team in teams.values()):
        raise HTTPException(status_code=409, detail="A team with this name already exists for the hackathon")
    ensure_registration_open(hackathons[hackathon_id])
    item = {"id": str(uuid4()), "name": payload.name, "description": payload.description, "hackathon_id": hackathon_id, "leader_id": user["id"], "members": [user["id"]], "invite_code": uuid4().hex[:8].upper()}
    teams[item["id"]] = item
    hackathons[hackathon_id]["teams"] += 1
    hackathons[hackathon_id]["participants"] += 1
    save_store()
    audit(user["id"], "CREATE", "team", item["id"], f"Created team {item['name']}")
    return item


@router.get("/{hackathon_id}/teams")
def list_teams(
    hackathon_id: str,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE))],
) -> list[dict]:
    if hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    if user["role"] in {Role.ORGANIZER.value, Role.JUDGE.value} and not has_hackathon_access(user, hackathon_id):
        raise HTTPException(status_code=403, detail="You are not assigned to this hackathon")
    rows = [team for team in teams.values() if team["hackathon_id"] == hackathon_id]
    if user["role"] == Role.PARTICIPANT.value:
        rows = [team for team in rows if user["id"] in team.get("members", [])]
    return rows
