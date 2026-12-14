# Internship Assignment Reference

## Assignment context

This project was created in response to an internship exercise from Prateek at ColoredCow.

The brief asks the applicant to use their experience of running a cloud kitchen and seeing the Zomato side of the business to build a small AI-assisted tool that:

1. Reads customer reviews from the kitchen.
2. Finds what customers actually valued.
3. Uses those findings to write a one-page page that helps a new customer trust the kitchen.
4. Is shared as working-in-progress work, along with a short note explaining an unexpected finding and where the applicant disagreed with or overruled the AI.

The assignment is intentionally practical. It is about understanding a business, interpreting customer feedback, using AI thoughtfully, and turning evidence into something useful to a business.

## How KitchenVoice AI addresses the brief

| Assignment objective | Project implementation |
|---|---|
| Read customer reviews | CSV/Excel upload, validation, cleaning, duplicate detection, and review-level explorer |
| Identify what customers value | Positive feedback signals, theme summaries, dish-level performance, and supporting review excerpts |
| Identify what needs improvement | Recurring issue detection for seasoning, salt, spice, taste, freshness, packaging, portions, temperature, and delivery |
| Turn findings into useful actions | Dish-specific recommendations based on repeated complaints, with the original review evidence available for inspection |
| Create a trust-building page | HTML page generator using selected customer themes and review excerpts from the uploaded dataset |
| Explain human judgement | Human Decisions workflow to accept, reject, request more evidence, and correct review theme labels; decisions can be exported to Markdown |

## Important implementation notes

- The local analysis is deterministic and rule-based. It is intentionally transparent, but it is not a trained natural-language or food-quality model.
- OpenAI integration is optional and is used for qualitative interpretation in the AI insights area. Numeric statistics and dashboard summaries are calculated by Python.
- Review themes and issue labels are signals for human investigation, not proof of root cause.
- A best-performing dish is only suggested when there are at least three rated reviews for that dish. A larger and more representative sample is preferable.
- Human decisions and corrections are stored locally in `data/kitchenvoice.db`; they are not automatically uploaded to GitHub.
- The generated customer-facing page must be reviewed before publication. Only use review excerpts that the business is authorised to publish.

## Dataset provenance

The included sample CSV and generated Excel test workbooks use fictional, synthetic reviews for application testing. They are not genuine Zomato reviews and do not establish what customers of a real kitchen value.

For a real assignment analysis, replace the sample data with a review export or dataset that the business is authorised to use. Remove unnecessary personal information before upload.

## Reflection to complete before submission

Use this section to record what you found in the actual dataset. Do not copy illustrative results from synthetic test data.

### What surprised me

_Write one specific finding, explain how many reviews support it, and quote or reference the relevant evidence._

### Where I overruled or corrected the AI / automated analysis

_Describe the suggestion, why it was incomplete or wrong, and the review evidence that changed your judgement. If you did not overrule a finding, explain what you checked and why you accepted it._

### What I would improve in the kitchen

_Describe one or two small, testable operational or recipe changes. Tie each proposed change to a repeated issue and the specific dish it affects._

### What I would improve in the tool next

_Note limitations you observed while testing, such as missed Hindi/Hinglish phrases, sarcasm, ambiguous reviews, or weak dish labels._

## Submission checklist

- [ ] Replace synthetic demo data with authorised real customer reviews, or clearly state that the submission is a prototype if real reviews are unavailable.
- [ ] Run the application locally and test the upload, analysis, dish scorecard, human decisions, and trust page.
- [ ] Inspect the evidence behind each important finding.
- [ ] Record at least one genuine human judgement in `decisions.md`.
- [ ] Generate and review the customer trust page.
- [ ] Complete the reflection above with actual observations.
- [ ] Check that no API key, customer personal information, or private business information is committed to the public repository.
- [ ] Include the GitHub repository link and a short note about the most surprising finding and where you overruled the AI.

