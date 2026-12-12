# utils/attempts_latest.py
import re

from utils.normalize import norm_id


def semester_order(semester) -> tuple:
    s = str(semester or "").strip()
    m = re.search(r"\d+", s)
    return (int(m.group()) if m else -1, s)


def get_student_attempts_latest_per_course(attempts: list[dict]) -> dict:
    """
    Returns: {course_id: latest_attempt_dict}
    """
    latest = {}
    for a in sorted(attempts, key=lambda a: semester_order(a.get("semester"))):
        cid = norm_id(a.get("course_id"))
        if not cid:
            continue
        latest[cid] = a
    return latest
