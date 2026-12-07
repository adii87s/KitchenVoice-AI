"""Generate an editable, evidence-led customer trust page."""

from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd


def _safe(value: Any) -> str:
    return escape(str(value or ""), quote=True)


def generate_landing_page(
    analysed: pd.DataFrame,
    kitchen_name: str,
    short_intro: str = "Good food, thoughtful preparation, and honest customer feedback.",
    order_url: str = "",
    approved_themes: list[str] | None = None,
) -> str:
    """Generate a self-contained HTML page using actual review excerpts.

    No made-up awards, rankings, delivery guarantees, or testimonials are added.
    The owner must review the copy before publishing it.
    """
    if analysed is None or analysed.empty:
        raise ValueError("Analyse at least one review before generating the page.")

    name = _safe(kitchen_name.strip() or "Our Kitchen")
    intro = _safe(short_intro.strip())
    approved = set(approved_themes or [])

    theme_counts: dict[str, int] = {}
    for tags in analysed["themes"]:
        for tag in tags:
            if tag != "General feedback":
                theme_counts[tag] = theme_counts.get(tag, 0) + 1
    sorted_themes = sorted(theme_counts.items(), key=lambda item: (-item[1], item[0]))
    selected = [(theme, count) for theme, count in sorted_themes if not approved or theme in approved][:3]
    if not selected:
        selected = sorted_themes[:3]

    theme_cards = "".join(
        f'<article class="value-card"><span class="eyebrow">CUSTOMER FEEDBACK</span><h3>{_safe(theme)}</h3>'
        f'<p>Mentioned in <strong>{count}</strong> of the {len(analysed)} reviews analysed.</p></article>'
        for theme, count in selected
    ) or '<p>More feedback is needed before we describe what customers value.</p>'

    testimonials = analysed[(analysed["sentiment"] == "Positive") & analysed["rating"].ge(4)].head(3)
    quote_cards = "".join(
        f'<blockquote><p>“{_safe(row.review)}”</p><footer>Customer review · {int(row.rating)}/5</footer></blockquote>'
        for row in testimonials.itertuples()
    )
    if not quote_cards:
        quote_cards = '<p>We are collecting customer feedback. Check back as more reviews come in.</p>'

    cta = ""
    if order_url.strip().startswith(("https://", "http://")):
        cta = f'<a class="button" href="{_safe(order_url.strip())}" rel="noopener noreferrer">View ordering options</a>'

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} | A kitchen shaped by customer feedback</title>
<style>
:root{{--ink:#17231f;--muted:#66746d;--paper:#f7f6f0;--green:#245b45;--lime:#d9e7c7;--line:#e3e6dc}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font-family:Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif;line-height:1.6}}
.wrap{{max-width:1060px;margin:auto;padding:0 24px}}header{{padding:25px 0;border-bottom:1px solid var(--line)}}.brand{{font-weight:800;letter-spacing:-.03em;color:var(--green)}}
.hero{{padding:90px 0 76px;display:grid;grid-template-columns:1.5fr 1fr;gap:48px;align-items:center}}.eyebrow{{font-size:.72rem;letter-spacing:.14em;font-weight:800;color:var(--green)}}h1{{font-size:clamp(2.6rem,6vw,5rem);line-height:1.03;letter-spacing:-.06em;margin:16px 0}}.lead{{font-size:1.15rem;color:var(--muted);max-width:620px}}.hero-note{{background:var(--lime);padding:30px;border-radius:24px;font-size:1.1rem}}
section{{padding:60px 0;border-top:1px solid var(--line)}}h2{{font-size:2rem;letter-spacing:-.04em;margin:8px 0 26px}}.cards{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}.value-card{{background:#fff;padding:24px;border:1px solid var(--line);border-radius:18px}}.value-card h3{{font-size:1.25rem;margin:12px 0 4px}}.value-card p{{color:var(--muted);margin:0}}.quotes{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}}blockquote{{margin:0;background:#fff;padding:22px;border-radius:18px;border:1px solid var(--line)}}blockquote p{{font-size:1.02rem}}blockquote footer{{color:var(--muted);font-size:.85rem}}.button{{display:inline-block;margin-top:20px;padding:13px 22px;background:var(--green);color:white;text-decoration:none;border-radius:999px;font-weight:700}}.note{{font-size:.82rem;color:var(--muted);margin-top:35px}}footer.site-footer{{padding:35px 0;color:var(--muted);font-size:.85rem}}
@media(max-width:760px){{.hero{{grid-template-columns:1fr;padding:55px 0}}.cards,.quotes{{grid-template-columns:1fr}}}}
</style></head>
<body><header><div class="wrap brand">{name}</div></header>
<main class="wrap"><section class="hero" style="border:0"><div><span class="eyebrow">A LITTLE ABOUT OUR KITCHEN</span><h1>Food made with care. Feedback that keeps us learning.</h1><p class="lead">{intro}</p>{cta}</div><aside class="hero-note"><span class="eyebrow">BUILT FROM CUSTOMER VOICES</span><p>We looked at {len(analysed)} customer reviews to understand what people talk about most. The themes below reflect those reviews—not a paid ranking or an unsupported promise.</p></aside></section>
<section><span class="eyebrow">WHAT CUSTOMERS TALK ABOUT</span><h2>What stood out in the feedback</h2><div class="cards">{theme_cards}</div></section>
<section><span class="eyebrow">REAL CUSTOMER WORDS</span><h2>In their own words</h2><div class="quotes">{quote_cards}</div><p class="note">Reviews are shown as excerpts from the uploaded dataset. Confirm permission and platform rules before publishing them publicly.</p></section>
</main><footer class="site-footer"><div class="wrap">{name} · Customer-feedback snapshot generated with KitchenVoice AI. Please review all wording before publication.</div></footer></body></html>'''
