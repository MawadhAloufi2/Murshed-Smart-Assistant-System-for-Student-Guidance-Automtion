import json
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_study_plan_full as E
from utils.gpa_calc import gpa_from_attempts, academic_status
from services.recommend_service import recommend_courses

OUT = E.ROOT / "tests" / "evaluation_results" / "recommendation_strategies.json"
MAX_TERMS = 20
PR = E.PR.set_index("program_id")


def type_rank(v):
    return 0 if v["type"] == "required" else (1 if v["type"] == "elective" else 2)


def descendants(pc):
    rev = {}
    for c, v in pc.items():
        for p in v["prereqs"]:
            rev.setdefault(p, set()).add(c)
    memo = {}

    def d(c):
        if c in memo:
            return memo[c]
        memo[c] = set()
        out = set()
        for k in rev.get(c, ()):
            out |= {k} | d(k)
        memo[c] = out
        return out
    return {c: len(d(c)) for c in pc}


def strategies(pc, rnd):
    un = E.unlock_counts(pc)
    de = descendants(pc)
    rr = {c: rnd.random() for c in pc}
    return {
        "unlock score (Murshed)": lambda c: (type_rank(pc[c]), pc[c]["level"], -un[c], c),
        "study-plan order": lambda c: (type_rank(pc[c]), pc[c]["level"], c),
        "random order": lambda c: (type_rank(pc[c]), rr[c]),
        "all descendants": lambda c: (type_rank(pc[c]), pc[c]["level"], -de[c], c),
    }


def select(pc, passed, level, cap, key, elective_needed, max_courses=6):
    pool = [c for c, v in pc.items()
            if c not in passed and v["level"] <= level + 1 and all(p in passed for p in v["prereqs"])]
    pool.sort(key=key)
    rec, tot = [], 0
    for c in pool:
        if len(rec) >= max_courses:
            break
        if tot + pc[c]["credits"] > cap:
            continue
        rec.append(c)
        tot += pc[c]["credits"]
    if elective_needed > 0 and len(rec) < max_courses and not any(pc[c]["type"] == "elective" for c in rec):
        for c in pool:
            if pc[c]["type"] == "elective" and c not in rec and tot + pc[c]["credits"] <= cap:
                rec.append(c)
                break
    return rec


def finished(pc, passed, need_el):
    req = all(c in passed for c, v in pc.items() if v["type"] == "required")
    el = sum(v["credits"] for c, v in pc.items() if v["type"] == "elective" and c in passed)
    return req and el >= need_el


def run(seed=E.SEED):
    rows, identical = [], 0
    for _, s in E.ST.iterrows():
        sid, pid = int(s.student_id), int(s.program_id)
        pc = E.programme(pid)
        need_el = int(PR.loc[pid, "major_elective_credits"])
        maxlev = max(v["level"] for v in pc.values())
        p0 = E.passed_set(sid)
        status = academic_status(gpa_from_attempts(E.ATTEMPTS.get(str(sid), []))["gpa_4"]) or "regular"
        cap0 = 12 if status == "probation" else 15
        rnd = random.Random(seed + sid)
        for name, key in strategies(pc, rnd).items():
            passed, lev, terms, first, unlocked1, term_credits = set(p0), int(s.level), 0, None, 0, []
            while not finished(pc, passed, need_el) and terms < MAX_TERMS:
                el_rem = max(0, need_el - sum(v["credits"] for c, v in pc.items() if v["type"] == "elective" and c in passed))
                rec = select(pc, passed, lev, cap0 if terms == 0 else 15, key, el_rem)
                term_credits.append(sum(pc[c]["credits"] for c in rec))
                if terms == 0:
                    first = rec
                    before = {c for c, v in pc.items() if c not in passed and all(p in passed for p in v["prereqs"])}
                passed |= set(rec)
                terms += 1
                lev = min(lev + 1, maxlev)
                if terms == 1:
                    after = {c for c, v in pc.items() if c not in passed and all(p in passed for p in v["prereqs"])}
                    unlocked1 = len(after - before)
            if name.startswith("unlock"):
                agent = [r["course_id"] for r in recommend_courses(sid)["recommended"]]
                identical += agent == (first or [])
            done = finished(pc, passed, need_el)
            nz = [x for x in term_credits if x > 0]
            rows.append(dict(student_id=sid, program_id=pid, status=status, strategy=name, completed=done,
                             terms=terms if done else None, unlocked_next_term=unlocked1,
                             credits_first_term=term_credits[0] if term_credits else 0,
                             mean_credits_per_term=float(np.mean(nz)) if nz else None,
                             sd_credits_per_term=float(np.std(term_credits)) if term_credits else None))
    return pd.DataFrame(rows), identical


def main():
    D, identical = run()
    ok = D.groupby("student_id").completed.all()
    C = D[D.student_id.isin(ok[ok].index)]
    summary = C.groupby("strategy").agg(
        terms_mean=("terms", "mean"), unlocked_next_term=("unlocked_next_term", "mean"),
        credits_first_term=("credits_first_term", "mean"), mean_credits_per_term=("mean_credits_per_term", "mean"),
        sd_credits_per_term=("sd_credits_per_term", "mean")).round(3)
    ref = "unlock score (Murshed)"
    tests = {}
    for metric in ["terms", "unlocked_next_term", "sd_credits_per_term"]:
        P = C.pivot(index="student_id", columns="strategy", values=metric)
        for other in P.columns:
            if other == ref:
                continue
            d = P[ref] - P[other]
            tests[f"{metric}: {ref} vs {other}"] = {
                "mean_difference": round(float(d.mean()), 3),
                "lower": int((d < 0).sum()), "equal": int((d == 0).sum()), "higher": int((d > 0).sum()),
                "wilcoxon_p": float(wilcoxon(P[ref], P[other]).pvalue) if (d != 0).any() else None}
    res = {"students": int(D.student_id.nunique()), "completing_under_all_strategies": int(ok.sum()),
           "completion_rate_by_strategy": D.groupby("strategy").completed.mean().round(3).to_dict(),
           "first_term_list_identical_to_agent": f"{identical}/{D.student_id.nunique()}",
           "summary": summary.reset_index().to_dict(orient="records"), "paired_tests": tests,
           "assumptions": ["every recommended course is passed", "level advances by one each term",
                           "every course offered every term", "no timetable conflicts"]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary.to_string())
    print(json.dumps(tests, indent=2))
    print("first-term list identical to agent output:", identical)


if __name__ == "__main__":
    main()
