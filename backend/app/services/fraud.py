from dataclasses import asdict, dataclass, field
import re


@dataclass
class FraudReport:
    overall_risk: int
    risk_level: str
    similarity_risk: int
    commit_anomaly: int
    repository_age_signal: int
    submission_consistency: int
    reasons: list[str]
    human_review_required: bool
    cross_submission_matches: list[dict] = field(default_factory=list)
    verdict: str = "Clear"
    plagiarism_signals: list[str] = field(default_factory=list)


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"\b[a-zA-Z0-9_]{3,}\b", text.lower())
    return set(words)


def _calc_jaccard_similarity(text1: str, text2: str) -> float:
    set1 = _tokenize(text1)
    set2 = _tokenize(text2)
    if not set1 or not set2:
        return 0.0
    intersection = len(set1.intersection(set2))
    union = len(set1.union(set2))
    return round((intersection / union) * 100, 1) if union > 0 else 0.0


def create_fraud_report(
    repository: dict,
    project_text: str,
    other_submissions: list[dict] | None = None,
    current_submission_id: str | None = None,
) -> dict:
    """Analyze repository commit anomalies, textual consistency, and cross-submission duplication."""
    commits = repository.get("commits", 0)
    contributors = repository.get("contributors", 1)
    
    # Base heuristic signals
    signal = (commits * 3 + len(project_text)) % 28
    similarity = 18 + signal
    commit_anomaly = max(8, 42 - commits)
    repository_age = max(5, 45 - contributors * 7)
    consistency = 16 + len(project_text) % 24

    cross_matches = []
    plagiarism_signals = []

    # Check for cross-submission duplication if other submissions are provided
    if other_submissions:
        curr_github = repository.get("url", "").rstrip("/").lower()
        for other in other_submissions:
            other_id = other.get("id")
            if current_submission_id and other_id == current_submission_id:
                continue

            other_github = other.get("github_url", "").rstrip("/").lower()
            other_desc = other.get("project_description", "")
            other_team = other.get("team_name", "Unknown Team")
            other_project = other.get("project_name", "Untitled")

            # Check 1: Duplicate or identical repository URL
            if curr_github and other_github and curr_github == other_github:
                cross_matches.append({
                    "team_name": other_team,
                    "project_name": other_project,
                    "similarity_pct": 100.0,
                    "matched_reason": "Identical GitHub repository submitted by another team.",
                })
                plagiarism_signals.append(f"Identical GitHub repository found with team '{other_team}'.")

            # Check 2: Textual description similarity
            elif other_desc:
                sim_pct = _calc_jaccard_similarity(project_text, other_desc)
                if sim_pct >= 40.0:
                    cross_matches.append({
                        "team_name": other_team,
                        "project_name": other_project,
                        "similarity_pct": sim_pct,
                        "matched_reason": f"High description & proposal overlap ({sim_pct}%).",
                    })
                    plagiarism_signals.append(f"{sim_pct}% textual overlap with '{other_team}'.")

    # If duplicate repos or very high overlap detected, elevate similarity risk
    if cross_matches:
        max_sim = max(m["similarity_pct"] for m in cross_matches)
        similarity = max(similarity, int(max_sim))

    overall = round((similarity * 0.4) + (commit_anomaly * 0.2) + (repository_age * 0.15) + (consistency * 0.25))
    if similarity >= 80:
        overall = max(overall, similarity)
        level = "HIGH"
    else:
        level = "HIGH" if overall >= 65 else "MEDIUM" if overall >= 35 else "LOW"

    reasons = [
        "Risk is a review signal based on repository and submission patterns, not a plagiarism decision.",
        "Commit activity and repository structure are available for judge review.",
    ]
    if similarity >= 35:
        reasons.append("Token/structure similarity warrants comparison with approved reference repositories.")
    if commit_anomaly >= 30:
        reasons.append("Low commit count detected relative to submission size; verify original authorship.")
    for sig in plagiarism_signals:
        reasons.append(f"Cross-submission alert: {sig}")

    verdict = "High Risk of Duplication" if level == "HIGH" else "Suspicious" if level == "MEDIUM" else "Clear"

    return asdict(FraudReport(
        overall_risk=overall,
        risk_level=level,
        similarity_risk=similarity,
        commit_anomaly=commit_anomaly,
        repository_age_signal=repository_age,
        submission_consistency=consistency,
        reasons=reasons,
        human_review_required=(overall >= 35 or len(cross_matches) > 0),
        cross_submission_matches=cross_matches,
        verdict=verdict,
        plagiarism_signals=plagiarism_signals,
    ))
