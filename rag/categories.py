"""Match question words to article categories defined in feeds.yaml."""

import re
from functools import lru_cache

from qdrant_client.models import FieldCondition, MatchAny

from ingestion.config_loader import load_feeds

CATEGORY_KEY = "metadata.category"

# Words in a category name that say nothing about the topic (stemmed form).
_IGNORED_NAME_WORDS = {"and", "new"}

# Common shorthand users type that is not part of any category name.
_ALIASES = {"tech": "technology"}


def _stem(word):
    """Crude singular form so 'sport' matches 'sports'."""
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _words(text):
    return {
        _stem(_ALIASES.get(word, word))
        for word in re.findall(r"[a-z]+", text.lower())
    }


@lru_cache(maxsize=1)
def _category_keywords():
    """Map each category in feeds.yaml to its distinguishing words."""
    categories = {feed["category"] for feed in load_feeds()}
    return {
        category: _words(category) - _IGNORED_NAME_WORDS
        for category in categories
    }


def categories_for_question(question):
    """Return the feeds.yaml categories whose name words appear in the question."""
    question_words = _words(question)
    return sorted(
        category
        for category, keywords in _category_keywords().items()
        if keywords & question_words
    )


def category_conditions(categories):
    """Qdrant filter conditions restricting results to the given categories."""
    if not categories:
        return []

    return [FieldCondition(key=CATEGORY_KEY, match=MatchAny(any=list(categories)))]
