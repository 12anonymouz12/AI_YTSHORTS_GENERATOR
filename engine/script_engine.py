import json
import logging
import re
from dataclasses import dataclass

from groq import Groq

from config import AppConfig
from utils.hook_filter import HookFilter


LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class ScriptResult:
    topic: str
    title: str
    script: str
    word_count: int
    attempt: int


class ScriptEngine:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.config.validate()
        self.client = Groq(api_key=config.groq_api_key)
        self.hook_filter = HookFilter(config)

    def generate_script(self, topic: str) -> ScriptResult:
        last_error: str | None = None

        for attempt in range(1, self.config.max_generation_attempts + 1):
            raw_response = self._request_script(topic=topic, attempt=attempt, feedback=last_error)
            payload = self._parse_response(raw_response)
            title = payload["title"].strip()
            script = self._normalize_script(payload["script"])
            script = self._repair_length(topic=topic, title=title, script=script)
            word_count = self._word_count(script)

            if not (self.config.min_script_words <= word_count <= self.config.max_script_words):
                last_error = (
                    f"Script word count {word_count} is outside the accepted range "
                    f"{self.config.min_script_words}-{self.config.max_script_words}."
                )
                LOGGER.warning("Attempt %s rejected: %s", attempt, last_error)
                continue

            quality_result = self.hook_filter.evaluate(script)
            if not quality_result.passed:
                last_error = "; ".join(quality_result.reasons)
                LOGGER.warning("Attempt %s rejected by hook filter: %s", attempt, last_error)
                continue

            return ScriptResult(
                topic=topic,
                title=title,
                script=script,
                word_count=word_count,
                attempt=attempt,
            )

        raise RuntimeError(
            f"Failed to generate a strong script for topic '{topic}'. Last error: {last_error}",
        )

    def _repair_length(self, topic: str, title: str, script: str) -> str:
        word_count = self._word_count(script)
        if self.config.min_script_words <= word_count <= self.config.max_script_words:
            return script

        if word_count < self.config.min_script_words:
            repaired = self._expand_script(topic=topic, title=title, script=script)
            repaired = self._normalize_script(repaired)
            repaired_count = self._word_count(repaired)
            if self.config.min_script_words <= repaired_count <= self.config.max_script_words:
                return repaired

        if word_count > self.config.max_script_words:
            repaired = self._compress_script(topic=topic, title=title, script=script)
            repaired = self._normalize_script(repaired)
            repaired_count = self._word_count(repaired)
            if self.config.min_script_words <= repaired_count <= self.config.max_script_words:
                return repaired

        return script

    def _request_script(self, topic: str, attempt: int, feedback: str | None) -> str:
        feedback_block = ""
        if feedback:
            feedback_block = (
                "\nPrevious attempt failed. Fix these issues:\n"
                f"- {feedback}\n"
                f"- Make sure the script is between {self.config.min_script_words} and {self.config.max_script_words} words.\n"
            )

        prompt = f"""
# Task
Write a first-person narration for a YouTube Shorts video. The topic is: "{topic}".

The story is about a real person sharing a memorable experience from their life — funny, scary, or just weird and interesting. Write like someone casually telling their friend what happened, using simple and clear everyday language.

## Story Rules
- Open with a strong, punchy first sentence (under 12 words) that grabs attention immediately.
- Build the story naturally: set the scene, escalate the situation, then deliver a satisfying or surprising ending.
- The ending MUST be a complete, fully resolved sentence — no cliff-hangers, no "and I'll never forget it."
- Use simple, conversational English. No complex words, no lists, no emojis, no stage directions.
- Write between {self.config.min_script_words} and {self.config.max_script_words} words. Count before replying.
- Return valid JSON only with keys: title, script.
- The title MUST be specific to the story situation. Do NOT use generic titles like "The Warning", "The Mystery", "The Discovery", or "The Experience". Use a title that reflects the actual event.
{feedback_block}
## Example output format (do NOT copy this story — it is ONLY a format example)
{{"title":"Wrong Floor","script":"I got off on the wrong floor at work and accidentally sat through an entire meeting for a department I didn't even work in. Nobody questioned me for the first twenty minutes. I just nodded along, pretending I knew what was happening, until my actual manager texted asking where I was."}}\n""".strip()

        response = self.client.chat.completions.create(
            model=self.config.groq_model,
            temperature=0.9,
            max_tokens=600,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a master storyteller for short-form video content. "
                        "You write first-person real-life stories in simple, conversational language. "
                        "You always follow word count rules precisely and return valid JSON only."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        )
        return response.choices[0].message.content or ""

    def _expand_script(self, topic: str, title: str, script: str) -> str:
        prompt = f"""
The story below is too short. Expand it to between {self.config.min_script_words} and {self.config.max_script_words} words by adding natural details, emotions, or extra beats — without changing the core story.

Topic: {topic}
Title: {title}
Current script:
{script}

Rules:
- Return valid JSON only with keys: title, script.
- Keep the same first-person casual tone.
- Keep the opening hook sentence (first sentence) unchanged.
- The last sentence must naturally use the word "but", "until", "except", or "when".
- The story must have a complete, resolved ending.
- Do NOT copy the example story.

Example output format:
{{"title":"The Attic","script":"Nobody in my family ever talked about the attic."}}
""".strip()

        response = self.client.chat.completions.create(
            model=self.config.groq_model,
            temperature=0.8,
            max_tokens=600,
            messages=[
                {
                    "role": "system",
                    "content": "You expand short stories to a precise word count. Return JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
        )
        payload = self._parse_response(response.choices[0].message.content or "")
        return payload["script"]

    def _compress_script(self, topic: str, title: str, script: str) -> str:
        prompt = f"""
The story below is too long. Shorten it to between {self.config.min_script_words} and {self.config.max_script_words} words by trimming less important details — without changing the core story or ending.

Topic: {topic}
Title: {title}
Current script:
{script}

Rules:
- Return valid JSON only with keys: title, script.
- Keep the same first-person casual tone.
- Keep the opening hook sentence (first sentence) unchanged.
- The last sentence must naturally use the word "but", "until", "except", or "when".
- The story must have a complete, resolved ending.
- Do NOT copy the example story.

Example output format:
{{"title":"The Attic","script":"Nobody in my family ever talked about the attic."}}
""".strip()

        response = self.client.chat.completions.create(
            model=self.config.groq_model,
            temperature=0.5,
            max_tokens=600,
            messages=[
                {
                    "role": "system",
                    "content": "You shorten stories to a precise word count. Return JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
        )
        payload = self._parse_response(response.choices[0].message.content or "")
        return payload["script"]

    def _parse_response(self, raw_response: str) -> dict[str, str]:
        raw_response = raw_response.strip()
        try:
            return json.loads(raw_response)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw_response, flags=re.DOTALL)
            if not match:
                raise ValueError(f"Model response was not valid JSON: {raw_response}") from None
            return json.loads(match.group(0))

    @staticmethod
    def _normalize_script(script: str) -> str:
        script = re.sub(r"\s+", " ", script).strip()
        return script.replace(" ,", ",").replace(" .", ".")

    @staticmethod
    def _word_count(text: str) -> int:
        return len(re.findall(r"\b[\w'-]+\b", text))
