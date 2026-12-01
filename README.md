# FindIt AI

FindIt AI is a lost & found matcher. An owner describes a lost item in text, finders upload photos of found items, and the system ranks the found items by similarity using CLIP embeddings plus attribute-based scoring. Everything runs on CPU; no training is required. Matches are suggestions only — an admin decides when an item is claimed.

## Stack

Python 3.11+, PyTorch (CPU), open_clip (ViT-B-32-quickgelu, pretrained `openai`), FastAPI, Streamlit, SQLite + NumPy.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

Start the API:

```powershell
python -m uvicorn app.main:app --port 8000
```

Start the UI (in a second terminal, with the API running):

```powershell
python -m streamlit run ui/streamlit_app.py
```

## Tests

```powershell
python -m pytest -q
```

## Evaluation

```powershell
python -m eval.evaluate
```

The test set lives in `eval/testset/`: `images/` holds the found-item images, `queries.csv` has columns `query`, `correct_image`, and `absent_queries.csv` holds queries with no correct image.

## Project layout

```
app/     config, embedding, vocab, preprocess, matching, db, main
ui/      streamlit_app.py, style.css
eval/    evaluate.py, testset/
tests/   pytest suite
data/    images + db (git-ignored)
```

## Results

From `eval/results.csv`:

| alpha | Recall@1 | Recall@3 | Recall@5 | MRR | Latency (ms) |
|-------|----------|----------|----------|-----|--------------|
| 1.0   | 0.767    | 1.000    | 1.000    | 0.878 | 69.2 |
| 0.7   | 0.767    | 1.000    | 1.000    | 0.883 | 68.8 |

`alpha = 1.0` is the CLIP-only baseline; `alpha = 0.7` blends in attribute similarity.

## Known limitations

- Look-alike items (same colour/type/brand) can rank highly even when they are not the owner's item.
- The evaluation test set is small, so the reported metrics are indicative rather than conclusive.
- There is no authentication: the API and admin view are open to anyone who can reach them.
