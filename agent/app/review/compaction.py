"""Compaction (MAG-1093): the runs judged under a replaced version of a rule are summed up in that version's note."""

from app.db.turn_review_model import VERDICT_MISS, TurnReview


def compaction_note(reviews: list[TurnReview]) -> str | None:
    """« Cas couverts : n tours sans raté. » then, if any, « Ratés : motif ; motif. » — none without runs."""
    if not reviews:
        return None
    covered = sum(1 for review in reviews if review.verdict != VERDICT_MISS)
    note = f"Cas couverts : {covered} tours sans raté."
    motifs: list[str] = []
    for review in reviews:
        motif = (review.motif or "").strip()
        if review.verdict == VERDICT_MISS and motif and motif not in motifs:
            motifs.append(motif)
    if motifs:
        note += f" Ratés : {' ; '.join(motifs)}."
    return note


def merge_note(existing: str | None, added: str) -> str:
    return f"{existing.rstrip()} {added}" if existing and existing.strip() else added
