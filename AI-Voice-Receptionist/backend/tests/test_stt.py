
from pathlib import Path

import pytest

from app.voice.stt_service import STTService


PROJECT_ROOT = Path(__file__).resolve().parents[1]
AUDIO_FILE = PROJECT_ROOT / "call_20260825_091706.wav"


@pytest.mark.skipif(
    not AUDIO_FILE.is_file(),
    reason=f"Required test audio file is missing: {AUDIO_FILE}",
)
def test_speech_to_text():
    stt = STTService(
        model_size="small",
        device="cuda",
        compute_type="float16",
    )

    transcript = stt.transcribe(AUDIO_FILE)

    assert isinstance(transcript, str)
    assert transcript.strip(), "Speech-to-text returned an empty transcript."
