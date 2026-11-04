# Evaluation comparison

Prepared for the academic handoff on 2026-11-04. This report reads the existing artifacts; it does not rerun evaluation or change scores, questions, gold files, datasets, or plots.

## Sources

- Current: [evaluation_results.json](../tests/evaluation_results/evaluation_results.json).
- Previous: [evaluation_results_OLD.json](../tests/evaluation_results/evaluation_results_OLD.json).
- Method: [evaluate_agents.py](../tests/evaluate_agents.py).

The `_OLD` file is the baseline for this report. Other saved runs and earlier console output are not substituted for it. Neither JSON contains an explicit evaluation timestamp; no run date or causal attribution is inferred.

## Results

| Component / metric | Previous | Current | Score change | Correct change | Test-count change |
| --- | --- | --- | --- | --- | --- |
| Study Plan Agent / Accuracy | 100% (15/15) | 100% (15/15) | 0.00 percentage points | 0 | 0 |
| Knowledge Base Agent / Top-3 Retrieval Accuracy | 96.55% (364/377) | 97.87% (368/376) | +1.32 percentage points | +4 | -1 |
| Chatbot Layer / Intent Routing Accuracy | 96.43% (27/28) | 96.43% (27/28) | 0.00 percentage points | 0 | 0 |

Score differences use the rounded percentages stored in the JSON summaries. Counting `passed: true` detail rows independently reproduces all six summary counts. Current failures are 0 study-plan cases, 8 retrieval cases, and 1 routing case; previous failures were 0, 13, and 1 respectively.

## Knowledge-base test-set changes

The baseline contains 377 rows and the current result contains 376 rows, with 373 shared question IDs:

| Change | Question IDs / count |
| --- | --- |
| Present only in baseline | `35`, `303`, `304`, `305` |
| Present only in current results | `378`, `379`, `380` |
| Changed question text among shared IDs | 26 |
| Fail → pass among shared IDs | `14`, `33`, `36`, `273`, `292`, `297`, `308` |
| Pass → fail among shared IDs | `195`, `197`, `259`, `262`, `263` |

These are differences between saved detail records, not explanations of why retrieval changed. The question-set size, membership, and wording changed, so the +1.32-point headline change is not a controlled comparison on identical inputs. Shared IDs alone do not imply identical question text. The report does not attribute the difference to a particular code, model, workbook, or vector-store update.

## Methodology and interpretation

- **Study plan:** 15 HTTP test cases from [study_plan_gold.json](../tests/evaluation/study_plan_gold.json). Expected values, tolerances, existence, or nonempty-list assertions are checked at the configured response paths. Passing every case does not prove all course plans or student records are correct.
- **Knowledge base:** each eligible workbook row supplies a question and expected ID. A case passes when the expected ID is included in the top three retrieved document metadata IDs. This measures retrieval, not generated-answer correctness, citation quality, or user satisfaction. Workbook questions are also used to construct KB documents; this is not an independently held-out benchmark.
- **Chatbot:** 28 cases from [chatbot_gold.json](../tests/evaluation/chatbot_gold.json). Both the selected agent and intent must match. This is routing accuracy, not end-to-end response quality.

The evaluator records per-case elapsed seconds, but the files provide no controlled runtime environment for a performance comparison. No latency conclusion is drawn. Existing PNGs are preserved without regeneration and have not been visually certified against these final scores. Use the current JSON and this table when citing results.

## Preservation

Keep the current JSON and gold cases unchanged. The `_OLD` file should accompany this report so its baseline is reviewable; it was initially an untracked local artifact. Retain `BEFORE_FINAL` and `RUN1` as local provenance backups unless a reviewer requests them. Running the evaluation script again would overwrite canonical output paths and can use external services; it is outside this handoff preparation.
