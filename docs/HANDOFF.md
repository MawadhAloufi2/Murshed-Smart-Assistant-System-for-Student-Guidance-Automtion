# Academic handoff review

Prepared 2026-11-04 for Dr. Tahani Alqurashi. Repository: **Murshid — Smart Academic Advisor**.

## Starting state

- Branch: `main`, one commit ahead of `origin/main` at the initial audit.
- HEAD: `eea03465a619ebbf823e65880ac82673f191600c` — `Update Murshid evaluation results and clean up code`.
- No staged changes existed at the initial audit.
- `venv/` contained 26,021 tracked files; 34 additional tracked files were inside project `__pycache__/` directories outside `venv/`.
- Existing local changes included bytecode changes and a modified Chroma SQLite database. Four files from the old tracked vector segment were already missing locally. A different vector segment directory was untracked.
- Untracked files included workbook and evaluation backups. These were not created or deleted by the handoff work.

## Prepared changes

- Replace the landing README with English-only architecture, setup, features, final results, official team attribution, and report-derived interface screenshots. Explain its primary Arabic-speaking audience in English.
- Extend `.gitignore` for environments, caches, local configuration, secrets, temporary files, build output, and named experimental backups. Preserve the canonical evaluation JSON/PNGs, gold files, and baseline comparison artifact.
- Remove 26,021 `venv/` files and 34 other cached bytecode files from the Git index only. Existing local copies remain available.
- Remove `murshid-frontend/.env` and `murshid-frontend/src/config/.env.production` from the index only; keep their local copies. Their contents were not opened.
- Add the [evaluation comparison](EVALUATION_COMPARISON.md), [screenshot provenance notes](screenshots/README.md), and this review document. Exclude the local report/poster source directory through `/references/` in `.gitignore`.

The approved publication index includes the cleanup removals, README and ignore rules, handoff/evaluation documentation, architecture image, three interface screenshots, baseline comparison JSON, and the coherent current Chroma snapshot. Local application code, gold cases, scores, evaluation plots, original vector-store files, and the private backup are unchanged. No new repository, branch, commit, push, remote change, or history rewrite is performed.

## Security review

Filename-only history inspection found `.env`, `serviceAccountKey.json`, `murshid-frontend/.env`, and `murshid-frontend/src/config/.env.production` in existing Git history. Root credentials are absent from the current index, while both frontend environment files required index removal. Secret values were not read, printed, or copied into documentation.

Historical versions of these paths remain accessible through Git objects. Treat potentially exposed Admin/OpenAI credentials as compromised until the owner checks and rotates/revokes them through the issuing services. Firebase web configuration is normally shipped to browsers, but its presence does not establish safe Firestore rules or eliminate the need to inspect historical file contents privately. The audit does not classify individual values or certify the entire history as secret-free. Backend startup used the existing credential configuration through the Firebase SDK; credential values were not displayed or copied into documentation.

Index removal and `.gitignore` do not erase old commits. History cleanup would require a separately approved, coordinated operation; none is attempted here. Review authentication and authorization: the current frontend uses a Firestore student lookup and browser session rather than verified production sign-in, and backend debug mode is enabled. These behaviors were documented, not changed.

## Vector-store distribution

Read-only SQLite inspection returned `ok` from integrity checks. The local database contains one collection (`murshid_kb`), 376 embedding rows, and two segment records. Its vector segment is `a53ec454-e908-46c3-8037-1efafd82db2b`, matching the existing local binary directory. All canonical workbook IDs, document texts, and metadata match. The complete saved vectors remain in SQLite's replay queue; do not remove or truncate it. The absent `index_metadata.pickle` and empty allocated HNSW data files do not imply lost embeddings: recovery from the replay queue was verified on a separate disposable copy.

HEAD contains the older `9b03afaf-40b3-42fd-bef8-36b9e3f1c748` segment and SQLite snapshot. The approved publication index replaces that old segment with the complete current `a53ec454-e908-46c3-8037-1efafd82db2b` directory and current SQLite file. Staging changes only the Git index: it does not alter the local original or private backup. The old segment files were already absent locally before handoff preparation; no local files were deleted to prepare this index update.

**Preservation completed:** a private directory backup of all five files (11,453,156 bytes) was created outside the Git repository after stopping only confirmed Murshid backend processes. SHA-256 hashes match every original file. Original files were guarded against writes during copying and recovery. A separate disposable copy opened successfully under Python 3.11.9, Chroma 0.5.3, chroma-hnswlib 0.7.3, and NumPy 1.26.4. All 376 metadata IDs, documents, metadata values, and saved vectors matched; a local nearest-neighbor smoke test using a saved vector passed. New-embedding calls and network attempts were both zero. The original store and private backup remained unchanged. Backup paths and private logs are supplied separately in the handoff chat, not added to the repository.

**Approved publication candidate:** retain the verified backup privately and publish the complete current five-file snapshot only after the final staged-file review and publication approval. Confirm distribution rights for the regulation content. Do not mix old companion files with the current SQLite database or distribute only the binaries. This recovery test does not rerun or independently establish the saved 97.87% retrieval evaluation.

Both snapshots contain a legacy Chroma schema declaration referencing `collection` instead of `collections`, producing two foreign-key warnings. This matches the installed migration; explicit checks found no orphaned collection references. It was not modified. The configured embedding model is `text-embedding-3-small`; stored dimensions are 1536, but the database does not record model provenance independently.

The complete current store is now staged as a unit. Its staged file hashes must match the verified backup, and its staged database must match the staged canonical workbook's 376 IDs, documents, and metadata. A future commit from this reviewed index would include the current snapshot; until then, HEAD still contains the older one. Do not run the backend against the original store between this verification and publication without checking whether it changed and requires a new review.

## Backup recommendations

| Artifact | Recommendation |
| --- | --- |
| `tests/evaluation_results/evaluation_results.json` and canonical PNGs | Preserve as the final saved evidence; JSON is authoritative. |
| `tests/evaluation_results/evaluation_results_OLD.json` | Include explicitly with the comparison report after review. It was initially untracked. |
| `tests/evaluation_results/evaluation_results_BEFORE_FINAL.json` | Keep locally as provenance; ignored. |
| `tests/evaluation_results/evaluation_results_RUN1.json` | Keep locally as an experimental run; ignored. |
| `knowledge_base/data/knowledge_base_dataset_ready_OLD.xlsx` | Keep locally as provenance; ignored. |
| `knowledge_base/data/knowledge_base_dataset_ready_CORRECTED.xlsx` | Keep locally as an alternate candidate; ignored. Do not replace the canonical workbook without a separate review. |
| `gitignore.txt` | Existing tracked legacy file; retain for now. `.gitignore` is the operative Git configuration. |
| `Study Plan Data.xlsx` | Keep tracked and publish. The owner confirms this is the Study Plan dataset and contains no sensitive student information. |
| `Murshid Demo.MP4` | Keep tracked and publish. The owner confirms this is the approved project demonstration video. |

Nothing in this table authorizes deleting local files. Final evaluation artifacts and the canonical workbook remain unchanged.

## Documentation and QA coverage

The README setup matches `app.py`, backend requirements, frontend scripts/lockfile, API configuration, Firebase configuration consumers, and KB services. The evaluator was read to document methodology, not imported or executed. Saved summary counts were checked against `passed` detail records. An integrity snapshot covers application source, frontend source/manifests, tests/results, KB data, and vector-store bytes; credential files are excluded.

Preservation checks confirm identical hashes for all 88 protected files, unchanged HEAD/branch/remotes, and preservation of all existing local files targeted by index cleanup. The publication index retains the 26,057 approved cleanup deletions (26,021 environment files, 34 project caches, and two frontend environment files), in addition to the separately approved documentation/media and coherent Chroma update. Current credential paths are untracked and all four local configuration/credential files still exist. Markdown file links and heading anchors resolve, official team names match the supplied spelling/order, and staged Git whitespace checks pass. Git reports the repository's existing LF-to-CRLF conversion policy for the edited root text files.

The environment was not reinstalled, so a clean installation remains unverified. Existing-runtime backend and Chroma recovery checks passed as recorded below. The evaluator imports Matplotlib, which is missing from backend requirements. Node must satisfy the locked Vite requirement `^20.19.0 || >=22.12.0`. Firestore provisioning/export instructions are not supplied by the project. Saved plots were not visually validated against the final JSON and were not regenerated.

On 2026-11-04, the owner supplied official report/poster reference paths and authorized the three report-derived interface figures. The README uses original landing, login, and chat images extracted from the report; opaque raster redactions remove identifier examples and profile information. See [provenance and privacy treatment](screenshots/README.md). The report's IP declaration was flagged before adding assets; confirm institutional requirements before public release. The source report/poster stay local and ignored. Screenshot extraction required no frontend launch, database access, or fresh interface capture. The architecture PNG now uses the owner's separately supplied approved teal-and-sage image, copied without alteration and centered in the README.

## Backend smoke-test results

The original Flask debug/reloader process tree left surviving processes holding an inherited listening socket after an earlier parent shutdown. Only the confirmed project `app.py` process pair was stopped; unrelated Python processes were not terminated. The test runner served the existing Flask app on loopback port 5000 with reloading disabled and shut it down afterward. Port 5000 was free at completion.

| Existing endpoint / check | Final result |
| --- | --- |
| `GET /` and `GET /api/health` | PASS, HTTP 200 |
| `GET /api/knowledge-base/health` | PASS, HTTP 200 |
| `GET /api/knowledge-base/info` | PASS, HTTP 200; 376 workbook rows |
| `POST /api/knowledge-base/retrieve` with empty query | PASS, expected HTTP 400 |
| `POST /api/knowledge-base/ask` with empty query | PASS, expected HTTP 400 |
| `POST /api/chat/message` with invalid input | PASS; input guard response |
| `POST /api/chat/test/intent` and `/api/chat/test/extract` | PASS, HTTP 200 |
| `GET /api/test/student/<demo>` | PASS, read-only Firestore access |
| `GET /api/test/program/<demo-program>` | PASS, read-only Firestore access |
| `GET /api/test/course/<demo-course>` | PASS, read-only Firestore access |
| `GET /api/student-plan/<demo>/gpa` | PASS, expected response structure |

All 13 final smoke checks passed. Two initial Firestore checks timed out because gRPC reported `CERTIFICATE_VERIFY_FAILED`; they passed after the process-local trusted-CA configuration below. The tests did not write Firestore data, load or modify the original Chroma store, call external AI APIs, rerun evaluation, or write saved evaluation outputs. Successful AI-generated responses were intentionally outside scope.

### Backend certificate configuration

On this machine/network, the default gRPC trust bundle did not trust the presented certificate chain. A temporary private bundle combining the existing Windows-trusted public roots with certifi resolved the issue without disabling TLS verification or changing system trust. The retry configuration applied only to the test child process. Future backend launches on the same network need an approved CA bundle configured for both gRPC and HTTPS requests.

```powershell
# Use a privately managed, approved CA bundle for your environment.
$env:GRPC_DEFAULT_SSL_ROOTS_FILE_PATH = 'C:\private\trusted-ca-bundle.pem'
$env:REQUESTS_CA_BUNDLE = $env:GRPC_DEFAULT_SSL_ROOTS_FILE_PATH
$env:SSL_CERT_FILE = $env:GRPC_DEFAULT_SSL_ROOTS_FILE_PATH

# From the repository root, with the existing Python environment active:
python -B -c "from app import app; app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)"
```

The bundle is local configuration and must remain outside Git. Do not disable certificate verification or turn this environment-specific configuration into an application-code change.

## Remaining manual review

1. Review the prepared diff and index removals; confirm all private configuration remains local.
2. Rotate potentially exposed credentials and verify Firebase rules through the owning accounts.
3. Review the already-staged complete 376-record Chroma snapshot; retain the verified private backup outside Git.
4. Validate a clean dependency installation separately; preserve the documented private CA setup where needed. Review the report-derived interface images and confirm institutional publication requirements.
5. The owner explicitly approved retaining and publishing `Study Plan Data.xlsx` and `Murshid Demo.MP4`; neither is removed from the index or added to `.gitignore`. This resolves the asset-publication decision raised during the staged-file review.
6. Approve the documentation/index-cleanup commit only after the staged diff is reviewed. Commit and push are not authorized by this preparation.

## Proposed Git commands

Run from the existing repository root. Approved files and index-only removals are already staged; avoid blanket staging. Private backups, report/poster sources, credentials, and disposable test files are excluded.

```powershell
git status --short --branch
git diff --cached --stat
git diff --cached --name-status -- .gitignore README.md docs knowledge_base/vector_store tests/evaluation_results/evaluation_results_OLD.json
git diff --cached --check
git status --short --branch

# Stop here for review. No commit or push is authorized.
```

No commit or push is authorized. The destination remains the existing `origin/main`; confirm live upstream state before an eventual push.
