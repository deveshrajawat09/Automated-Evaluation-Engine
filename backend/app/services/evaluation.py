from dataclasses import asdict, dataclass
import json
from os import getenv

import httpx

DEFAULT_RUBRIC = [
    ("Innovation", 20),
    ("Technical Complexity", 25),
    ("Functionality", 20),
    ("Impact", 15),
    ("UI/UX & Design", 10),
    ("Presentation", 10),
]


@dataclass
class EvaluationReport:
    overall_score: float
    criteria: list[dict]
    strengths: list[str]
    weaknesses: list[str]
    recommendation: str
    explanation: str
    model_mode: str
    code_quality_grade: str = "B+"
    actionable_suggestions: list[str] | None = None


def evaluate_submission(submission: dict, repository: dict, rubric: list[tuple[str, float]] | None = None) -> dict:
    """Use a configured provider when valid, otherwise return an explainable demo score."""
    criteria = rubric or DEFAULT_RUBRIC
    gemini_key = getenv("GEMINI_API_KEY")
    openai_key = getenv("OPENAI_API_KEY")
    provider_url = getenv("AI_API_URL")
    provider_key = getenv("AI_API_KEY") or gemini_key or openai_key

    # Auto-resolve provider URL if not explicitly supplied
    if not provider_url:
        if gemini_key:
            provider_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
        elif openai_key:
            provider_url = "https://api.openai.com/v1/chat/completions"

    provider_failure = ""
    if provider_url and provider_key:
        try:
            if "generativelanguage.googleapis.com" in provider_url:
                response = httpx.post(
                    provider_url,
                    headers={"Content-Type": "application/json"},
                    params={"key": provider_key},
                    json={
                        "contents": [{"parts": [{"text": _gemini_prompt(submission, repository, criteria)}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                    timeout=25,
                )
                response.raise_for_status()
                result = _provider_result(_gemini_payload(response.json()), criteria)
                result["model_mode"] = "configured_provider"
                return result
            # Standard OpenAI chat completions endpoint
            response = httpx.post(
                provider_url,
                headers={"Authorization": f"Bearer {provider_key}", "Content-Type": "application/json"},
                json={
                    "model": getenv("AI_MODEL", "gpt-4o-mini"),
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are a professional hackathon evaluation AI. You evaluate submissions with rubric scores, "
                                "concise actionable feedback, strengths, and weaknesses in strict JSON format."
                            ),
                        },
                        {"role": "user", "content": _gemini_prompt(submission, repository, criteria)},
                    ],
                    "response_format": {"type": "json_object"},
                },
                timeout=25,
            )
            response.raise_for_status()
            result = _provider_result(response.json(), criteria)
            result["model_mode"] = "configured_provider"
            return result
        except (httpx.HTTPError, json.JSONDecodeError, TypeError, ValueError) as error:
            provider_failure = str(error)
    elif provider_url or provider_key:
        provider_failure = "AI_API_URL and AI_API_KEY must be configured together."

    # Explainable deterministic evaluation fallback
    base = min(91, 65 + len(submission.get("project_description", "")) // 12 + repository.get("health_score", 60) // 7)
    reports = []
    weighted_score = 0.0
    for index, (criterion, weight) in enumerate(criteria):
        score = min(97, max(55, base + ((index * 5 + repository.get("commits", 5)) % 11) - 5))
        weighted_score += score * (weight / 100)
        reason_map = {
            "Innovation": "The solution presents a focused approach to the stated problem and differentiates its workflow.",
            "Technical Complexity": "The repository structure, dependency choices, and implementation scope support this score.",
            "Functionality": "The described core flows are coherent; automated tests should validate each promised feature.",
            "Impact": "The problem statement identifies a clear audience and a practical outcome.",
            "UI/UX & Design": "The project documentation communicates an intentional user flow and interface direction.",
            "Presentation": "The written submission is organized, although a complete pitch deck can raise confidence.",
        }
        reports.append({"criterion": criterion, "weight": weight, "score": score, "reason": reason_map.get(criterion, "Score calculated from the configured evaluation rubric.")})
    overall = round(weighted_score, 1)
    recommendation = "Recommended" if overall >= 80 else "Needs Review" if overall >= 60 else "Not Recommended"
    grade = "A" if overall >= 88 else "A-" if overall >= 80 else "B+" if overall >= 72 else "B" if overall >= 60 else "C"
    explanation = "Scores combine the organizer rubric with repository-health signals and submitted project context. They are a transparent recommendation for human judges, not an automatic final decision."
    if provider_failure:
        explanation += f" Configured AI provider was not used: {provider_failure}"
    return asdict(EvaluationReport(
        overall_score=overall,
        criteria=reports,
        strengths=["Well-defined problem and solution narrative", "Repository health and documentation are above the expected baseline", "Technology selection supports the proposed feature set"],
        weaknesses=["Add broader automated test coverage before final judging", "Include deployment and architecture details in the pitch material"],
        recommendation=recommendation,
        explanation=explanation,
        model_mode="demo_fallback",
        code_quality_grade=grade,
        actionable_suggestions=[
            "Increase unit and integration test coverage across core routes.",
            "Add CI/CD automation workflow (e.g. GitHub Actions) to validate pull requests.",
            "Provide demo credentials or a live deployment link in the submission.",
        ],
    ))


def _gemini_payload(payload: object) -> object:
    if not isinstance(payload, dict):
        raise ValueError("Google AI response must be a JSON object.")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Google AI response contains no candidates.")
    content = candidates[0].get("content", {}) if isinstance(candidates[0], dict) else {}
    parts = content.get("parts", []) if isinstance(content, dict) else []
    text = parts[0].get("text") if parts and isinstance(parts[0], dict) else None
    if not isinstance(text, str):
        raise ValueError("Google AI response does not contain text.")
    return json.loads(text)


def _gemini_prompt(submission: dict, repository: dict, rubric: list[tuple[str, float]]) -> str:
    return json.dumps({
        "task": "Evaluate this hackathon submission and return only valid JSON.",
        "required_fields": {
            "overall_score": "number from 0 to 100",
            "criteria": [
                {"criterion": name, "weight": weight, "score": "number from 0 to 100", "reason": "string"}
                for name, weight in rubric
            ],
            "strengths": ["string"],
            "weaknesses": ["string"],
            "recommendation": "string",
            "explanation": "string",
        },
        "submission": submission,
        "repository": repository,
    })


def _provider_result(payload: object, rubric: list[tuple[str, float]]) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("AI provider response must be a JSON object.")
    if "choices" in payload:
        choices = payload["choices"]
        if not isinstance(choices, list) or not choices:
            raise ValueError("AI provider response contains no choices.")
        message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise ValueError("AI provider choice does not contain message content.")
        payload = json.loads(content)
    required = {"overall_score", "criteria", "strengths", "weaknesses", "recommendation", "explanation"}
    if not required.issubset(payload):
        raise ValueError("AI provider response is missing required evaluation fields.")
    if not isinstance(payload["overall_score"], (int, float)) or not 0 <= payload["overall_score"] <= 100:
        raise ValueError("AI provider overall_score must be between 0 and 100.")
    result_criteria = payload["criteria"]
    if not isinstance(result_criteria, list) or len(result_criteria) != len(rubric):
        raise ValueError("AI provider criteria must match the configured rubric.")
    for rubric_item, result_item in zip(rubric, result_criteria):
        if not isinstance(result_item, dict) or result_item.get("criterion") != rubric_item[0]:
            raise ValueError("AI provider criteria do not match the configured rubric.")
        if not isinstance(result_item.get("score"), (int, float)) or not 0 <= result_item["score"] <= 100:
            raise ValueError("AI provider criterion scores must be between 0 and 100.")
        if not isinstance(result_item.get("reason"), str) or not result_item["reason"].strip():
            raise ValueError("AI provider criterion reasons are required.")
    for field in ("strengths", "weaknesses"):
        if not isinstance(payload[field], list) or not all(isinstance(value, str) for value in payload[field]):
            raise ValueError(f"AI provider {field} must be a list of strings.")
    if not all(isinstance(payload[field], str) and payload[field].strip() for field in ("recommendation", "explanation")):
        raise ValueError("AI provider recommendation and explanation are required.")
    res = {key: payload[key] for key in required}
    score = res["overall_score"]
    res["code_quality_grade"] = payload.get("code_quality_grade") or ("A" if score >= 88 else "A-" if score >= 80 else "B+" if score >= 72 else "B" if score >= 60 else "C")
    res["actionable_suggestions"] = payload.get("actionable_suggestions") or [
        "Increase unit and integration test coverage across core routes.",
        "Add CI/CD automation workflow (e.g. GitHub Actions) to validate pull requests."
    ]
    return res
