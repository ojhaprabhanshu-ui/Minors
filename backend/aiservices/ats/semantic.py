"""Lightweight resume-to-requirement matching without loading an ML model."""

from difflib import SequenceMatcher
import re


def _tokens(text):
    return re.findall(r"[a-z0-9+#.]+", (text or "").lower())


def calculate_semantic_similarity(text1, text2):
    """Return an inexpensive lexical similarity score from 0 to 100.

    Resume skill names are separately matched by the ATS skill extractor. This
    score adds phrase, token coverage, and fuzzy-text evidence without loading
    PyTorch/SentenceTransformer during Flask startup.
    """
    left = _tokens(text1)
    right = _tokens(text2)
    if not left or not right:
        return 0

    left_set, right_set = set(left), set(right)
    shared = left_set & right_set
    coverage = len(shared) / len(left_set)
    jaccard = len(shared) / len(left_set | right_set)
    fuzzy = SequenceMatcher(None, " ".join(left), " ".join(right)).ratio()
    score = round(100 * (0.55 * coverage + 0.25 * jaccard + 0.20 * fuzzy))

    phrase = (text1 or "").strip().lower()
    if phrase and phrase in (text2 or "").lower():
        score = max(score, 85)
    return min(score, 100)


def clean_text(text):
    return re.sub(r"\s+", " ", text or "").strip()


def split_into_sentences(text):
    chunks = re.split(r"\n+|(?<=[.!?])\s+|(?<=;)\s+", (text or "").replace("\r", "\n"))
    return [clean_text(chunk) for chunk in chunks if len(clean_text(chunk)) >= 15]


def calculate_requirement_matches(requirements, resume_text):
    evidence_chunks = split_into_sentences(resume_text)
    results = []
    for requirement in requirements:
        best_similarity = 0
        best_evidence = ""
        requirement_lower = requirement.lower()
        for chunk in evidence_chunks:
            similarity = calculate_semantic_similarity(requirement, chunk)
            if requirement_lower in chunk.lower():
                similarity = max(similarity, 85)
            if similarity > best_similarity:
                best_similarity = similarity
                best_evidence = chunk
        best_evidence = clean_text(best_evidence)
        if len(best_evidence) > 250:
            best_evidence = best_evidence[:250] + "..."
        results.append({
            "requirement": requirement,
            "similarity": best_similarity,
            "evidence": best_evidence,
        })
    return results
