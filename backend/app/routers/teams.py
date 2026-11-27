from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.routers.dependencies import ensure_registration_open, has_hackathon_access, require_roles
from app.schemas import Role, TeamCreate, TeamJoin, TeamUpdate
from app.store import audit, hackathons, save_store, teams

router = APIRouter(prefix="/teams", tags=["Teams"])


def _team_output(team: dict, user: dict) -> dict:
    result = dict(team)
    if user["role"] in {Role.PARTICIPANT.value, Role.JUDGE.value}:
        result.pop("members", None)
        result.pop("leader_id", None)
        if user["role"] == Role.JUDGE.value or team["leader_id"] != user["id"]:
            result.pop("invite_code", None)
    return result


@router.get("")
def list_teams(user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> list[dict]:
    if user["role"] == Role.PARTICIPANT:
        visible = [team for team in teams.values() if user["id"] in team.get("members", [])]
    elif user["role"] == Role.ADMIN.value:
        visible = list(teams.values())
    else:
        visible = [team for team in teams.values() if has_hackathon_access(user, team["hackathon_id"])]
    return [_team_output(team, user) for team in visible]


@router.get("/{team_id}")
def get_team(
    team_id: str,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE))],
) -> dict:
    team = teams.get(team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    if user["role"] == Role.PARTICIPANT.value and user["id"] not in team.get("members", []):
        raise HTTPException(status_code=403, detail="You can only view teams you belong to")
    if user["role"] in {Role.ORGANIZER.value, Role.JUDGE.value} and not has_hackathon_access(user, team["hackathon_id"]):
        raise HTTPException(status_code=403, detail="You are not assigned to this hackathon")
    return _team_output(team, user)


@router.patch("/{team_id}")
def update_team(
    team_id: str,
    payload: TeamUpdate,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.ADMIN))],
) -> dict:
    team = teams.get(team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    if user["role"] == Role.PARTICIPANT.value:
        if team["leader_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the team leader can edit this team")
    elif user["role"] == Role.ORGANIZER.value:
        if not has_hackathon_access(user, team["hackathon_id"]):
            raise HTTPException(status_code=403, detail="You do not manage this hackathon")
    updates = payload.model_dump(exclude_unset=True)
    if not updates or all(value is None for value in updates.values()):
        raise HTTPException(status_code=422, detail="Provide a team name or description")
    if "name" in updates and any(
        other["id"] != team_id
        and other["hackathon_id"] == team["hackathon_id"]
        and other["name"].lower() == updates["name"].lower()
        for other in teams.values()
    ):
        raise HTTPException(status_code=409, detail="A team with this name already exists for the hackathon")
    team.update({key: value for key, value in updates.items() if value is not None})
    save_store()
    audit(user["id"], "UPDATE", "team", team_id, f"Updated team {team['name']}")
    return _team_output(team, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_team(payload: TeamCreate, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT))]) -> dict:
    if payload.hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    ensure_registration_open(hackathons[payload.hackathon_id])
    if any(user["id"] in team.get("members", []) and team["hackathon_id"] == payload.hackathon_id for team in teams.values()):
        raise HTTPException(status_code=409, detail="You already belong to a team for this hackathon")
    if any(team["name"].lower() == payload.name.lower() and team["hackathon_id"] == payload.hackathon_id for team in teams.values()):
        raise HTTPException(status_code=409, detail="A team with this name already exists for the hackathon")
    team = {"id": str(uuid4()), "name": payload.name, "description": payload.description, "hackathon_id": payload.hackathon_id, "leader_id": user["id"], "members": [user["id"]], "invite_code": uuid4().hex[:8].upper()}
    if hackathons[payload.hackathon_id]["participants"] >= hackathons[payload.hackathon_id]["max_participants"]:
        raise HTTPException(status_code=422, detail="Hackathon has reached its participant limit")
    teams[team["id"]] = team
    hackathons[payload.hackathon_id]["teams"] += 1
    hackathons[payload.hackathon_id]["participants"] += 1
    save_store()
    audit(user["id"], "CREATE", "team", team["id"], f"Created team {team['name']}")
    return team


@router.post("/{team_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(team_id: str, member_id: str, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT))]) -> dict:
    team = teams.get(team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    if user["id"] != team["leader_id"]:
        raise HTTPException(status_code=403, detail="Only the team leader can manage this team")
    raise HTTPException(status_code=403, detail="Members must join through the team invite code")


@router.post("/join", status_code=status.HTTP_200_OK)
def join_team(payload: TeamJoin, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT))]) -> dict:
    team = next((item for item in teams.values() if item["invite_code"].lower() == payload.invite_code.lower()), None)
    if not team:
        raise HTTPException(status_code=404, detail="Invalid team invite code")
    if user["id"] in team["members"]:
        return _team_output(team, user)
    if any(
        user["id"] in other.get("members", []) and other["hackathon_id"] == team["hackathon_id"]
        for other in teams.values()
    ):
        raise HTTPException(status_code=409, detail="You already belong to a team for this hackathon")
    maximum = hackathons[team["hackathon_id"]]["max_team_size"]
    if len(team["members"]) >= maximum:
        raise HTTPException(status_code=422, detail="Team has reached its maximum size")
    ensure_registration_open(hackathons[team["hackathon_id"]])
    team["members"].append(user["id"])
    hackathons[team["hackathon_id"]]["participants"] += 1
    save_store()
    audit(user["id"], "JOIN", "team", team["id"], f"Joined team {team['name']}")
    return _team_output(team, user)
