from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.routers.dependencies import require_hackathon_access, require_roles
from app.schemas import (
    EvaluationRequest,
    JudgeEvaluation,
    RepositoryAnalysisRequest,
    Role,
    SandboxRunRequest,
    SubmissionCreate,
    TextAnalysisRequest,
)
from app.services.analysis import analyze_text_artifact, static_code_analysis
from app.services.evaluation import evaluate_submission
from app.services.fraud import create_fraud_report
from app.services.live_bus import live_bus
from app.services.repository import analyze_repository
from app.services.sandbox import SandboxUnavailable, run_in_isolated_runner
from app.services.storage import upload_artifact as store_artifact
from app.store import audit, evaluations, hackathons, save_store, submissions, teams, uploads

router = APIRouter(tags=["Submissions & Evaluation"])
ALLOWED_UPLOAD_TYPES = {"application/pdf", "application/vnd.ms-powerpoint", "application/vnd.openxmlformats-officedocument.presentationml.presentation", "video/mp4", "video/webm", "video/quicktime", "text/plain", "text/x-python", "application/javascript", "text/javascript", "text/x-java-source", "text/x-c++src"}
SOURCE_UPLOAD_TYPES = {"text/plain", "text/x-python", "application/javascript", "text/javascript", "text/x-java-source", "text/x-c++src"}
MAX_UPLOAD_BYTES = 100 * 1024 * 1024


@router.post("/uploads", status_code=status.HTTP_201_CREATED)
async def upload_artifact(
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT))],
    file: UploadFile = File(...),
) -> dict:
    if file.content_type not in ALLOWED_UPLOAD_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF, PPT/PPTX, MP4, WebM, MOV, and supported source-text files are allowed")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds the 100 MB limit")
    upload_id = str(uuid4())
    extension = Path(file.filename or "artifact.bin").suffix.lower()
    artifact_path = store_artifact(upload_id, content, extension)
    record = {"id": upload_id, "owner_id": user["id"], "filename": file.filename or "artifact", "content_type": file.content_type, "size": len(content), "path": artifact_path, "status": "UPLOADED"}
    uploads[upload_id] = record
    save_store()
    audit(user["id"], "UPLOAD", "artifact", upload_id, f"Uploaded {record['filename']}")
    return record


@router.get("/submissions")
def list_submissions(
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))],
    hackathon_id: str | None = None,
) -> list[dict]:
    data = list(submissions.values())
    if user["role"] == Role.PARTICIPANT:
        data = [
            item for item in data
            if item["team_id"] in teams
            and user["id"] in teams[item["team_id"]].get("members", [])
        ]
    elif user["role"] in {Role.ORGANIZER.value, Role.JUDGE.value}:
        data = [item for item in data if _can_access_submission(user, item)]
    if hackathon_id:
        data = [item for item in data if item["hackathon_id"] == hackathon_id]
    return data


@router.get("/submissions/{submission_id}")
def get_submission(
    submission_id: str,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))],
) -> dict:
    item = submissions.get(submission_id)
    if not item:
        raise HTTPException(status_code=404, detail="Submission not found")
    if user["role"] == Role.PARTICIPANT:
        team = teams.get(item["team_id"])
        if not team or user["id"] not in team.get("members", []):
            raise HTTPException(status_code=403, detail="You can only view submissions for your teams")
    elif user["role"] in {Role.ORGANIZER.value, Role.JUDGE.value}:
        require_hackathon_access(user, item["hackathon_id"])
    return item


def _can_access_submission(user: dict, submission: dict) -> bool:
    try:
        require_hackathon_access(user, submission["hackathon_id"])
    except HTTPException:
        return False
    return True


@router.post("/submissions", status_code=status.HTTP_201_CREATED)
def create_submission(payload: SubmissionCreate, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT))]) -> dict:
    if payload.hackathon_id not in hackathons:
        raise HTTPException(status_code=404, detail="Hackathon not found")
    team = teams.get(payload.team_id)
    if not team or team["hackathon_id"] != payload.hackathon_id:
        raise HTTPException(status_code=422, detail="Team is not registered for this hackathon")
    if user["id"] not in team["members"]:
        raise HTTPException(status_code=403, detail="Only team members can submit a project")
    event = hackathons[payload.hackathon_id]
    deadline = event.get("end_date")
    if isinstance(deadline, str):
        deadline = datetime.fromisoformat(deadline)
    if deadline and deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    if deadline and deadline < datetime.now(timezone.utc):
        raise HTTPException(status_code=403, detail="The hackathon has ended")
    if any(
        item["hackathon_id"] == payload.hackathon_id
        and item["team_id"] == payload.team_id
        for item in submissions.values()
    ):
        raise HTTPException(status_code=409, detail="This team has already submitted a project for the hackathon")
    unknown_artifacts = [artifact_id for artifact_id in payload.artifact_ids if artifact_id not in uploads or uploads[artifact_id]["owner_id"] != user["id"]]
    if unknown_artifacts:
        raise HTTPException(status_code=422, detail="One or more uploaded artifacts are invalid")
    item = payload.model_dump(mode="json") | {"id": str(uuid4()), "team_name": team["name"], "status": "SUBMITTED", "score": None, "risk": None}
    submissions[item["id"]] = item
    hackathons[item["hackathon_id"]]["submissions"] += 1
    save_store()
    audit(user["id"], "CREATE", "submission", item["id"], f"Submitted {item['project_name']}")
    live_bus.sync_broadcast(item["hackathon_id"], "SUBMISSION_CREATED", {
        "submission_id": item["id"],
        "project_name": item["project_name"],
        "team_name": item["team_name"],
    })
    return item


@router.post("/repositories/analyze")
def repository_analysis(payload: RepositoryAnalysisRequest, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    try:
        return analyze_repository(str(payload.github_url))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/code/analyze")
def code_analysis(payload: RepositoryAnalysisRequest, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    try:
        return static_code_analysis(analyze_repository(str(payload.github_url)))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/sandbox/run")
async def sandbox_run(payload: SandboxRunRequest, user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    source = uploads.get(payload.source_archive_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source artifact not found")
    if source["content_type"] not in SOURCE_UPLOAD_TYPES:
        raise HTTPException(status_code=422, detail="Sandbox execution requires a supported source-code artifact")
    related_submissions = [
        item for item in submissions.values()
        if payload.source_archive_id in item.get("artifact_ids", [])
    ]
    if user["role"] != Role.ADMIN.value:
        if not any(_can_access_submission(user, item) for item in related_submissions):
            raise HTTPException(status_code=403, detail="You cannot run artifacts from unassigned submissions")
    try:
        return await run_in_isolated_runner(payload.language, Path(source["path"]).name, payload.tests)
    except SandboxUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.post("/pitch/analyze")
def pitch_analysis(payload: TextAnalysisRequest, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    return analyze_text_artifact(payload.text, "pitch_deck")


@router.post("/demo/analyze")
def demo_analysis(payload: TextAnalysisRequest, user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    return analyze_text_artifact(payload.text, "demo_transcript")


def _get_other_hackathon_submissions(hackathon_id: str, current_id: str) -> list[dict]:
    return [s for s in submissions.values() if s.get("hackathon_id") == hackathon_id and s.get("id") != current_id]


@router.post("/ai/evaluate")
def ai_evaluate(payload: EvaluationRequest, user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    item = submissions.get(payload.submission_id)
    if not item:
        raise HTTPException(status_code=404, detail="Submission not found")
    if user["role"] != Role.ADMIN.value:
        require_hackathon_access(user, item["hackathon_id"])
    repository = analyze_repository(item["github_url"])
    rubric = [(row.criterion, row.weight) for row in payload.rubric] if payload.rubric else None
    report = evaluate_submission(item, repository, rubric)
    others = _get_other_hackathon_submissions(item["hackathon_id"], item["id"])
    fraud = create_fraud_report(repository, item["project_description"], other_submissions=others, current_submission_id=item["id"])
    item["score"] = report["overall_score"]
    item["risk"] = fraud["overall_risk"]
    item["status"] = "FLAGGED" if fraud["human_review_required"] else "EVALUATED"
    save_store()
    audit(user["id"], "EVALUATE", "submission", item["id"], "Generated explainable AI evaluation")
    live_bus.sync_broadcast(item["hackathon_id"], "EVALUATION_COMPLETED", {
        "submission_id": item["id"],
        "project_name": item["project_name"],
        "team_name": item["team_name"],
        "score": item["score"],
        "risk": item["risk"],
        "status": item["status"],
    })
    return {"evaluation": report, "repository": repository, "fraud_report": fraud}


@router.get("/evaluations/{submission_id}")
def get_evaluation(
    submission_id: str,
    user: Annotated[dict, Depends(require_roles(Role.PARTICIPANT, Role.ORGANIZER, Role.JUDGE))],
) -> dict:
    item = submissions.get(submission_id)
    if not item:
        raise HTTPException(status_code=404, detail="Submission not found")
    if user["role"] == Role.PARTICIPANT.value:
        team = teams.get(item["team_id"])
        if not team or user["id"] not in team.get("members", []):
            raise HTTPException(status_code=403, detail="You can only view evaluations for your teams")
    else:
        require_hackathon_access(user, item["hackathon_id"])
    repository = analyze_repository(item["github_url"])
    manual_evaluations = [
        row for row in evaluations.values()
        if row["submission_id"] == submission_id
    ]
    others = _get_other_hackathon_submissions(item["hackathon_id"], item["id"])
    return {
        "evaluation": evaluate_submission(item, repository),
        "manual_evaluations": manual_evaluations,
        "final_score": item.get("score"),
        "status": item["status"],
        "repository": repository,
        "fraud_report": create_fraud_report(repository, item["project_description"], other_submissions=others, current_submission_id=item["id"]),
        "audit_note": "This is an explainable decision-support report; judges retain final authority.",
    }


@router.post("/plagiarism/analyze")
def plagiarism_analysis(payload: EvaluationRequest, user: Annotated[dict, Depends(require_roles(Role.ORGANIZER, Role.JUDGE, Role.ADMIN))]) -> dict:
    item = submissions.get(payload.submission_id)
    if not item:
        raise HTTPException(status_code=404, detail="Submission not found")
    if user["role"] != Role.ADMIN.value:
        require_hackathon_access(user, item["hackathon_id"])
    others = _get_other_hackathon_submissions(item["hackathon_id"], item["id"])
    return create_fraud_report(analyze_repository(item["github_url"]), item["project_description"], other_submissions=others, current_submission_id=item["id"])


@router.post("/judges/evaluate")
@router.post("/submissions/judges/evaluate", include_in_schema=False)
def judge_evaluate(payload: JudgeEvaluation, user: Annotated[dict, Depends(require_roles(Role.JUDGE, Role.ADMIN))]) -> dict:
    item = submissions.get(payload.submission_id)
    if not item:
        raise HTTPException(status_code=404, detail="Submission not found")
    if user["role"] == Role.JUDGE.value:
        require_hackathon_access(user, item["hackathon_id"])
    item["judge_score"] = payload.score
    item["judge_comments"] = payload.comments
    item["judge_criteria"] = payload.criteria
    item["status"] = "ACCEPTED" if payload.approved else "UNDER_REVIEW"
    item["score"] = round((float(item.get("score") or payload.score) + payload.score) / 2, 1)
    evaluation_id = str(uuid4())
    evaluations[evaluation_id] = {
        "id": evaluation_id,
        "submission_id": item["id"],
        "judge_id": user["id"],
        "score": payload.score,
        "feedback": payload.comments,
        "criteria": payload.criteria,
        "evaluated_at": datetime.now(timezone.utc),
    }
    save_store()
    audit(user["id"], "JUDGE_EVALUATE", "submission", item["id"], payload.comments)
    live_bus.sync_broadcast(item["hackathon_id"], "JUDGE_EVALUATED", {
        "submission_id": item["id"],
        "project_name": item["project_name"],
        "team_name": item["team_name"],
        "final_score": item["score"],
        "status": item["status"],
    })
    return {"submission_id": item["id"], "final_score": item["score"], "status": item["status"], "audit_recorded": True}
