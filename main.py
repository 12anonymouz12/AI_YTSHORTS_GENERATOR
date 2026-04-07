import argparse
import json
import logging
import re
import sys 
from datetime import datetime
from pathlib import Path

from config import AppConfig
from engine.script_engine import ScriptEngine
from engine.subtitle_engine import SubtitleEngine
from engine.video_engine import VideoEngine
from engine.voice_engine import VoiceEngine
from utils.topic_picker import TopicPicker


LOGGER = logging.getLogger("ai_shorts_factory")


def configure_logging(log_file: Path, level: str) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    handlers = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8"),
    ]
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=handlers,
    )


def save_script_artifacts(
    output_dir: Path,
    base_name: str,
    topic: str,
    title: str,
    script: str,
    metadata: dict,
) -> None:
    script_path = output_dir / f"{base_name}_script.txt"
    metadata_path = output_dir / f"{base_name}_metadata.json"

    script_path.write_text(
        f"Topic: {topic}\nTitle: {title}\n\n{script}\n",
        encoding="utf-8",
    )
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def run_batch(config: AppConfig, count: int) -> int:
    config.ensure_directories()

    topic_picker = TopicPicker(config)
    script_engine = ScriptEngine(config)
    voice_engine = VoiceEngine(config)
    subtitle_engine = SubtitleEngine(config)
    video_engine = VideoEngine(config)

    generated = 0
    failures = 0

    for index in range(1, count + 1):
        job_id = datetime.now().strftime("%Y%m%d_%H%M%S") + f"_{index:02d}"
        LOGGER.info("Starting video generation job %s", job_id)

        try:
            topic = topic_picker.pick()
            LOGGER.info("Selected topic: %s", topic)

            script_result = script_engine.generate_script(topic)
            LOGGER.info("Generated script title: %s", script_result.title)

            audio_output = config.audio_dir / f"{job_id}.mp3"
            voice_result = voice_engine.synthesize(
                text=script_result.script,
                output_path=audio_output,
            )
            LOGGER.info("Audio generated: %s", voice_result.audio_path)

            subtitle_output = config.subtitle_dir / f"{job_id}.srt"
            subtitle_result = subtitle_engine.generate_srt(
                word_boundaries=voice_result.word_boundaries,
                output_path=subtitle_output,
                max_words_per_caption=3,
            )
            LOGGER.info("Subtitles generated: %s", subtitle_result.subtitle_path)

            sanitized_title = re.sub(r'[\/:*?"<>|]', '', script_result.title).strip().replace(' ', '_')[:30]
            if not sanitized_title:
                sanitized_title = job_id

            video_output = config.final_videos_dir / f"{sanitized_title}_{job_id}.mp4"
            render_result = video_engine.render_short(
                audio_path=voice_result.audio_path,
                subtitle_path=subtitle_result.subtitle_path,
                output_path=video_output,
            )
            LOGGER.info("Video rendered: %s", render_result.output_path)
            
            # Small cooldown to allow OS to reclaim memory after FFmpeg subprocess exit
            import time
            time.sleep(2)

            save_script_artifacts(
                output_dir=config.output_dir,
                base_name=sanitized_title,
                topic=topic,
                title=script_result.title,
                script=script_result.script,
                metadata={
                    "job_id": job_id,
                    "topic": topic,
                    "title": script_result.title,
                    "script_word_count": script_result.word_count,
                    "estimated_duration_seconds": voice_result.estimated_duration_seconds,
                    "gameplay_source": str(render_result.source_video),
                    "segment_start_seconds": render_result.segment_start_seconds,
                    "output_video": str(render_result.output_path),
                },
            )

            generated += 1
            LOGGER.info("Completed job %s successfully", job_id)
        except Exception as exc:  # noqa: BLE001
            failures += 1
            LOGGER.exception("Job %s failed: %s", job_id, exc)

    LOGGER.info(
        "Batch complete. Success: %s | Failed: %s | Requested: %s",
        generated,
        failures,
        count,
    )
    return 0 if generated > 0 else 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate ready-to-upload AI YouTube Shorts videos.",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of videos to generate in this run.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="Logging level, such as INFO or DEBUG.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = AppConfig.from_env(project_root=Path(__file__).resolve().parent)
    configure_logging(config.log_file, args.log_level)

    LOGGER.info("AI Shorts Factory starting")
    return run_batch(config=config, count=args.count)


if __name__ == "__main__":
    raise SystemExit(main())
