<div align="center">

# FindIt AI

**Describe what you lost. AI finds the closest match.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![OpenCLIP](https://img.shields.io/badge/OpenCLIP-ViT--B--32-6C47FF)](https://github.com/mlfoundations/open_clip)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/tests-49%20passing-brightgreen)](#tests)

</div>

## Overview

Lost items on campus usually end up in chat groups or a lost-property office, and owners can only scroll and hope. FindIt AI is a lost-and-found board that matches by meaning. Finders post a photo and say where they found it. Owners type what they lost in their own words, like "black backpack with a metal logo". The system uses OpenAI's CLIP model to compare the words with every photo and shows the closest matches first, with a confidence score. It runs on an ordinary CPU with no training, and a person confirms every handover. In our 30-photo test, the correct item ranked first for 76.7% of queries and in the top three for every query.

| | |
|---|---|
| **Problem** | Lost items get buried in chat groups and lost-property desks. |
| **Solution** | A lost-and-found board that matches photos and plain-language descriptions by meaning. |
| **Who it is for** | Students and campus staff. |
| **Result** | Correct item ranked #1 for 76.7% of queries and top-3 for 100%. |

## Why it's different

- **Search in plain words** — describe the item the way you would tell a friend.
- **No training, CPU only** — pretrained CLIP embeddings, uploaded photos encoded once.
- **A person confirms every handover** — matching only suggests; an admin marks items claimed.

## How it works

```mermaid
flowchart LR
    T["Owner's text"] --> C["Clean & expand"]
    C --> TE["CLIP text embedding"]
    TE --> S["Hybrid score<br/>with attribute prompts"]
    P["Finder's photo"] --> IE["CLIP image embedding"]
    IE --> DB[("SQLite")]
    DB --> S
    S --> R["Ranked matches<br/>with confidence"]
```

## Features

- 🤖 AI matching with CLIP text and image embeddings
- 🏷️ Rule-based attribute score from colour, type and brand prompts
- 🔐 Sign up and sign in with user and admin roles
- 📸 Found-item form with photo upload and location
- 🛠️ Admin page to mark items claimed
- 📊 Live numbers on the home page
- 📖 About, FAQ and Contact pages

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Deep learning | PyTorch (CPU), open_clip `ViT-B-32-quickgelu` (`openai`) |
| API | FastAPI |
| UI | Streamlit (styled with CSS) |
| Storage | SQLite (`sqlite3`) + NumPy |
| Auth | Python stdlib: PBKDF2-HMAC-SHA256, hashed session tokens |

## Quick start

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Set the seeded admin account (never commit these values)
$env:FINDIT_ADMIN_USER = "your-admin-username"
$env:FINDIT_ADMIN_PASSWORD = "your-admin-password"

# Terminal 1: API
python -m uvicorn app.main:app --port 8000

# Terminal 2: UI
python -m streamlit run ui/streamlit_app.py
```

## Results

From `eval/results.csv` (30-photo test set):

| alpha | Recall@1 | Recall@3 | Recall@5 | MRR | Latency (ms) |
|-------|----------|----------|----------|-----|--------------|
| 1.0   | 0.767    | 1.000    | 1.000    | 0.878 | 69.2 |
| 0.7   | 0.767    | 1.000    | 1.000    | 0.883 | 68.8 |

`alpha = 1.0` is the CLIP-only baseline; `alpha = 0.7` blends in attribute similarity. The hybrid score gave no significant gain over CLIP alone — the remaining misses were look-alike items.

## Project layout

```
app/      config, embedding, vocab, preprocess, matching, db, auth, main
ui/       streamlit_app.py, components.py, pages.py, style.css
eval/     evaluate.py, results.csv, testset/
tests/    pytest suite
data/     images + database (git-ignored)
```

## Tests

```powershell
python -m pytest -q
```

## Limitations

- Passwords are hashed and sessions expire, but the demo runs over plain HTTP on localhost, has no email verification or password reset, and the login is kept in memory.
- The evaluation test set is small, so the reported metrics are indicative rather than conclusive.

## Author

**Harsh Mishra**

- GitHub: [ha3sh](https://github.com/ha3sh)
- LinkedIn: [harsh-mishra-185b9227b](https://www.linkedin.com/in/harsh-mishra-185b9227b)
