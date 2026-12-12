import json
import math
import random
import re
import sys
import types
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "tests" / "evaluation_results" / "study_plan_full_results.json"
SEED = 2026
GPA_TOL = 0.01
PROBATION_GPA = 2.0
CAP_PROBATION, CAP_REGULAR, MAX_COURSES = 12, 15, 6
OFFICIAL = {"A+": 4.0, "A": 3.75, "B+": 3.5, "B": 3.0, "C+": 2.5, "C": 2.0, "D+": 1.5, "D": 1.0, "F": 0.0}

fake = types.ModuleType("firebase.firebase_config")
fake.db = None
sys.modules["firebase.firebase_config"] = fake

X = pd.ExcelFile(ROOT / "Study Plan Data.xlsx")
ST = X.parse("students_short_programs_40each")
CO = X.parse("جدول المقررات")
PR = X.parse("جدول البرامج")
AT = X.parse("student_completed_courses")
PCOL = CO.columns[3]
IDS = set(CO.course_id.astype(str).str.strip())


def _clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v.item() if hasattr(v, "item") else v


def parse_prereqs(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return []
    out = []
    for t in re.split(r"[+,،;/\s]+", str(v).strip()):
        if not t:
            continue
        if t.endswith("T") and t[:-1] in IDS:
            t = t[:-1]
        out.append(t)
    return out


COURSES = {}
for _, r in CO.iterrows():
    if pd.isna(r["program.id"]):
        continue
    cid, pid = str(r.course_id).strip(), int(r["program.id"])
    d = COURSES.setdefault(cid, {"course_id": cid, "course_name_en": _clean(r.course_name),
                                 "course_name_ar": _clean(r["اسم المقرر"]), "credits": int(r.credits),
                                 "level": int(r.level), "program_ids": [], "offerings": {}, "levels": {}})
    d["program_ids"].append(pid)
    d["offerings"][str(pid)] = {"program_name": _clean(r.program_name), "course_type": _clean(r.course_type),
                                "prerequisites": parse_prereqs(r[PCOL])}
    d["levels"][pid] = int(r.level)

STUDENTS = {str(int(r.student_id)): {k: _clean(v) for k, v in r.items()} for _, r in ST.iterrows()}
ATTEMPTS = defaultdict(list)
for _, r in AT.iterrows():
    ATTEMPTS[str(int(r.student_id))].append({k: _clean(v) for k, v in r.items()})
PROGRAMS = {str(int(r.program_id)): {k: _clean(v) for k, v in r.items()} for _, r in PR.iterrows()}

from repositories.courses_repo import CoursesRepo
from repositories.programs_repo import ProgramsRepo
from repositories.students_repo import StudentsRepo

StudentsRepo.get_student = staticmethod(lambda sid: STUDENTS.get(str(sid)))
StudentsRepo.get_student_attempts = staticmethod(lambda sid, limit=None: [dict(a) for a in ATTEMPTS.get(str(sid), [])])
StudentsRepo.get_term_gpa = staticmethod(lambda sid, sem: None)
StudentsRepo.get_cumulative_gpa = staticmethod(lambda sid: None)
ProgramsRepo.get_program = staticmethod(lambda pid: PROGRAMS.get(str(int(pid))))
CoursesRepo.get_course = staticmethod(lambda cid: COURSES.get(str(cid)))


def _courses_by_program(pid, limit=None):
    pid, rows = int(pid), []
    for c in COURSES.values():
        if pid in c["program_ids"]:
            row = dict(c)
            row["level"] = c["levels"][pid]
            rows.append(row)
    return rows


CoursesRepo.get_courses_by_program = staticmethod(_courses_by_program)

from services.credits_service import compute_credits_summary
from services.gpa_service import get_gpa_summary, simulate_expected_gpa
from services.prereq_service import check_course_eligibility
from services.recommend_service import recommend_courses
from services.snapshot_service import build_student_snapshot


def attempts(sid):
    return AT[AT.student_id == int(sid)]


def passed_set(sid):
    a = attempts(sid)
    return set(a[a.passed == "Yes"].course_id.astype(str))


def gpa(df):
    df = df[df.grade.isin(OFFICIAL)]
    cr = df.credits.sum()
    return (float((df.grade.map(OFFICIAL) * df.credits).sum()), int(cr)) if cr else (0.0, 0)


def programme(pid):
    out = {}
    for _, r in CO[CO["program.id"] == pid].iterrows():
        out[str(r.course_id).strip()] = {"credits": int(r.credits), "level": int(r.level),
                                         "type": r.course_type, "prereqs": parse_prereqs(r[PCOL])}
    return out


def unlock_counts(pc):
    n = defaultdict(int)
    for c, v in pc.items():
        for p in v["prereqs"]:
            n[p] += 1
    return n


def expected_recommendation(pc, passed, level, cap, elective_needed):
    un = unlock_counts(pc)
    tr = lambda c: 0 if pc[c]["type"] == "required" else (1 if pc[c]["type"] == "elective" else 2)
    pool = [c for c, v in pc.items()
            if c not in passed and v["level"] <= level + 1 and all(p in passed for p in v["prereqs"])]
    pool.sort(key=lambda c: (tr(c), pc[c]["level"], -un[c], c))
    rec, tot = [], 0
    for c in pool:
        if len(rec) >= MAX_COURSES:
            break
        if tot + pc[c]["credits"] > cap:
            continue
        rec.append(c)
        tot += pc[c]["credits"]
    if elective_needed > 0 and len(rec) < MAX_COURSES and not any(pc[c]["type"] == "elective" for c in rec):
        for c in pool:
            if pc[c]["type"] == "elective" and c not in rec and tot + pc[c]["credits"] <= cap:
                rec.append(c)
                break
    return rec


def main():
    rnd = random.Random(SEED)
    checks = []
    prog_total = {int(k): int(v["total_credits"]) for k, v in PROGRAMS.items()}
    elective_need = {int(k): int(v["major_elective_credits"]) for k, v in PROGRAMS.items()}

    for _, s in ST.iterrows():
        sid, pid, level = int(s.student_id), int(s.program_id), int(s.level)
        a = attempts(sid)
        qp, cr = gpa(a)
        cum = qp / cr if cr else None
        status = "probation" if (cum is not None and cum < PROBATION_GPA) else "regular"
        tq, tc = gpa(a[a.semester == s.current_semester])
        term = tq / tc if tc else None
        passed = passed_set(sid)
        pc = programme(pid)
        attrs = dict(student_id=sid, program_id=pid, level=level, standing=status,
                     failed_attempts=int((a.grade == "F").sum()), has_history=not a.empty)

        def add(service, check, ok):
            checks.append(dict(attrs, service=service, check=check, passed=bool(ok)))

        c = compute_credits_summary(sid)
        expected_completed = int(a[a.passed == "Yes"].drop_duplicates("course_id").credits.sum())
        add("Credits", "completed credit hours", c["completed"]["total"] == expected_completed)
        add("Credits", "programme total credit hours", c["totals"]["program_total_credits"] == prog_total[pid])

        snap = build_student_snapshot(sid)
        add("Snapshot", "number of passed courses", snap["passed_courses_count"] == len(passed))
        add("Snapshot", "academic standing", snap["student"].get("status_computed") == status)

        g = get_gpa_summary(sid)["official"]
        gc = (g.get("cumulative_gpa") or {}).get("cumulative_gpa_4")
        gt = (g.get("term_gpa") or {}).get("term_gpa_4")
        add("GPA", "cumulative GPA", (cum is None and gc is None) or (cum is not None and gc is not None and abs(gc - cum) <= GPA_TOL))
        add("GPA", "term GPA", (term is None and gt is None) or (term is not None and gt is not None and abs(gt - term) <= GPA_TOL))

        for cid, v in pc.items():
            exp = cid not in passed and all(p in passed for p in v["prereqs"])
            kind = "already passed" if cid in passed else ("eligible" if exp else "missing prerequisite")
            ok = check_course_eligibility(sid, cid)["eligible"] == exp
            checks.append(dict(attrs, service="Eligibility", check=kind, passed=ok))

        cap = CAP_PROBATION if status == "probation" else CAP_REGULAR
        el_done = sum(v["credits"] for x, v in pc.items() if v["type"] == "elective" and x in passed)
        exp_list = expected_recommendation(pc, passed, level, cap, max(0, elective_need[pid] - el_done))
        rec = [r["course_id"] for r in recommend_courses(sid)["recommended"]]
        tot = sum(pc[x]["credits"] for x in rec)
        add("Recommendation", "identical to expected list", rec == exp_list)
        add("Recommendation", "no course already passed", all(x not in passed for x in rec))
        add("Recommendation", "all prerequisites passed", all(all(p in passed for p in pc[x]["prereqs"]) for x in rec))
        add("Recommendation", "level at most current level + 1", all(pc[x]["level"] <= level + 1 for x in rec))
        add("Recommendation", "credit-hour limit for standing", tot <= cap)
        add("Recommendation", "at most six courses", len(rec) <= MAX_COURSES)

        pool = sorted(x for x, v in pc.items() if x not in passed and all(p in passed for p in v["prereqs"]))
        if len(pool) >= 2:
            for label, grades in [("random grades", None), ("all A+", "A+"), ("one failing grade", "F")]:
                chosen = rnd.sample(pool, 2)
                if grades is None:
                    plan = [(x, rnd.choice(list(OFFICIAL))) for x in chosen]
                elif grades == "F":
                    plan = [(chosen[0], "F"), (chosen[1], rnd.choice(list(OFFICIAL)))]
                else:
                    plan = [(x, grades) for x in chosen]
                out = simulate_expected_gpa(sid, [{"course_id": x, "expected_grade": gr} for x, gr in plan])["expected"]
                pq = sum(OFFICIAL[gr] * pc[x]["credits"] for x, gr in plan)
                pcr = sum(pc[x]["credits"] for x, gr in plan)
                et = pq / pcr if pcr else None
                ec = (qp + pq) / (cr + pcr) if (cr + pcr) else None
                ok_t = et is not None and abs(out["term_gpa_4"] - et) <= GPA_TOL
                ok_c = ec is not None and abs(out["cumulative_gpa_4"] - ec) <= GPA_TOL
                add("GPA simulation", f"expected term GPA ({label})", ok_t)
                add("GPA simulation", f"expected cumulative GPA ({label})", ok_c)

    df = pd.DataFrame(checks)

    def summary(frame, by):
        g = frame.groupby(by).passed.agg(["sum", "count"])
        return [dict(zip(by if isinstance(by, list) else [by], k if isinstance(k, tuple) else (k,)),
                     passed=int(r["sum"]), total=int(r["count"]), accuracy=round(100 * r["sum"] / r["count"], 2))
                for k, r in g.iterrows()]

    st = ST.assign(failed=ST.student_id.map(lambda x: int((attempts(x).grade == "F").sum())))
    result = {
        "dataset": {
            "students": int(len(ST)), "programmes": int(ST.program_id.nunique()),
            "students_with_history": int(AT.student_id.nunique()),
            "students_on_probation": int((df.drop_duplicates("student_id").standing == "probation").sum()),
            "students_with_failed_attempts": int((st.failed > 0).sum()),
            "failed_attempts_later_repeated": int((AT.grade == "F").sum()),
            "completed_course_records": int(len(AT)),
        },
        "overall": {"passed": int(df.passed.sum()), "total": int(len(df)),
                    "accuracy": round(100 * df.passed.mean(), 2)},
        "by_service": summary(df, "service"),
        "by_check": summary(df, ["service", "check"]),
        "by_programme": summary(df, "program_id"),
        "by_standing": summary(df, "standing"),
        "by_failed_attempts": summary(df.assign(has_failed=df.failed_attempts > 0), "has_failed"),
        "failures": df[~df.passed].to_dict("records"),
        "settings": {"seed": SEED, "gpa_tolerance": GPA_TOL, "probation_gpa": PROBATION_GPA,
                     "credit_caps": {"probation": CAP_PROBATION, "regular": CAP_REGULAR}, "max_courses": MAX_COURSES},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=int), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ["dataset", "overall", "by_service"]}, ensure_ascii=False, indent=2))
    print(f"Failures: {len(result['failures'])}. Full results: {OUT}")


if __name__ == "__main__":
    main()
