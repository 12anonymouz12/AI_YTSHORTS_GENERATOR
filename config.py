import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass(slots=True)
class AppConfig:
    project_root: Path
    assets_dir: Path
    gameplay_dir: Path
    audio_dir: Path
    subtitle_dir: Path
    output_dir: Path
    final_videos_dir: Path
    log_file: Path
    groq_api_key: str
    groq_model: str
    edge_voice: str
    edge_rate: str
    edge_pitch: str
    ffmpeg_path: str
    ffprobe_path: str
    output_width: int = 540
    output_height: int = 960
    fps: int = 30
    min_script_words: int = 100
    max_script_words: int = 180
    tts_timeout_seconds: int = 180
    max_generation_attempts: int = 6
    allowed_topics: list[str] = field(
        default_factory=lambda: [
            "funny story",
            "scary story",
            "interesting life experience",
            "hilarious misunderstanding",
            "terrifying encounter",
            "strange coincidence",
            "embarrassing childhood memory",
            "unexplainable mystery",
            "bizarre true story",
        ],
    )


    @classmethod
    def from_env(cls, project_root: Path) -> "AppConfig":
        load_dotenv(project_root / ".env")

        assets_dir = project_root / "assets"
        gameplay_dir = assets_dir / "gameplay"
        audio_dir = assets_dir / "audio"
        subtitle_dir = assets_dir / "subtitles"
        output_dir = project_root / "output"
        final_videos_dir = project_root / "final_videos"

        ffmpeg_path = (
            os.getenv("FFMPEG_PATH")
            or cls._find_binary(project_root, "ffmpeg")
            or "ffmpeg"
        )
        ffprobe_path = (
            os.getenv("FFPROBE_PATH")
            or cls._find_binary(project_root, "ffprobe")
            or "ffprobe"
        )

        return cls(
            project_root=project_root,
            assets_dir=assets_dir,
            gameplay_dir=gameplay_dir,
            audio_dir=audio_dir,
            subtitle_dir=subtitle_dir,
            output_dir=output_dir,
            final_videos_dir=final_videos_dir,
            log_file=output_dir / "logs" / "run.log",
            groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip(),
            edge_voice=os.getenv("EDGE_TTS_VOICE", "en-US-BrianNeural").strip(),
            edge_rate=os.getenv("EDGE_TTS_RATE", "+0%").strip(),
            edge_pitch=os.getenv("EDGE_TTS_PITCH", "+0Hz").strip(),
            ffmpeg_path=ffmpeg_path,
            ffprobe_path=ffprobe_path,
        )

    @staticmethod
    def _find_binary(project_root: Path, binary_name: str) -> str | None:
        executable = f"{binary_name}.exe" if os.name == "nt" else binary_name
        candidates = [
            project_root / "ffmpeg-8.1" / "bin" / executable,
            project_root / "ffmpeg" / "bin" / executable,
            project_root / executable,
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return shutil.which(binary_name)

    def ensure_directories(self) -> None:
        directories = [
            self.assets_dir,
            self.gameplay_dir,
            self.audio_dir,
            self.subtitle_dir,
            self.output_dir,
            self.final_videos_dir,
            self.log_file.parent,
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    def validate(self) -> None:
        if not self.groq_api_key:
            raise ValueError(
                "Missing GROQ_API_KEY. Set it as an environment variable before running.",
            )
