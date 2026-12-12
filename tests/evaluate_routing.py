import json
import random
import re
import sys
import types
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_fake = types.ModuleType("firebase.firebase_config")
_fake.db = None
sys.modules["firebase.firebase_config"] = _fake
from chatbot.input_guard import validate_user_input
from chatbot.intents import detect_intent

GOLD = json.load(open(ROOT / "tests" / "evaluation" / "chatbot_gold.json", encoding="utf-8"))
OUT_DIR = ROOT / "tests" / "evaluation_results"
SEED = 2026


def route(message, student_id=1001, language="ar"):
    g = validate_user_input(message=message, student_id=student_id, language=language)
    if not g.get("ok"):
        return "input_guard", "input_error", g.get("error_code")
    det = detect_intent(g.get("normalized_message", message))
    agent = "knowledge_base" if det["intent"] == "knowledge_base_query" else "study_plan"
    return agent, det["intent"], None


def classification_report(gold):
    rows = []
    for g in gold:
        a, i, e = route(g["message"])
        rows.append(dict(message=g["message"], expected=g["expected_intent"], predicted=i,
                         correct=(a == g["expected_agent"] and i == g["expected_intent"])))
    D = pd.DataFrame(rows)
    labels = sorted(set(D.expected) | set(D.predicted))
    per = {}
    for c in labels:
        tp = int(((D.expected == c) & (D.predicted == c)).sum())
        fp = int(((D.expected != c) & (D.predicted == c)).sum())
        fn = int(((D.expected == c) & (D.predicted != c)).sum())
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        per[c] = dict(support=int((D.expected == c).sum()), precision=round(p, 3), recall=round(r, 3), f1=round(f, 3))
    sup = sum(v["support"] for v in per.values())
    cm = pd.crosstab(D.expected, D.predicted).reindex(index=labels, columns=labels, fill_value=0)
    return dict(n=len(D), accuracy=round(float(D.correct.mean()), 4),
                macro_f1=round(sum(v["f1"] for v in per.values() if v["support"]) / sum(1 for v in per.values() if v["support"]), 3),
                weighted_f1=round(sum(v["f1"] * v["support"] for v in per.values()) / sup, 3),
                per_intent=per, confusion_matrix={k: {kk: int(vv) for kk, vv in row.items()} for k, row in cm.to_dict(orient="index").items()},
                errors=D[~D.correct].to_dict(orient="records"))


AR = re.compile(r'[ء-ي]')
def words(m): return m.split(' ')
def is_ar_word(w): return bool(AR.search(w)) and not re.search(r'[A-Za-z0-9]', w)
def per_word(m, f, rnd):
    ws = words(m); idx = [i for i, w in enumerate(ws) if is_ar_word(w) and len(re.sub(r'[^ء-ي]', '', w)) >= 3]
    if not idx: return None
    i = rnd.choice(idx); nw = f(ws[i], rnd)
    if nw is None or nw == ws[i]: return None
    ws[i] = nw; return ' '.join(ws)
def letters(w): return [k for k, ch in enumerate(w) if AR.match(ch)]
def drop(w, r): L = letters(w); k = r.choice(L[1:]) if len(L) > 1 else None; return None if k is None else w[:k] + w[k+1:]
def swap(w, r):
    L = [k for k in letters(w) if k + 1 < len(w) and AR.match(w[k+1]) and w[k] != w[k+1]]
    if not L: return None
    k = r.choice(L); return w[:k] + w[k+1] + w[k] + w[k+2:]
def dup(w, r): L = letters(w); k = r.choice(L); return w[:k] + w[k] + w[k:]
PER_WORD = ('letter deleted in one word', 'adjacent letters swapped in one word', 'letter repeated in one word')
PERT = {
    'hamza and alef variants (أ إ آ → ا)': lambda m, r: re.sub('[أإآ]', 'ا', m) if re.search('[أإآ]', m) else None,
    'taa marbuta written as haa (ة → ه)': lambda m, r: re.sub('ة', 'ه', m) if 'ة' in m else None,
    'alef maqsura and yaa swapped (ى ↔ ي at word end)': lambda m, r: (re.sub(r'ى\b', 'ي', m) if re.search(r'ى\b', m) else re.sub(r'ي\b', 'ى', m)) if re.search(r'[ىي]\b', m) else None,
    'question mark removed': lambda m, r: re.sub(r'[؟?]', '', m).strip() if re.search(r'[؟?]', m) else None,
    'letter deleted in one word': lambda m, r: per_word(m, drop, r),
    'adjacent letters swapped in one word': lambda m, r: per_word(m, swap, r),
    'letter repeated in one word': lambda m, r: per_word(m, dup, r),
}

def robustness(gold, seed=SEED, reps=5):
    gold = [g for g in gold if g["expected_agent"] != "input_guard"]
    rows = []
    for name, f in PERT.items():
        for g in gold:
            for k in range(reps if name in PER_WORD else 1):
                r = random.Random(f"{seed}-{name}-{g['message']}-{k}")
                m2 = f(g["message"], r)
                if not m2:
                    continue
                a, i, e = route(m2)
                rows.append(dict(variation=name, original=g["message"], variant=m2, expected=g["expected_intent"],
                                 predicted=i, error_code=e, correct=(a == g["expected_agent"] and i == g["expected_intent"])))
    return pd.DataFrame(rows).drop_duplicates(["variation", "variant"])


def main():
    rep = classification_report(GOLD)
    R = robustness(GOLD)
    s = R.groupby("variation", sort=False).correct.agg(["sum", "count"])
    rep["robustness"] = {"by_variation": {k: {"correct": int(v["sum"]), "total": int(v["count"])} for k, v in s.iterrows()},
                         "total": {"correct": int(R.correct.sum()), "total": int(len(R))},
                         "errors_by_outcome": {f"{a} -> {b}": int(n) for (a, b), n in R[~R.correct].groupby(["expected", "predicted"]).size().items()}}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "routing_analysis.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    R.to_csv(OUT_DIR / "routing_robustness.csv", index=False, encoding="utf-8-sig")
    print(json.dumps({k: rep[k] for k in ("n", "accuracy", "macro_f1", "weighted_f1")}, indent=2))
    print(pd.DataFrame(rep["per_intent"]).T.to_string())
    print(s.to_string())
    print("total", int(R.correct.sum()), "/", len(R))


if __name__ == "__main__":
    main()
