"""Transparent score. Each criterion that can be judged contributes its weight;
unknown criteria are excluded and reported, never counted as a match."""
from ..models.schemas import Job
from ..resume.profile import canonical_skill, education_level

WEIGHTS = {"skills": 50, "role": 15, "experience": 15, "location": 10, "education": 5, "job_type": 5}
CRITERIA = ("Weights: skills 50 (share of the job's recognised skills that your resume has), role 15, "
            "experience 15, location 10, education 5, job type 5. Unknown criteria are left out and the "
            "rest rescaled. If the listing names no recognisable skills the score is capped at 50.")


def _words(text: str) -> set[str]:
    text = text.lower().replace("front end", "frontend").replace("front-end", "frontend")
    text = text.replace("back end", "backend").replace("back-end", "backend").replace("full stack", "fullstack")
    text = text.replace("full-stack", "fullstack")
    return {w.strip(".,()/|-") for w in text.replace("/", " ").split()}


def match(job: Job, profile: dict, prefs: dict) -> dict:
    have = set(profile.get("technical_skills", []) + profile.get("non_technical_skills", []))
    required = [canonical_skill(s) for s in job.required_skills]
    matching = [s for s in required if s in have]
    missing = [s for s in required if s not in have]
    parts: dict[str, float] = {}
    notes = {}

    if required:
        # one or two listed skills is weak evidence, so it cannot earn full credit
        parts["skills"] = len(matching) / max(len(required), 3)

    roles = prefs.get("roles") or profile.get("suggested_roles") or []
    title = _words(job.title)
    if roles:
        generic = {"developer", "engineer", "executive", "software"}
        best = 0.0
        for role in roles:
            words = _words(role)
            key = words - generic
            if key and key <= title:
                best = 1.0
            elif words & title:
                best = max(best, 0.4)
        parts["role"] = best

    years = profile.get("experience_years", 0.0)
    if job.min_years is not None:
        parts["experience"] = 1.0 if years >= job.min_years else max(0.0, 1 - (job.min_years - years) / 3)
        notes["experience"] = f"Job asks {job.min_years:g}+ years; resume shows {years:g}."
    elif job.experience_level:
        order = ["fresher", "entry", "mid", "senior"]
        mine = prefs.get("experience_level") or profile.get("experience_level", "fresher")
        gap = order.index(job.experience_level) - order.index(mine)
        parts["experience"] = 1.0 if gap <= 0 else max(0.0, 1 - gap / 2)
        notes["experience"] = f"Job looks {job.experience_level}-level; you are {mine}."
    else:
        notes["experience"] = "Not stated in the listing."

    wanted = [x.lower() for x in prefs.get("locations", [])]
    pref_mode = prefs.get("remote_preference", "any")
    if wanted or pref_mode != "any":
        place_ok = any(w in job.location.lower() for w in wanted) or (job.work_mode == "remote" and pref_mode in ("any", "remote"))
        if job.location or job.work_mode != "unknown":
            parts["location"] = 1.0 if place_ok or (not wanted and job.work_mode == pref_mode) else 0.0

    needed = education_level(job.description)
    if needed:
        mine = profile.get("education_level", 0)
        parts["education"] = 1.0 if mine >= needed else 0.0
        notes["education"] = "Meets the degree level mentioned." if mine >= needed else "Listing mentions a higher qualification."
    else:
        notes["education"] = "Not stated in the listing."

    if prefs.get("job_types") and job.job_type:
        parts["job_type"] = 1.0 if job.job_type in prefs["job_types"] else 0.0

    total = sum(WEIGHTS[k] for k in parts)
    score = round(100 * sum(WEIGHTS[k] * v for k, v in parts.items()) / total) if total else 0
    if "skills" not in parts:
        score = min(score, 50)
    confidence = "high" if total >= 80 and len(required) >= 3 else "medium" if "skills" in parts else "low"

    reasons = []
    if matching:
        reasons.append(f"Uses your {', '.join(matching[:6])}")
    if parts.get("role") == 1.0:
        reasons.append("title matches a target role")
    return {
        "match_score": score, "confidence": confidence,
        "matching_skills": matching, "missing_skills": missing,
        "experience_compatibility": notes["experience"], "education_compatibility": notes["education"],
        "why_relevant": "; ".join(reasons) or "Little evidence of relevance.",
        "score_breakdown": {k: f"{round(v * 100)}% of weight {WEIGHTS[k]}" for k, v in parts.items()},
        "not_scored": [k for k in WEIGHTS if k not in parts],
    }
