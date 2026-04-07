# AI Shorts Factory Bot

An automated bot that generates viral Minecraft storytelling shorts using AI.

## Features
- **AI Script Generation**: Powered by Groq (LLama 3.3).
- **Realistic Voice**: Uses Edge TTS for high-quality narration.
- **Dynamic Subtitles**: Automatically generates and syncs captions.
- **Full Automation**: Renders high-quality 9:16 shorts ready for upload.

## Prerequisites
- **Python 3.10+**
- **FFmpeg**: You must download it manually (see Setup below).
- **Groq API Key**: Get one at [console.groq.com](https://console.groq.com)

## Setup
1. **Clone/Extract** this folder.
2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Download FFmpeg**:
   - Download the FFmpeg essentials/full build from [Gyan.dev](https://www.gyan.dev/ffmpeg/builds/ffmpeg-git-full.7z).
   - Extract the contents and look for the `bin` folder.
   - Copy `ffmpeg.exe`, `ffplay.exe`, and `ffprobe.exe` into the `ffmpeg/` folder in this project (create the folder if it doesn't exist).
4. **Configure Environment**:
   - Rename `.env.example` to `.env`.
   - Open `.env` and paste your `GROQ_API_KEY`.
5. **Add Background Gameplay**:
   - Place your background loop videos (Minecraft, GTA, etc.) in `assets/gameplay/`.
   - **Note**: These videos can be long (e.g., 10-20 minutes). The bot will automatically select and cut out a random segment for each short it generates.

## How to Run
To start the bot, open your terminal/command prompt in the project folder and run:
```bash
python main.py --count 1
```
- **`--count 1`**: Specifies how many videos to generate in one run. You can change `1` to any number (e.g., `--count 5` to make 5 videos).
- **Default**: If you just run `python main.py`, it will generate 1 video.

The bot will pick a random topic, generate a script, create the voiceover, and render the final video into the `final_videos` folder.

## Configuration Tips
You can customize the bot's behavior by editing `config.py` and `.env`.

### 1. Adjusting Video Duration
The duration is controlled by the word count of the script. In `config.py`, find:
- **`min_script_words`** (Default: 100) -> ~30-40 seconds.
- **`max_script_words`** (Default: 180) -> ~60-70 seconds.
*Tip: For YouTube Shorts, keep it under 150 words to stay safely within the 60-second limit.*

### 2. Getting Better Scripts
- **Change Topics**: Edit the `allowed_topics` list in `config.py` to include your own niches (e.g., "Minecraft facts", "Redstone tutorials").
- **Better Model**: If you have access to larger models, update `GROQ_MODEL` in your `.env` file (e.g., `llama-3.3-70b-versatile`).

### 3. Changing the Voice
Open `.env` and change `EDGE_TTS_VOICE`:
- `en-US-BrianNeural` (Male - energetic)
- `en-US-AriaNeural` (Female - professional)
- `en-GB-SoniaNeural` (Female - British)
You can find more voice names in the [Edge TTS documentation](https://github.com/rany2/edge-tts).

### 4. Customizing Subtitles
- Change the `max_words_per_caption` in `main.py` (line 85) to make captions faster or slower.
- Modify font settings in the `SubtitleEngine` if you want a different look.

## How it Works
1. **Topic Selection**: Picks a story category from `config.py`.
2. **Scripting**: Groq AI writes a high-retention storytelling script based on the topic.
3. **Voice**: Edge TTS converts the script to audio with natural intonation.
4. **Subtitles**: The script is timed and formatted into ASS subtitles for a "Alex Hormozi" style look.
5. **Rendering**: FFmpeg crops the gameplay footage and overlays the audio and subtitles.
