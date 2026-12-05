"""Create local word-timed ASS captions for a normalized 30 fps clip."""

import math
from pathlib import Path
import subprocess
import unicodedata


_ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Arial,42,&H00FFFFFF,&H00FFFFFF,&H00202020,&H70101010,-1,0,0,0,100,100,0,0,4,3,8,2,90,90,280,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ass_time(centiseconds):
    seconds, fraction = divmod(centiseconds, 100)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{fraction:02d}"


def _recognize_words(source, language, model):
    # Optional imports let the non-caption modes run with just Python and FFmpeg.
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except (ImportError, OSError):
        raise ValueError("Local captions require faster-whisper; install the captions dependencies and retry.") from None

    # Passing PCM to faster-whisper avoids PyAV decode/version incompatibilities.
    # Resample against clip time zero, inserting silence if audio starts late.
    try:
        result = subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
            "-f", "mov", "-i", str(source.absolute()), "-map", "0:a:0",
            "-af", "aresample=16000:async=1:first_pts=0", "-ac", "1", "-f", "s16le", "pipe:1",
        ], capture_output=True, check=True)
    except FileNotFoundError:
        raise ValueError("Local captions require FFmpeg on PATH; install it and retry.") from None
    except (OSError, subprocess.CalledProcessError):
        raise ValueError("Could not decode clip audio for captions; choose a readable MP4 with audio.") from None

    if not any(result.stdout):
        return
    audio = np.frombuffer(result.stdout, dtype="<i2").astype(np.float32) / 32768.0
    try:
        recognizer = WhisperModel(model, device="cpu", compute_type="int8")
    except Exception:
        # Dependency exceptions can contain cache paths and remote request details.
        raise ValueError("Could not load the local caption model; check the model name and cache, or allow the initial model download.") from None
    try:
        segments, _ = recognizer.transcribe(
            audio, language=language, word_timestamps=True, vad_filter=True, condition_on_previous_text=False,
        )
        for segment in segments:
            yield from segment.words or ()
    except Exception:
        raise ValueError("Local transcription failed; check the caption language and model and retry.") from None


def _clean_text(text):
    # Keep a leading space when Whisper supplied one; it marks a word boundary.
    text = "".join(" " if ch.isspace() else ch for ch in text
                   if unicodedata.category(ch) not in {"Cc", "Cf", "Cs"} or ch.isspace())
    return " ".join(text.split()) if not text.startswith(" ") else " " + " ".join(text.split())


def _escape_ass(text):
    # libass consumes \\{ and \\} as glyphs. Doubling a backslash is not an
    # escape in libass: break up sequences like \\N with an invisible joiner.
    return text.replace("\\", "\\\u2060").replace("{", r"\{").replace("}", r"\}")


def _cues(words, frames):
    limit = frames * 100 // 30  # ASS timestamps can never express a fractional centisecond.
    phrases = []
    start = end = 0
    text = ""
    for word in words:
        a, b = word.start, word.end
        if a is None or b is None or not (math.isfinite(a) and math.isfinite(b) and a < b):
            continue
        if b <= 0 or a >= frames / 30:
            continue
        token = _clean_text(word.word)
        if not token.strip():
            continue
        a = min(limit - 1, math.floor(max(0, a) * 100 + 1e-8))
        b = max(a + 1, math.ceil(min(frames / 30, b) * 100 - 1e-8))
        b = min(limit, b)
        combined = text + token
        # A regressed/repeated timestamp stays in the current cue rather than
        # starting a new cue before it and reordering the recognized speech.
        if text and a > start and (a - end > 35 or b - start > 220 or len(combined.strip()) > 38
                                   or len(text.split()) >= 5):
            phrases.append((start, end, text))
            text = ""
        if not text:
            start, end, text = a, b, token.lstrip()
        else:
            end, text = max(end, b), combined
    if text:
        phrases.append((start, end, text))

    for i, (start, end, text) in enumerate(phrases):
        if i + 1 < len(phrases):
            end = min(end, phrases[i + 1][0])
        if end > start:
            yield start, end, text


def transcribe(source: Path, workdir: Path, language: str | None, model: str, frames: int) -> int:
    """Write captions.ass and return its number of dialogue cues."""
    if frames < 1:
        raise ValueError("Captions need at least one video frame; choose a longer clip.")
    events = [f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Caption,,0,0,0,,{_escape_ass(text)}\n"
              for start, end, text in _cues(_recognize_words(source, language, model), frames)
              if any(ch.isalnum() for ch in text)]
    if not events:
        raise ValueError("No usable speech for captions; choose a clip with clear speech or check the language.")
    (workdir / "captions.ass").write_text(_ASS_HEADER + "".join(events), encoding="utf-8")
    return len(events)
