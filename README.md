# KitchenVoice AI

**Turn customer reviews into better decisions and clearer customer trust.**

KitchenVoice AI is an evidence-first review intelligence prototype for a cloud kitchen or small food business. Upload a CSV/Excel file, watch the post-upload processing stages, compare menu items, identify repeated food-quality issues (including salt and seasoning feedback), inspect review evidence, chat with an OpenAI-powered assistant, record human corrections, and generate a one-page customer-facing HTML page.

> **Important demo-data note:** `data/sample_reviews.csv` contains fictional sample reviews created only to demonstrate the workflow. They are not Zomato reviews and must never be presented as real customer feedback. Replace them with reviews you have permission to use before making business claims.

## What it does

- Accepts CSV and Excel uploads with a review-text column (`review`, `review_text`, `text`, `comment`, or `feedback`).
- Normalizes optional rating, date, source/platform, and dish columns.
- Removes exact duplicate review/rating pairs and reports the number removed.
- Applies transparent rating-assisted sentiment labels and inspectable keyword-based theme tags.\n- Uses explicit keyword rules for specific complaint types. These are review-triage signals—not a trained food-quality model—and require human inspection.
- Calculates counts, rating averages, and sentiment/theme breakdowns in Python. A review can belong to multiple themes.
- Produces evidence-linked findings with excerpts from the input dataset.\n- Compares dishes using review count, average rating and sentiment share; it withholds a 'best dish' call until there are at least three rated reviews.\n- Detects specific repeated complaints such as too salty, needs more salt, too spicy, bland seasoning, oily, cold, stale, small portion, packaging leaks and late delivery.\n- Creates dish-specific improvement suggestions and shows the original review excerpts behind each suggestion.\n- Shows validation/cleaning/analysis progress after the file has reached the app, followed by an explicit READY status.
- Offers an OpenAI-powered chat tab for natural-language questions about the uploaded reviews. Numeric metrics remain calculated locally; the AI is given aggregated results and a bounded set of review evidence, and is instructed to say when the data is insufficient.\n- Optionally asks an LLM for qualitative observations. Numeric metrics remain calculated locally; AI output is labelled as an interpretation to be checked.
- Stores accept/reject/needs-more-evidence decisions and review-level corrections in a local SQLite database.
- Generates a self-contained HTML customer trust page using selected themes and review excerpts from the uploaded dataset.

## Run locally (Windows PowerShell)

```powershell
# 1. Clone the repository
git clone https://github.com/adii87s/KitchenVoice-AI.git
cd KitchenVoice-AI

# 2. Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Start the app
streamlit run app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`).

### macOS / Linux

```bash
git clone https://github.com/adii87s/KitchenVoice-AI.git
cd KitchenVoice-AI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Optional AI integration

The app works without an API key using transparent local analysis. To enable **Ask KitchenVoice** and AI observations, either paste your OpenAI API key into the password field in the left sidebar while the app is running, or set an environment variable before launch.

PowerShell:

```powershell
$env:OPENAI_API_KEY="your-api-key"
$env:OPENAI_MODEL="gpt-4o-mini"
streamlit run app.py
```

Do not commit API keys, `.env` files, or Streamlit secrets to GitHub. The sidebar key is kept only in the current Streamlit session and is not written to the project or SQLite database. OpenAI API usage is billed separately from a ChatGPT subscription. The deterministic local analysis still works when the key is absent.

## Expected input format

A CSV or Excel file should have at least one review-text column. `rating` is optional. Other optional columns are `date`, `source`/`platform`, and `item`/`dish`.

| review | rating | date | source | item |
|---|---:|---|---|---|
| The food was fresh and tasty. | 5 | 2026-12-01 | Example source | Meal bowl |
| The delivery was late. | 2 | 2026-12-02 | Example source | Biryani |

Ratings outside 1–5 are treated as missing. If ratings are unavailable, sentiment falls back to a small visible word lexicon; this fallback is intentionally simple and should be reviewed for the language and writing style in the dataset.

## Project layout

```text
KitchenVoice-AI/
├── app.py
├── src/
│   ├── analysis.py
│   ├── ai_assistant.py
│   ├── landing_page.py
│   └── storage.py
├── data/
│   └── sample_reviews.csv
├── outputs/
├── tests/
│   ├── test_analysis.py
│   └── test_storage.py
├── .github/workflows/tests.yml
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Tests

```powershell
pytest -q
```

## Data, privacy, and limitations

- Do not upload personal or sensitive customer information unless you have a lawful basis and permission to process it. Remove names, phone numbers, addresses, and order identifiers first.
- The application does not scrape Zomato or bypass platform access controls. Supply an export or dataset you are authorised to use.
- Theme and issue classification is keyword-based, not a validated ML classifier. It may miss spelling variations, sarcasm, Hindi/Hinglish phrasing or context. Inspect false positives and missed issues before relying on it.\n- Streamlit handles the browser-to-app file transfer. KitchenVoice displays progress for validation, cleaning, classification and summary preparation after the file has arrived; this is not a byte-by-byte network upload meter.\n- Dish rankings are evidence summaries, not proof of overall quality. The current minimum is three rated reviews per dish; larger samples are better.
- Ratings influence sentiment when present. A 4–5 rating is labelled positive even if the text contains a complaint; inspect rating/text disagreements.
- The optional LLM sees a bounded set of review excerpts and may still make mistakes. Verify every interpretation against the underlying reviews.
- Testimonials in the generated page are excerpts from input records. Confirm publication permission and platform terms before publishing them.
- The generated trust page is a draft, not an endorsement or a guarantee of food quality, delivery time, or customer satisfaction.

## Human judgement log

Use **Human decisions** in the app to accept, reject, or flag findings for more evidence, and correct individual theme labels. Download the resulting Markdown decision log as `decisions.md` to share what you overruled and why.

## Roadmap

- Language-aware theme and sentiment analysis for Hindi/Hinglish reviews.
- Confidence calibration and a review sampling workflow for manual QA.
- Per-dish and time-period comparisons when the dataset has enough rows.
- Exportable source-to-claim evidence map for the landing page.
