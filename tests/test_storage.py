from src.storage import export_decisions_markdown, get_corrections, get_decisions, initialize_db, save_insight_decision, save_review_correction


def test_human_decisions_persist_and_export(tmp_path):
    database = tmp_path / "test.db"
    initialize_db(database)
    save_insight_decision("finding-1", "Reject", "Only one review supports this claim.", database)
    save_review_correction("R0001", ["Packaging"], "This was about a container leak.", database)

    assert get_decisions(database)[0]["decision"] == "Reject"
    assert get_corrections(database)[0]["corrected_themes"] == "Packaging"
    markdown = export_decisions_markdown(database)
    assert "Only one review supports this claim" in markdown
    assert "container leak" in markdown
