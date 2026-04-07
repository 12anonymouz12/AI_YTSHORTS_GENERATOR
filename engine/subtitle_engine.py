import re
from dataclasses import dataclass
from pathlib import Path

from config import AppConfig
from engine.voice_engine import WordBoundary


@dataclass(slots=True)
class SubtitleSegment:
    index: int
    start_seconds: float
    end_seconds: float
    text: str


@dataclass(slots=True)
class SubtitleResult:
    subtitle_path: Path
    segments: list[SubtitleSegment]


class SubtitleEngine:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def generate_srt(
        self,
        word_boundaries: list[WordBoundary],
        output_path: Path,
        max_words_per_caption: int = 4,
    ) -> SubtitleResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        segments = self._group_words(word_boundaries, max_words_per_caption=max_words_per_caption)
        output_path.write_text(self._build_srt(segments), encoding="utf-8")
        return SubtitleResult(subtitle_path=output_path, segments=segments)

    def _group_words(
        self,
        word_boundaries: list[WordBoundary],
        max_words_per_caption: int,
    ) -> list[SubtitleSegment]:
        if not word_boundaries:
            return []

        segments: list[SubtitleSegment] = []
        bucket: list[WordBoundary] = []

        for word in word_boundaries:
            bucket.append(word)
            should_flush = len(bucket) >= max_words_per_caption or self._ends_phrase(word.text)
            if should_flush:
                segments.append(self._segment_from_bucket(len(segments) + 1, bucket))
                bucket = []

        if bucket:
            segments.append(self._segment_from_bucket(len(segments) + 1, bucket))

        return segments

    @staticmethod
    def _segment_from_bucket(index: int, bucket: list[WordBoundary]) -> SubtitleSegment:
        start_seconds = bucket[0].offset / 10_000_000
        end_word = bucket[-1]
        end_seconds = (end_word.offset + end_word.duration) / 10_000_000
        text = SubtitleEngine._clean_caption(" ".join(part.text for part in bucket))
        return SubtitleSegment(
            index=index,
            start_seconds=start_seconds,
            end_seconds=max(end_seconds, start_seconds + 0.2),
            text=text,
        )

    @staticmethod
    def _ends_phrase(token: str) -> bool:
        return token.endswith((".", "!", "?", ",", ";", ":"))

    @staticmethod
    def _clean_caption(text: str) -> str:
        text = re.sub(r"\s+([,.;!?])", r"\1", text)
        return text.strip()

    def _build_srt(self, segments: list[SubtitleSegment]) -> str:
        lines: list[str] = []
        for segment in segments:
            lines.extend(
                [
                    str(segment.index),
                    f"{self._format_timestamp(segment.start_seconds)} --> "
                    f"{self._format_timestamp(segment.end_seconds)}",
                    segment.text,
                    "",
                ],
            )
        return "\n".join(lines)

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        total_milliseconds = int(seconds * 1000)
        hours, remainder = divmod(total_milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        secs, milliseconds = divmod(remainder, 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"
