import argparse
import json
import platform
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_routing as ER

BASE_URL = "http://127.0.0.1:5000"
TIMEOUT = 120
SEED = 2026
KB_DATASET = ROOT / "knowledge_base" / "data" / "knowledge_base_dataset_ready.xlsx"
OUT = ROOT / "tests" / "evaluation_results"
REFUSAL_MARKERS = [
    "لم أجد إجابة واضحة في اللائحة المسترجعة",
    "لم أجد نتائج مسترجعة كافية",
    "لم أتمكن من توليد إجابة واضحة",
]
BERTSCORE_MODEL = "bert-base-multilingual-cased"
SENTENCE_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
GROUNDING_THRESHOLD = 0.6


LLM_MODEL = "gpt-4.1-mini"
INTENT_PROMPT = """You route messages sent to an Arabic academic advising chatbot for university students.
Classify the student's message into exactly one of these intents:

- snapshot: the student asks for an overall summary of his or her own academic record (level, standing, completed courses).
- credits_summary: the student asks about his or her own completed or remaining credit hours.
- gpa_summary: the student asks for his or her own current term or cumulative GPA.
- gpa_simulate: the student gives expected grades for specific courses and asks what his or her GPA would become.
- eligibility_check: the student asks whether he or she can register for a specific course (prerequisites).
- recommendations: the student asks which courses he or she should register for next term.
- knowledge_base_query: the student asks about university regulations, rules, policies, procedures, rights,
  conduct, discipline, examinations, grading rules or definitions, including questions that mention the
  student's own situation but ask what the rules say.
- out_of_scope: anything else, including questions about other university services, greetings and unclear text.

Messages may be in Modern Standard Arabic, Saudi dialect or mixed Arabic and English.
Reply only with JSON: {"intent": "<one of the eight labels>"}"""
LLM_LABELS = {"snapshot", "credits_summary", "gpa_summary", "gpa_simulate", "eligibility_check",
              "recommendations", "knowledge_base_query", "out_of_scope"}


def llm_classifier():
    import os
    from dotenv import load_dotenv
    from openai import OpenAI
    load_dotenv(ROOT / ".env")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def classify(msg):
        t0 = time.time()
        r = client.chat.completions.create(
            model=LLM_MODEL, temperature=0, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": INTENT_PROMPT}, {"role": "user", "content": msg}])
        try:
            lab = json.loads(r.choices[0].message.content).get("intent", "")
        except Exception:
            lab = ""
        return (lab if lab in LLM_LABELS else "invalid"), round(time.time() - t0, 2)
    return classify


def load(path, sheet):
    df = pd.read_excel(path, sheet_name=sheet)
    if len(df) and str(df.iloc[0].get("item_no", "")).strip() == "رقم البند":
        df = df.iloc[1:].reset_index(drop=True)
    df = df[df["student_question"].notna() & df["student_question"].astype(str).str.strip().ne("")]
    if "valid" in df.columns:
        df = df[~df["valid"].astype(str).str.strip().isin(["لا", "no", "No", "0"])]
    return df.reset_index(drop=True)


def post(path, payload):
    t0 = time.time()
    r = requests.post(BASE_URL + path, json=payload, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("data") or {}, round(time.time() - t0, 2)


def ask(q):
    d, t = post("/api/knowledge-base/ask", {"query": q, "top_k": 3})
    src = d.get("sources", []) or []
    return dict(answer=d.get("answer", ""), mode=d.get("mode", ""),
                source_ids=[str(s.get("id", "")).strip() for s in src],
                source_articles=[f"{s.get('regulation', '')} | {s.get('article', '')}" for s in src],
                source_texts=[s.get("content", "") for s in src], seconds=t)


def retrieve(q):
    d, t = post("/api/knowledge-base/retrieve", {"query": q, "top_k": 3})
    return [str(x.get("metadata", {}).get("id", "")).strip() for x in d.get("results", [])], t


def refused(a):
    return any(m in (a or "") for m in REFUSAL_MARKERS)


def rank(ids, target):
    return ids.index(str(target)) + 1 if str(target) in ids else None


def metrics(ranks):
    n = len(ranks)
    if not n:
        return {"n": 0}
    hit = lambda k: sum(1 for r in ranks if r is not None and r <= k)
    return {"n": n, "hit@1": hit(1), "hit@1_rate": round(hit(1) / n, 4), "hit@3": hit(3),
            "hit@3_rate": round(hit(3) / n, 4),
            "mrr@3": round(sum(1 / r for r in ranks if r is not None and r <= 3) / n, 4)}


def environment():
    info = {"date": datetime.now().isoformat(timespec="seconds"), "python": platform.python_version(),
            "os": platform.platform(), "machine": platform.machine(), "processor": platform.processor()}
    try:
        import psutil
        info["memory_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
    except Exception:
        pass
    return info


def run_kb(path):
    items = []
    for sheet in ["answerable", "incomplete"]:
        for _, r in load(path, sheet).iterrows():
            it = dict(sheet=sheet, item_no=int(r.item_no), writer=r.get("writer"), variety=r.get("variety"),
                      regulation=str(r.get("regulation", "")).strip(), target_id=str(int(r.target_id)),
                      question=str(r.student_question).strip())
            try:
                it.update(ask(it["question"]))
                it["rank"] = rank(it["source_ids"], it["target_id"])
                it["refused"] = refused(it["answer"])
            except Exception as e:
                it["error"] = str(e)
            items.append(it)
            print(f"{sheet} #{it['item_no']} rank={it.get('rank')} mode={it.get('mode')}")
    for _, r in load(path, "two_articles").iterrows():
        if str(r.get("possible", "")).strip() == "لا":
            continue
        a, b = str(int(r.target_id_a)), str(int(r.target_id_b))
        it = dict(sheet="two_articles", item_no=int(r.item_no), writer=r.get("writer"),
                  regulation=str(r.get("regulation", "")).strip(), target_id=f"{a}+{b}",
                  question=str(r.student_question).strip())
        try:
            it.update(ask(it["question"]))
            it["both_in_top3"] = a in it["source_ids"] and b in it["source_ids"]
            it["any_in_top3"] = a in it["source_ids"] or b in it["source_ids"]
            it["refused"] = refused(it["answer"])
        except Exception as e:
            it["error"] = str(e)
        items.append(it)
        print(f"two_articles #{it['item_no']} both={it.get('both_in_top3')}")
    for _, r in load(path, "unanswerable").iterrows():
        it = dict(sheet="unanswerable", item_no=int(r.item_no), writer=r.get("writer"), variety=r.get("variety"),
                  question=str(r.student_question).strip())
        try:
            it.update(ask(it["question"]))
            it["refused"] = refused(it["answer"])
        except Exception as e:
            it["error"] = str(e)
        items.append(it)
        print(f"unanswerable #{it['item_no']} declined={it.get('refused')}")
    return items


def run_typos(path):
    rows = []
    for _, r in load(path, "answerable").iterrows():
        q = str(r.student_question).strip()
        for name in ER.PER_WORD:
            v = ER.PERT[name](q, random.Random(f"{SEED}-{name}-{int(r.item_no)}"))
            if not v or v == q:
                continue
            try:
                ids, t = retrieve(v)
                rows.append(dict(item_no=int(r.item_no), variation=name, variant=v, target_id=str(int(r.target_id)),
                                 rank=rank(ids, int(r.target_id)), seconds=t))
            except Exception as e:
                rows.append(dict(item_no=int(r.item_no), variation=name, variant=v, error=str(e)))
    return pd.DataFrame(rows)


ROUTING_SHEETS = ["answerable", "incomplete", "two_articles", "unanswerable", "study_plan"]
NOT_ANSWERED = {"help", "input_error", "out_of_scope"}


def expected_intent(sheet, r):
    if sheet == "study_plan":
        return r.get("expected_intent")
    return "knowledge_base_query" if sheet != "unanswerable" else "out_of_scope"


def route_row(q, classify):
    agent, intent, err = ER.route(q)
    row = dict(keyword=intent, error_code=err,
               keyword_fallback="knowledge_base_query" if intent == "help" else intent)
    if classify:
        row["llm"], row["llm_seconds"] = classify(q)
    return row


def mark_correct(D, methods):
    for m in methods:
        D[f"{m}_correct"] = D.apply(
            lambda x: (x[m] in NOT_ANSWERED) if x.expected == "out_of_scope" else x[m] == x.expected, axis=1)
    return D


def run_routing(path, classify=None):
    rows = []
    for sheet in ROUTING_SHEETS:
        for _, r in load(path, sheet).iterrows():
            q = str(r.student_question)
            rows.append(dict(sheet=sheet, item_no=int(r.item_no), variety=r.get("variety"),
                             expected=expected_intent(sheet, r), question=q, **route_row(q, classify)))
    D = pd.DataFrame(rows)
    return mark_correct(D, ["keyword", "keyword_fallback"] + (["llm"] if classify else []))


def run_routing_typos(path, classify=None):
    rows = []
    for sheet in ROUTING_SHEETS:
        for _, r in load(path, sheet).iterrows():
            q = str(r.student_question).strip()
            for name in ER.PER_WORD:
                v = ER.PERT[name](q, random.Random(f"{SEED}-routing-{sheet}-{name}-{int(r.item_no)}"))
                if not v or v == q:
                    continue
                rows.append(dict(sheet=sheet, item_no=int(r.item_no), variety=r.get("variety"), variation=name,
                                 expected=expected_intent(sheet, r), question=q, variant=v, **route_row(v, classify)))
    D = pd.DataFrame(rows)
    if D.empty:
        return D
    return mark_correct(D, ["keyword", "keyword_fallback"] + (["llm"] if classify else []))


def routing_typos_summary(T, D):
    methods = [m for m in ["keyword", "keyword_fallback", "llm"] if f"{m}_correct" in T]
    base = D.set_index(["sheet", "item_no"])
    out = {}
    for m in methods:
        orig_ok = T.apply(lambda x: bool(base.loc[(x.sheet, x.item_no), f"{m}_correct"]), axis=1)
        var_ok = T[f"{m}_correct"].astype(bool)
        out[m] = {
            "variants_correct": f"{int(var_ok.sum())}/{len(T)}",
            "by_sheet": {sh: f"{int(g[f'{m}_correct'].sum())}/{len(g)}" for sh, g in T.groupby("sheet")},
            "by_variation": {v: f"{int(g[f'{m}_correct'].sum())}/{len(g)}" for v, g in T.groupby("variation")},
            "original_correct_variant_wrong": int((orig_ok & ~var_ok).sum()),
            "original_wrong_variant_correct": int((~orig_ok & var_ok).sum()),
        }
    return out


def routing_summary(D):
    methods = [m for m in ["keyword", "keyword_fallback", "llm"] if f"{m}_correct" in D]
    out = {}
    for m in methods:
        out[m] = {sh: {"correct": int(g[f"{m}_correct"].sum()), "n": len(g)} for sh, g in D.groupby("sheet")}
        sp = D[D.sheet == "study_plan"]
        out[m]["study_plan_by_intent"] = {k: f"{int(g[f'{m}_correct'].sum())}/{len(g)}" for k, g in sp.groupby("expected")}
        kb = D[D.sheet == "answerable"]
        out[m]["answerable_by_variety"] = {k: f"{int(g[f'{m}_correct'].sum())}/{len(g)}" for k, g in kb.groupby("variety")}
        if m == "keyword":
            out[m]["clarification_question_shown"] = {sh: f"{int((g.keyword == 'help').sum())}/{len(g)}" for sh, g in D.groupby("sheet")}
        out[m]["regulation_questions_sent_to_study_plan"] = int(
            (D.sheet.isin(["answerable", "incomplete", "two_articles"]) &
             D[m].isin(["snapshot", "credits_summary", "gpa_summary", "gpa_simulate", "eligibility_check", "recommendations"])).sum())
    if "llm_seconds" in D:
        out["llm_seconds_mean"] = round(D.llm_seconds.mean(), 2)
        out["llm_invalid_labels"] = int((D.llm == "invalid").sum())
    return out


def repeat_check(items, n):
    ans = [i for i in items if i["sheet"] == "answerable" and "error" not in i][:n]
    same_sources = same_answer = 0
    for i in ans:
        again = ask(i["question"])
        same_sources += again["source_ids"] == i["source_ids"]
        same_answer += again["answer"].strip() == i["answer"].strip()
    return {"n": len(ans), "identical_sources": same_sources, "identical_answers": same_answer}


def add_bertscore(items, kb):
    from bert_score import score
    ref = dict(zip(kb["id"].astype(str).str.strip(), kb["الإجابة"].astype(str)))
    sel = [i for i in items if i["sheet"] == "answerable" and i.get("mode") == "openai" and not i.get("refused")]
    if not sel:
        return
    P, R, F = score([i["answer"] for i in sel], [ref[i["target_id"]] for i in sel],
                    model_type=BERTSCORE_MODEL, lang="ar", verbose=False)
    for i, f in zip(sel, F.tolist()):
        i["bertscore_f1"] = round(f, 4)


def add_grounding(items):
    import re
    from sentence_transformers import SentenceTransformer, util
    split = lambda t: [p.strip() for p in re.split(r"[\.\!\?؟\n]+", t or "") if len(p.strip().split()) >= 3]
    model = SentenceTransformer(SENTENCE_MODEL)
    for i in items:
        if i["sheet"] != "answerable" or i.get("mode") != "openai" or i.get("refused"):
            continue
        a = split(i["answer"])
        s = [x for t in i.get("source_texts", []) for x in split(t)]
        if a and s:
            sim = util.cos_sim(model.encode(a, convert_to_tensor=True), model.encode(s, convert_to_tensor=True))
            best = sim.max(dim=1).values.tolist()
            i["grounded_share"] = round(sum(b >= GROUNDING_THRESHOLD for b in best) / len(best), 4)


def rating_sheets(items, kb):
    ref = kb.set_index(kb["id"].astype(str).str.strip())
    rows = []
    for i in items:
        if i["sheet"] != "answerable" or "error" in i:
            continue
        k = ref.loc[i["target_id"]]
        rows.append({"item_no": i["item_no"], "السؤال": i["question"],
                     "المادة المرجعية": f"{k['اللائحة']} | {k['المادة']}", "نص المادة المرجعية": k["الإجابة"],
                     "المستند المسترجع 1": i["source_texts"][0] if len(i["source_texts"]) > 0 else "",
                     "المستند المسترجع 2": i["source_texts"][1] if len(i["source_texts"]) > 1 else "",
                     "المستند المسترجع 3": i["source_texts"][2] if len(i["source_texts"]) > 2 else "",
                     "إجابة مرشد": i["answer"],
                     "الصحة (صحيحة/صحيحة جزئياً/خاطئة)": "", "الصلة بالسؤال (نعم/لا)": "",
                     "الاكتمال (مكتملة/مكتملة جزئياً/ناقصة)": "", "محتوى غير مدعوم من المستندات (نعم/لا)": "",
                     "الإحالة إلى المادة صحيحة (نعم/لا/لا توجد إحالة)": "", "ملاحظات": ""})
    df = pd.DataFrame(rows)
    for rater in ["R1", "R2"]:
        df.to_excel(OUT / f"rating_sheet_{rater}.xlsx", index=False)


def summarise(items, typos, routing, rep, env):
    ok = [i for i in items if "error" not in i]
    s = {"environment": env, "errors": len(items) - len(ok)}
    for sheet in ["answerable", "incomplete"]:
        sel = [i for i in ok if i["sheet"] == sheet]
        s[sheet] = metrics([i.get("rank") for i in sel])
        s[sheet]["by_variety"] = {v: metrics([i.get("rank") for i in sel if i.get("variety") == v])
                                  for v in sorted({str(i.get("variety")) for i in sel})}
        s[sheet]["by_regulation"] = {g: metrics([i.get("rank") for i in sel if i.get("regulation") == g])
                                     for g in sorted({i.get("regulation") for i in sel})}
        s[sheet]["answers_declined"] = sum(1 for i in sel if i.get("refused"))
        s[sheet]["answer_modes"] = pd.Series([i.get("mode") for i in sel]).value_counts().to_dict()
    two = [i for i in ok if i["sheet"] == "two_articles"]
    s["two_articles"] = {"n": len(two), "both_in_top3": sum(i["both_in_top3"] for i in two),
                         "any_in_top3": sum(i["any_in_top3"] for i in two)}
    un = [i for i in ok if i["sheet"] == "unanswerable"]
    s["unanswerable"] = {"n": len(un), "declined": sum(1 for i in un if i.get("refused"))}
    if len(typos) and "rank" in typos:
        t = typos[typos["error"].isna()] if "error" in typos else typos
        s["typo_variants"] = {"all": metrics(list(t["rank"].where(t["rank"].notna(), None))),
                              **{v: metrics(list(g["rank"].where(g["rank"].notna(), None)))
                                 for v, g in t.groupby("variation")}}
    s["routing"] = routing_summary(routing)
    bs = [i["bertscore_f1"] for i in ok if "bertscore_f1" in i]
    if bs:
        s["bertscore_f1_mean"] = round(sum(bs) / len(bs), 4)
    gr = [i["grounded_share"] for i in ok if "grounded_share" in i]
    if gr:
        s["grounded_share_mean"] = round(sum(gr) / len(gr), 4)
    s["repeat_check"] = rep
    s["seconds_per_question_mean"] = round(sum(i["seconds"] for i in ok) / len(ok), 2) if ok else None
    return s


def main():
    global BASE_URL
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True)
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--skip-typos", action="store_true")
    ap.add_argument("--skip-bertscore", action="store_true")
    ap.add_argument("--skip-grounding", action="store_true")
    ap.add_argument("--repeat", type=int, default=10)
    ap.add_argument("--skip-llm-routing", action="store_true")
    a = ap.parse_args()
    BASE_URL = a.base_url
    OUT.mkdir(parents=True, exist_ok=True)
    env = environment()
    kb = pd.read_excel(KB_DATASET)

    classify = None if a.skip_llm_routing else llm_classifier()
    routing = run_routing(a.sheet, classify)
    routing.to_csv(OUT / "independent_routing.csv", index=False, encoding="utf-8-sig")
    routing_typos = pd.DataFrame() if a.skip_typos else run_routing_typos(a.sheet, classify)
    if len(routing_typos):
        routing_typos.to_csv(OUT / "independent_routing_typos.csv", index=False, encoding="utf-8-sig")
    requests.get(BASE_URL + "/api/health", timeout=10).raise_for_status()
    items = run_kb(a.sheet)
    typos = pd.DataFrame() if a.skip_typos else run_typos(a.sheet)
    rep = repeat_check(items, a.repeat) if a.repeat else {}
    if not a.skip_bertscore:
        add_bertscore(items, kb)
    if not a.skip_grounding:
        add_grounding(items)
    rating_sheets(items, kb)
    summary = summarise(items, typos, routing, rep, env)
    if len(routing_typos):
        summary["routing_typos"] = routing_typos_summary(routing_typos, routing)

    (OUT / "independent_evaluation.json").write_text(
        json.dumps({"summary": summary, "intent_prompt": INTENT_PROMPT, "items": items}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    pd.DataFrame([{k: v for k, v in i.items() if k != "source_texts"} for i in items]) \
        .to_csv(OUT / "independent_items.csv", index=False, encoding="utf-8-sig")
    if len(typos):
        typos.to_csv(OUT / "independent_typos.csv", index=False, encoding="utf-8-sig")
    print(json.dumps({k: v for k, v in summary.items() if k != "environment"}, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
