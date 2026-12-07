# Human review log

This is the human judgement record for the project. Add entries after inspecting the app's findings; do not invent decisions before testing the actual dataset.

## Review protocol

For each important AI/rule-based finding, record:

- **Finding:** What the system suggested.
- **Decision:** Accept, reject, or needs more evidence.
- **Evidence checked:** Which actual reviews support or contradict it.
- **Human rationale:** Why the decision was made.
- **Follow-up:** What data or product change would resolve the uncertainty.

## Initial implementation caveats

- Sentiment uses star ratings when present; this can disagree with review text.
- Theme tags are keyword-based and can miss context, sarcasm, spelling variations, and Hindi/Hinglish phrasing.
- Review frequency is not the same as customer importance or preference.
- Demo reviews are synthetic and are not evidence about any real kitchen.
