import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path

import edge_tts

from config import AppConfig


LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class WordBoundary:
    text: str
    offset: int
    duration: int


@dataclass(slots=True)
class VoiceResult:
    audio_path: Path
    word_boundaries: list[WordBoundary]
    estimated_duration_seconds: float


class VoiceEngine:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def synthesize(self, text: str, output_path: Path) -> VoiceResult:
        return asyncio.run(self._synthesize_async(text=text, output_path=output_path))

    async def _synthesize_async(self, text: str, output_path: Path) -> VoiceResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        communicator = edge_tts.Communicate(
            text=text,
            voice=self.config.edge_voice,
            rate=self.config.edge_rate,
            pitch=self.config.edge_pitch,
        )

        word_boundaries: list[WordBoundary] = []

        with output_path.open("wb") as audio_file:
            async for chunk in communicator.stream():
                chunk_type = chunk.get("type")
                if chunk_type == "audio":
                    audio_file.write(chunk["data"])
                elif chunk_type in ("WordBoundary", "SentenceBoundary"):
                    word_boundaries.append(
                        WordBoundary(
                            text=chunk["text"],
                            offset=int(chunk["offset"]),
                            duration=int(chunk["duration"]),
                        ),
                    )

        if not word_boundaries:
            LOGGER.warning("No word boundaries returned by Edge TTS; subtitle timing may be degraded.")

        estimated_duration_seconds = 0.0
        if word_boundaries:
            last_word = word_boundaries[-1]
            estimated_duration_seconds = (last_word.offset + last_word.duration) / 10_000_000

        return VoiceResult(
            audio_path=output_path,
            word_boundaries=word_boundaries,
            estimated_duration_seconds=estimated_duration_seconds,
        )
