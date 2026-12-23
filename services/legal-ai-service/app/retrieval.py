"""
Finds the laws that match a question, or nothing if none do.

A law's score blends three signals: how close the question is in meaning to the
law's nearest example question, how close it is to the law's summary, and how
many of its words appear in either. Meaning is compared across languages, so a
question in Gujarati finds an English summary. Shared words mostly help Hindi
typed in Latin letters, which the embedding model understands poorly.
"""
import math
import re
from collections import Counter

import numpy as np
from app.laws import LAWS, OFF_TOPIC
from sentence_transformers import SentenceTransformer

MODEL = "paraphrase-multilingual-mpnet-base-v2"
EXAMPLE_WEIGHT, SUMMARY_WEIGHT, WORD_WEIGHT = 0.6, 0.4, 0.2
# Chosen on TUNING in tests/questions.py to never turn away a real question,
# even if that means an unrelated one sometimes gets a law
MIN_SCORE = 0.38
OFF_TOPIC_MARGIN = 0.05
CLEAR_SCORE = 0.65  # a question scoring this high makes sense without the one before it

SECTION_NUMBER = re.compile(r"(?<!\d)(\d{1,3}[A-Z]{0,2})(?![\w])", re.IGNORECASE)
LAW_NAMES = {
    "IPC": r"\bipc\b|penal code", "CrPC": r"\bcr\.?p\.?c\b", "BNSS": r"\bbnss\b", "BNS": r"\bbns\b",
    "IT Act": r"\bi\.?t\.? act\b", "POSH Act": r"\bposh\b", "DV Act": r"\b(?:pw)?dva?\b|domestic violence act",
}
LETTERED_SECTIONS = {
    n for law in LAWS for n in re.findall(r"\d+[A-Z]+", f"{law['section_code']} {law.get('formerly', '')}")
}
SECTION_WORD = re.compile(r"\bsections?\b|\bsec\b|\bdhara\b|धारा|કલમ", re.IGNORECASE)


def words(text: str) -> list:
    # \w alone would split Hindi and Gujarati words at their vowel signs
    return re.findall(r"[\w\u0900-\u097f\u0a80-\u0aff]+", text.lower())


def laws_by_section(query: str):
    """
    The laws a question names, such as "Section 354D IPC". None if it doesn't
    name one, and an empty list if we don't have it.
    """
    named = [law for law, pattern in LAW_NAMES.items() if re.search(pattern, query, re.IGNORECASE)]
    numbers = {n.upper() for n in SECTION_NUMBER.findall(query)}
    if not SECTION_WORD.search(query) and not (named and len(words(query)) <= 4):
        # "498A" can only be a section, but "20" could be anything
        numbers = {n for n in numbers if n in LETTERED_SECTIONS}
    if not numbers:
        return None
    found = []
    for index, law in enumerate(LAWS):
        for code in (law["section_code"], law.get("formerly", "")):
            act = next((a for a in LAW_NAMES if code.endswith(a)), None)
            if (not named or act in named) and numbers & set(re.findall(r"\d+[A-Z]*", code)):
                found.append(index)
                break
    return found


class LawSearch:
    def __init__(self):
        self.model = SentenceTransformer(MODEL)
        self.summaries = self.embed([f"{law['title']}. {law['summary']}" for law in LAWS])
        self.examples = self.embed([ask for law in LAWS for ask in law["asks"]])
        self.example_law = np.array([i for i, law in enumerate(LAWS) for _ in law["asks"]])

        self.off_topic = self.embed(OFF_TOPIC)

        self.law_words = [set(words(" ".join([law["title"], law["summary"], *law["asks"]]))) for law in LAWS]
        seen = Counter(word for law in self.law_words for word in law)
        # Rare words say more about which law is meant, and very common ones nothing
        self.rarity = {
            word: math.log(1 + len(LAWS) / count) if count <= len(LAWS) / 4 else 0.0 for word, count in seen.items()
        }

    def embed(self, texts):
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    def scores(self, query: str):
        """One score per law, and how much closer the question is to something unrelated."""
        vector = self.embed([query])[0]
        to_examples = self.examples @ vector
        nearest = np.array([to_examples[self.example_law == i].max() for i in range(len(LAWS))])

        asked = set(words(query))
        unknown = math.log(1 + len(LAWS))
        total = sum(self.rarity.get(word, unknown) for word in asked) or 1
        shared = np.array([sum(self.rarity[word] for word in asked & law) / total for law in self.law_words])
        scores = EXAMPLE_WEIGHT * nearest + SUMMARY_WEIGHT * (self.summaries @ vector) + WORD_WEIGHT * shared
        return scores, float((self.off_topic @ vector).max() - nearest.max())

    def search(self, query: str, previous: str = "", top_k: int = 3) -> list:
        """
        The best matching laws, best first, each with its `score`. A follow-up
        such as "what is the punishment?" is searched along with `previous`.
        """
        by_section = laws_by_section(query)
        if by_section is not None:
            return [{**LAWS[i], "score": 1.0} for i in by_section[:top_k]]

        scores, off_topic = self.scores(query)
        if off_topic > OFF_TOPIC_MARGIN:
            return []
        if previous and off_topic <= 0 and scores.max() < CLEAR_SCORE:
            by_section = laws_by_section(previous)
            if by_section:
                return [{**LAWS[i], "score": 1.0} for i in by_section[:top_k]]
            scores, _ = self.scores(f"{previous} {query}")
        best = [i for i in np.argsort(-scores)[:top_k] if scores[i] >= MIN_SCORE]
        return [{**LAWS[i], "score": min(float(scores[i]), 1.0)} for i in best]
