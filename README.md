# RecipeRecommender

[![Recipe search](https://github.com/22muppasa/RecipeRecommender/actions/workflows/search.yml/badge.svg)](https://github.com/22muppasa/RecipeRecommender/actions/workflows/search.yml)

**Ingredient search with progressive dataset indexing.**

RecipeRecommender is a full-stack recipe discovery application that answers a practical question: what can I cook with the ingredients I already have? It combines a streaming dataset loader, an in-memory inverted index and a lightweight ranking algorithm behind a Flask API and React interface.

`Python` · `Flask` · `Information Retrieval` · `React` · `TypeScript`

![Salmon search in the running React and Flask app](recipe-search.jpg)

The screenshot uses the bundled CSV after indexing 5,749 recipes. Search for **salmon** to reproduce the result. Some recipes lack usable image URLs and display a fallback photograph.

## What it does

- Enter ingredients to retrieve and rank matching recipes.
- Browse a random sample or filter recipes by category.
- View recipe instructions, quantities, images where provided, and other available metadata.
- Start searching after an initial dataset batch loads while the remaining rows are ingested in the background.

## How long does a search take?

[Run the benchmark](backend/benchmark_search.py) with `python benchmark_search.py` from `backend`. An earlier local run before the tie-break update indexed 5,749 recipes synchronously, warmed up with ten ingredient queries, then timed 200 calls. The median was **1.839 ms** and p95 was **5.505 ms**. Each query returned one to six results. These are in-process timings on a small repeated workload. They exclude CSV loading, HTTP and rendering, and do not measure relevance.

The updated engine tokenizes each query ingredient once. In a second local run with the same 5,749 recipes and 200 warm searches, median latency was **0.495 ms** and p95 was **1.413 ms**. These are separate observations on a development machine. They are not a controlled speedup estimate.

## Check the ranking locally

Run these commands from the repository root with Python 3.11. The CSV path uses only the standard library. No model download, API keys or server are required.

```sh
cd backend
python -m unittest -v test_search
python benchmark_search.py
```

[Six fixture tests](backend/test_search.py) cover empty queries, equal scores, weighted matches, missing quantities, duplicate IDs, malformed rows and result limits. A query for “basil tomato” gives each word half a point. A recipe containing both gets one point, and equally scored recipes keep their input order. The [CI workflow](.github/workflows/search.yml) checks these rules and runs the bundled CSV benchmark on each push and pull request. Timings vary by runner and are informational.

## Local configuration

The development server listens on loopback with the debugger off. Set `FLASK_SECRET_KEY` in the environment for a stable signing key across restarts or workers. Without it, each process generates an ephemeral key. Set `FLASK_HOST` only if a container needs another bind address. Use the local demo with sample data, since the user routes have no authentication.

## Architecture

```mermaid
flowchart LR
    HF["Hugging Face dataset"] --> PARSE["Stream + parse rows"]
    PARSE --> LOAD["Initial batch + background loader"]
    LOAD --> IDX["In-memory recipe store + inverted index"]
    UI["React / TypeScript"] --> API["Flask REST API"]
    API --> RANK["Weighted token matching"]
    IDX --> RANK
    RANK --> API
    API --> UI
```

| Layer | Details |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS and shadcn/ui |
| API | Flask blueprints for search, browse, recipe lookup, categories and health |
| Data ingestion | Hugging Face streaming dataset; engine also supports local CSV input |
| Search | Ingredient tokenizer, stop-word filtering, inverted token index, weighted overlap |
| Persistence | Recipe data lives in memory; the Flask user model uses SQLite separately |

### 1. Load progressively

The engine processes an initial batch of up to **1,500 accepted recipes**, then starts a background thread to continue ingestion. It tracks seen recipe IDs while re-reading the source to avoid adding duplicates. The intent is to make search usable before the full dataset has loaded; startup and full-load timing are not yet benchmarked.

### 2. Normalize inconsistent input

The dataset contains list-style ingredient, quantity and instruction fields. The parser preserves placeholder entries during quantity/ingredient alignment and pads the shorter list rather than immediately discarding unmatched entries. Unusable rows lacking ingredients or instructions are skipped.

### 3. Retrieve candidates and rank

For each non-noise token from a query ingredient, the engine retrieves candidate recipe indices from an inverted index. It assigns a contribution of `1 / token_count` for each matching token, accumulates the contributions by candidate recipe and returns the highest-scoring results.

The returned `similarityScore` is capped at 1.0. The active implementation is **heuristic ingredient overlap**, not TF-IDF, cosine similarity, an embedding model or a calibrated probability. A dedicated ranking evaluation is needed to quantify recommendation relevance.

[Search and ingestion implementation](backend/src/simple_recipe_engine.py) · [REST routes](backend/src/routes/recipes_lightweight.py) · [Frontend integration](frontend/src/components/RecipeGridWithBackend.tsx)

## Local development

The checked-in requirements use modern Python packages; Python 3.11+ is a reasonable starting point, and Node.js/npm is required for the frontend. Set RECIPE_SOURCE to an existing local CSV path, or leave it unset for the default Hugging Face stream.

The frontend uses same-origin API requests. Build it and let Flask serve both frontend and API on port 5002 rather than assuming a separate Vite development server proxies requests.

From the repository root, on a POSIX shell:

```bash
git clone https://github.com/22muppasa/RecipeRecommender.git
cd RecipeRecommender

cd frontend
npm install
npm run build
mkdir -p ../backend/src/static
cp -R dist/. ../backend/src/static/

cd ../backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p src/database
RECIPE_SOURCE="$PWD/src/data/recipes_deploy_10k.csv" python -m flask --app src.main run --host 127.0.0.1 --port 5002
```

On Windows, use PowerShell activation `.\.venv\Scripts\Activate.ps1` and equivalent file-copy/directory commands.

Open `http://localhost:5002`. A clean install and deployed live demo have not been revalidated; these commands are based on source configuration, not a claimed test run.

## API

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/recipes/search` | Rank recipes by a list of ingredient strings |
| GET | `/api/recipes/random?count=6` | Random sample, capped at 50 |
| GET | `/api/recipes/by-category/<category>` | Recipes in a category |
| GET | `/api/recipes/categories` | List available categories |
| GET | `/api/recipes/<recipe_id>` | Recipe detail lookup |
| GET | `/api/health` | Current loading/indexing indicators |

### Try the API

```bash
curl http://localhost:5002/api/health

curl -X POST http://localhost:5002/api/recipes/search \
  -H "Content-Type: application/json" \
  -d '{"ingredients":["chicken","rice","onion"],"top_n":3}'
```

The health response includes recipe count, category count, dataset-loaded and search-ready indicators; it currently does not expose a definitive full-ingestion progress signal.

## Repository map

```text
backend/
  src/main.py                       Flask app and static frontend
  src/routes/recipes_lightweight.py Search and browse endpoints
  src/simple_recipe_engine.py       Streaming ingestion and ranking
  src/models/                       User model
  requirements.txt                  Python dependencies
frontend/
  src/components/                   Search, recipe grid and details
  src/pages/                        Application pages
  package.json                      Build and lint scripts
```

## Engineering roadmap

The local benchmark characterizes one CSV and query list. Production latency, uptime and ranking quality remain unmeasured.

- **Correctness** — Extend the fixture checks to compare streaming ingestion with the synchronous index.
- **Reliability** — synchronize background updates with readers, expose load progress and use readiness checks tied to successful indexing.
- **Ranking evaluation** — create labeled queries and compare weighted overlap with a simple TF-IDF or BM25 baseline using Precision@K and nDCG@K.
- **Performance** — Measure memory, cold startup and end-to-end HTTP latency separately from warm search.
- **Deployment** — restrict CORS, require stable signing configuration and use a production WSGI server. The current development server should not be exposed publicly.

## Dataset and attribution

The configured dataset identifier is `untitledwebsite123/food-recipes` on Hugging Face. Dataset and image rights, availability and completeness should be verified before redistributing content or running a public service. The project implements retrieval and presentation over existing recipe data; it does not claim to author those recipes or train a recommendation model.
