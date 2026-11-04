# Murshid — Smart Academic Advisor

Academic planning and university regulations, connected through one conversational interface.

Murshid is designed primarily for **Arabic-speaking university students**, with an initial focus on the College of Computing. It combines personalized study-plan services with retrieval-augmented answers to academic policy questions. The web interface includes Arabic/English language controls.

[Overview](#problem-and-objectives) · [Architecture](#architecture) · [Setup](#installation) · [Evaluation](#evaluation) · [Screenshots](#interface-screenshots) · [Team](#team)

## Problem and objectives

Students often need timely help interpreting study plans, checking prerequisites, understanding regulations, and tracking progress. Routine questions can consume advising time, while scheduled office hours limit access to support.

The graduation report and poster frame Murshid around these objectives:

- Make routine academic guidance accessible beyond scheduled advising hours.
- Connect student questions to their academic records for personalized planning support.
- Provide clear access to registration policies and graduation requirements.
- Automate repetitive advising tasks so advisors can focus on more complex cases.

These are project objectives, not measured claims of reduced workload or continuous production availability. Murshid is an academic prototype that supports advising decisions.

## Features and contributions

| Component | Contribution |
| --- | --- |
| **Study Plan Agent** | Academic snapshots, completed/remaining credits, GPA summaries and simulations, prerequisite checks, and course recommendations using structured student records. |
| **Knowledge Base Agent** | Semantic retrieval of regulation documents and context-grounded answers with source metadata. |
| **Chatbot layer** | Input validation, intent detection, parameter extraction, agent routing, and response formatting. |
| **Student interface** | A web conversation interface with language controls and Firestore-backed conversation history. |

The central contribution is the integration of rule-based academic calculations and regulation retrieval behind one student-facing conversation flow. The report describes synthetic student records for development, alongside course/program information collected from official sources.

## Architecture

<p align="center">
  <img src="docs/images/murshid-architecture.png" alt="Murshid system architecture and workflow overview" width="1000">
</p>

*Approved system architecture in Murshid's teal-and-sage interface palette.*

The system has four main layers: data collection, data processing, specialized agents, and chatbot interaction. The data layers prepare student records, study plans, and academic regulations for the Study Plan Agent and Knowledge Base Agent. The chatbot receives student questions, routes each request to the appropriate agent, and returns the response through the interface.

## Technology stack

Verified against [backend requirements](requirements.txt), [frontend dependencies](murshid-frontend/package.json), the npm lockfile, and application source.

| Layer | Technologies |
| --- | --- |
| Backend | Python, Flask 3.0.3, Flask-CORS 4.0.1, Firebase Admin SDK 6.5.0 |
| Storage | Cloud Firestore; ChromaDB 0.5.3 |
| RAG and models | LangChain 0.2.11, langchain-chroma 0.1.4, langchain-openai 0.1.20, OpenAI SDK 1.40.0 |
| Dataset processing | pandas 2.2.2, openpyxl 3.1.5 |
| Frontend | React 19, TypeScript 6, Vite 8, React Router 7, Firebase JS SDK 12, Lucide React |

Frontend major versions reflect the declared dependencies; `npm ci` uses the existing lockfile.

## Installation

Use Python 3.11 and Node.js 22.12+ (or 20.19+) with npm on PATH. The Node requirement comes from the locked Vite version. The commands below use Windows PowerShell and start at the repository root. A clean installation has not been validated during documentation preparation.

### Backend environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a private root `.env` using credentials supplied through an authorized channel:

```dotenv
OPENAI_API_KEY=<your-own-api-key>
SERVICE_ACCOUNT_PATH=serviceAccountKey.json
```

Place the authorized Firebase Admin key at that path, or point `SERVICE_ACCOUNT_PATH` to its private location. The backend initializes Firestore during import. It requires existing `students`, `courses`, and `programs` records and their academic-record subcollections. Database provisioning/export instructions are not included.

Keep the canonical regulation workbook and a complete compatible Chroma snapshot available. The local vector store differs from the tracked snapshot; follow the [distribution notes](docs/HANDOFF.md#vector-store-distribution). The workbook alone does not provision Chroma. Rebuilding is a separate operation that can change retrieval results and incur API usage.

### Frontend environment

```powershell
cd murshid-frontend
npm ci
```

Create `murshid-frontend/.env.local` with privately supplied Firebase web configuration:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:5000
VITE_FIREBASE_API_KEY=<firebase-web-config>
VITE_FIREBASE_AUTH_DOMAIN=<firebase-web-config>
VITE_FIREBASE_PROJECT_ID=<firebase-web-config>
VITE_FIREBASE_STORAGE_BUCKET=<firebase-web-config>
VITE_FIREBASE_MESSAGING_SENDER_ID=<firebase-web-config>
VITE_FIREBASE_APP_ID=<firebase-web-config>
```

The variable names match [api.ts](murshid-frontend/src/config/api.ts) and [firebase.ts](murshid-frontend/src/config/firebase.ts). Vite exposes `VITE_*` values in the browser. Keep OpenAI secrets and Admin credentials exclusively on the backend. The existing `src/config/.env.production` location is not a standard Vite project-root environment-file path.

## Run locally

In a terminal at the repository root, activate the Python environment and start Flask:

```powershell
.\.venv\Scripts\Activate.ps1
python app.py
```

The backend runs at `http://127.0.0.1:5000`. The existing entry point enables debug mode and binds to all interfaces, so use it in a trusted development environment.

If your network requires a private CA, follow the [backend certificate configuration](docs/HANDOFF.md#backend-certificate-configuration) for gRPC/HTTPS trust and a controlled launch without the reloader.

In a second terminal at the repository root:

```powershell
cd murshid-frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. Enter an approved demonstration student record and display name through the existing access form. The current Firestore lookup and browser session are a prototype access flow; production use requires a separate authentication, authorization, and Firestore-rules review.

## Evaluation

The latest verified [saved results](tests/evaluation_results/evaluation_results.json) are authoritative, including where older report/poster figures differ.

| Component | Metric | Verified result |
| --- | --- | --- |
| Study Plan Agent | Functional accuracy | **100% (15/15)** |
| Knowledge Base Agent | Top-3 retrieval accuracy | **97.87% (368/376)** |
| Chatbot Layer | Intent routing accuracy | **96.43% (27/28)** |

[The evaluation script](tests/evaluate_agents.py) checks study-plan responses against [gold cases](tests/evaluation/study_plan_gold.json), tests whether each workbook question's expected ID appears among the top three retrieval results, and requires both the agent and intent to match [routing gold cases](tests/evaluation/chatbot_gold.json).

These scores describe the saved test sets. Retrieval accuracy does not measure generated-answer quality, and the workbook queries are not an independent held-out benchmark. The [baseline comparison](docs/EVALUATION_COMPARISON.md) documents changes in test-set membership and wording.

The saved JSON, plots, and gold files remain unchanged. Evaluation was not rerun because the script overwrites canonical outputs and can call external services. Matplotlib, imported by the evaluator, is absent from `requirements.txt`; evaluation dependency setup needs separate review.

## Interface screenshots

The following are original application interface images extracted from the graduation report, Figures 4-8 to 4-10. They retain the Arabic interface used by the project's primary audience. Captions and descriptions are in English; opaque privacy redactions remove identifier examples and profile information. No interface content was generated or translated.

### Landing page

![Murshid landing page introducing academic planning and regulation support](docs/screenshots/landing.jpg)

### Student login

![Murshid student login page with identifier examples redacted](docs/screenshots/login.png)

### Chat interface

![Murshid chat interface showing regulation guidance with profile information redacted](docs/screenshots/chat.png)

See [source figures and privacy treatment](docs/screenshots/README.md) for provenance. These figures document the report's interface; they are not screenshots from a newly launched session.

## Project structure

```text
app.py                       Flask entry point
chatbot/                     Validation, intents, routing, execution, formatting
firebase/                    Firebase Admin initialization
repositories/                Firestore record access
routes/                      HTTP endpoints
services/                    Academic calculations and RAG services
utils/                       Grading, normalization, course graph helpers
knowledge_base/data/         Canonical regulation workbook
knowledge_base/prompts/      Grounded answer prompt
knowledge_base/vector_store/ Preserved Chroma snapshot
murshid-frontend/            React/TypeScript/Vite interface
tests/evaluation/            Evaluation gold cases
tests/evaluation_results/    Saved JSON results and plots
docs/                        Evaluation comparison and handoff notes
```

## Team

| # | Team member |
| --- | --- |
| 1 | Jood Mohammed Algarni |
| 2 | Mawaddah Saleem Aloufi |
| 3 | Ruyuf Faisal Almjnooni |
| 4 | Jori Mohammad Bajahnon |

| Role | Name |
| --- | --- |
| Project Supervisor | Dr. Tahani Alqurashi |

## Academic sources and handoff

The problem statement, objectives, and contributions draw on the official graduation report, Chapter 1, Sections 1.3–1.4, and the official poster's Introduction and Aims. Implementation details follow the repository source; evaluation figures follow the latest saved JSON. The report's interface figures are documented in the screenshot provenance notes.

The original report and poster remain local under the ignored `references/` directory and are not repository deliverables. The report contains an intellectual-property declaration; the project owner authorized inclusion of the privacy-reviewed interface extracts only. Review [the handoff notes](docs/HANDOFF.md) for credential exposure in Git history, local backups, and vector-store distribution. Removing current credentials does not erase historical exposure. No commit or push is part of this documentation update.
