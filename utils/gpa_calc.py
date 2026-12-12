from utils.grading import GRADE_TO_POINTS, normalize_grade

PROBATION_GPA_THRESHOLD = 2.0


def _credits(a) -> int:
    try:
        return int(a.get("credits") or 0)
    except Exception:
        return 0


def gpa_from_attempts(attempts: list[dict]) -> dict:
    points = 0.0
    credits = 0
    score_weighted = 0.0
    score_credits = 0
    for a in attempts or []:
        g = normalize_grade(a.get("grade"))
        if g not in GRADE_TO_POINTS:
            continue
        cr = _credits(a)
        points += GRADE_TO_POINTS[g] * cr
        credits += cr
        s = a.get("score_100")
        if s is not None:
            try:
                score_weighted += float(s) * cr
                score_credits += cr
            except Exception:
                pass
    return {
        "gpa_4": round(points / credits, 4) if credits else None,
        "gpa_100": round(score_weighted / score_credits, 2) if score_credits else None,
        "quality_points": round(points, 4),
        "attempted_credits": credits,
    }


def academic_status(cumulative_gpa_4) -> str:
    if cumulative_gpa_4 is None:
        return "regular"
    return "probation" if float(cumulative_gpa_4) < PROBATION_GPA_THRESHOLD else "regular"
