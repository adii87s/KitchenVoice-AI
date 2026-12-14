# KitchenVoice AI

**AI-assisted customer review analysis for cloud kitchens and small food businesses.**

KitchenVoice AI turns customer feedback into a practical view of what people value, which menu items need attention, and what a kitchen could test next. It also uses evidence from the uploaded reviews to draft a simple customer-facing trust page.

This project was built as a response to an internship assignment about using AI to understand restaurant reviews and turn those findings into a page that can help a new customer trust a kitchen.

> **Data honesty:** The repository's sample reviews and the 100-review Excel test workbook are synthetic test data. They are not genuine Zomato reviews or feedback from a real kitchen. Real customer findings should only be reported after analysing reviews the business is authorised to use.

## What the application does

### 1. Review upload and preparation
- Upload CSV or Excel files.
- Recognises common review-text column names such as `review`, `review_text`, `text`, `comment`, and `feedback`.
- Supports optional rating, date, source/platform, and dish/product columns.
- Removes exact duplicate review/rating pairs and reports how many were removed.
- Shows validation, cleaning, classification, and summary-preparation progress, followed by a dataset-ready status.

### 2. Customer feedback analysis
- Uses star ratings for sentiment when ratings are available, with a small word-based fallback when they are not.
- Groups comments into themes such as taste, packaging, delivery, portion size, price/value, service, and food temperature.
- Shows review examples behind the findings so a user can check the evidence.
- Keeps calculated counts and averages in Python rather than asking an LLM to invent or calculate dashboard metrics.

### 3. Menu and dish-level analysis
- Compares dishes using review volume, average rating, and positive/negative review share.
- Only labels a dish the best-supported product when it has at least three rated reviews.
- Identifies explicit positive feedback such as fresh taste, good packaging, generous portions, and well-balanced seasoning.
- Looks for recurring problems such as too salty, needs more salt, too spicy, bland seasoning, too oily, cold food, stale food, undercooking, small portions, packaging leaks, and late delivery.
- Groups repeated complaints by dish and suggests a practical improvement to investigate.
- Shows the original review excerpts behind each recommendation.

### 4. AI-assisted interpretation
- The **AI insights** section can optionally request a qualitative interpretation through the OpenAI API.
- The AI is given measured summaries and a bounded set of review examples.
- AI-generated observations are separate from computed metrics and should be checked against the original reviews.

### 5. Human judgement and corrections
- Record whether a finding is accepted, rejected, or needs more evidence.
- Correct a review's theme labels and record the reason.
- Store decisions locally in SQLite.
- Download the human review log as Markdown to explain what was accepted, corrected, or overruled.

### 6. Customer trust page
- Generate a self-contained HTML page using selected themes and excerpts from the uploaded reviews.
- Avoids invented awards, rankings, delivery guarantees, and unsupported marketing claims.
- The generated page is a draft: check each claim and obtain permission before publishing customer quotations.

## Run locally

### Windows PowerShell

```powershell
# Clone your submission repository
git clone https://github.com/aanyacs22/KitchenVoice.git
cd KitchenVoice

# Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install packages
python -m pip install --upgrade pip
pip install -r requirements.txt

# Run the application
streamlit run app.py
```

Open the local address shown by Streamlit, normally `http://localhost:8501`.

### macOS / Linux

```bash
git clone https://github.com/aanyacs22/KitchenVoice.git
cd KitchenVoice
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Optional OpenAI integration

The core review analysis works without an API key. To enable AI-generated qualitative observations in **AI insights**, set your key outside the application interface.

PowerShell (run each command separately):

```powershell
$env:OPENAI_API_KEY="your-api-key"
$env:OPENAI_MODEL="gpt-4o-mini"
streamlit run app.py
```

Never commit API keys, `.env` files, or Streamlit secrets. OpenAI API usage is billed separately from a ChatGPT subscription.

## Expected input format

At minimum, an uploaded file needs one review-text column. Ratings are optional.

| Column | Required? | Example |
|---|---|---|
| `review` | Yes | "The food was fresh and tasty." |
| `rating` | No | 5 |
| `date` | No | 2026-12-01 |
| `source` or `platform` | No | Zomato |
| `item`, `dish`, or `product` | No, but needed for dish comparison | Paneer Bowl |

Use only reviews you have permission to process. Remove customer names, phone numbers, addresses, order IDs, and other unnecessary personal information before uploading.

## Tests

```powershell
python -m pytest -q
```

A GitHub Actions workflow runs the automated tests on pushes and pull requests.

## Project structure

```text
KitchenVoice/
├── app.py
├── src/
│   ├── analysis.py
│   ├── ai_assistant.py
│   ├── landing_page.py
│   └── storage.py
├── data/
│   └── sample_reviews.csv
├── tests/
├── outputs/
├── .github/workflows/tests.yml
├── ASSIGNMENT.md
├── decisions.md
├── requirements.txt
└── README.md
```

## Known limitations

- Theme, sentiment fallback, and issue detection use simple, inspectable rules. They are not a trained food-quality model and can miss context, sarcasm, spelling variations, and Hindi/Hinglish phrasing.
- A high rating can coexist with a written complaint. Rating-led sentiment should therefore be checked against the review text.
- Frequent mentions are not automatically proof of customer preference or root cause.
- Dish rankings depend on sample size and the quality of the uploaded dish labels. Three rated reviews is only a minimum threshold, not strong statistical evidence.
- The upload progress display tracks processing after Streamlit has received the file; it is not a byte-by-byte network upload indicator.
- AI interpretations can be wrong. Verify every important claim against the supporting reviews.
- The application does not scrape Zomato or bypass platform access controls.
- The generated trust page is a draft, not a guarantee of food quality, service, or delivery performance.

## Assignment reflection

Before sending this project as a submission, add a short, truthful reflection based on the actual review dataset you analysed:

1. What did the reviews reveal that you did not expect?
2. Which AI or automated finding did you disagree with?
3. What evidence made you overrule or correct that finding?
4. What would you test or change in the kitchen next?

Do not fill these answers with results from the synthetic demo data and describe them as real customer findings. See [ASSIGNMENT.md](ASSIGNMENT.md) for the assignment context and implementation mapping.
