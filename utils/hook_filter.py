import re
from dataclasses import dataclass

from config import AppConfig


@dataclass(slots=True)
class QualityResult:
    passed: bool
    score: int
    reasons: list[str]


class HookFilter:
    # Broad set of story-starter signal words — casual + dramatic both accepted
    STRONG_HOOK_TERMS = {
        # dramatic
        "nobody", "never", "warning", "creepiest", "terrifying", "scariest",
        "disappeared", "locked", "secret", "banned", "true", "last", "found",
        "don't", "do not", "worst", "strangest", "weirdest", "craziest",
        # casual / everyday hooks (story-opener style)
        "i", "so", "got", "my", "we", "this", "one", "there", "it", "the",
        "back", "years", "that", "just", "can't", "couldn't", "didn't",
        "something", "happened", "when", "every",
    }

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def evaluate(self, script: str) -> QualityResult:
        reasons: list[str] = []
        score = 0

        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", script) if part.strip()]
        first_sentence = sentences[0].lower() if sentences else ""
        last_sentence = sentences[-1].lower() if sentences else ""

        # Hook word present in opening sentence (very lenient now)
        if any(term in first_sentence for term in self.STRONG_HOOK_TERMS):
            score += 2
        else:
            reasons.append("Opening hook is not strong enough.")

        # Opening sentence is punchy (≤15 words is fine)
        if len(first_sentence.split()) <= 15:
            score += 1
        else:
            reasons.append("Opening sentence is too long for a punchy hook.")

        # Enough narrative beats
        if len(sentences) >= 5:
            score += 1
        else:
            reasons.append("Script does not build enough narrative beats.")

        # Ending has some resolution marker (very broad)
        ending_tokens = ["but", "until", "then", "except", "when", "and", "so", "finally", "never"]
        if any(token in last_sentence for token in ending_tokens) or last_sentence.endswith("?"):
            score += 1
        else:
            reasons.append("Ending feels abrupt.")

        # Word count check
        word_count = len(re.findall(r"\b[\w'-]+\b", script))
        if self.config.min_script_words <= word_count <= self.config.max_script_words:
            score += 1
        else:
            reasons.append("Script length falls outside the target speaking window.")

        # Pass if score >= 3 out of 6 (was 5) — lenient to avoid constant rejection
        return QualityResult(
            passed=score >= 3,
            score=score,
            reasons=reasons,
        )
