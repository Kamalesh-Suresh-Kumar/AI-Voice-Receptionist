
from pathlib import Path

import pytest

from app.voice.stt_service import STTService
from app.rag.rag_service import RAGService


PROJECT_ROOT = Path(__file__).resolve().parents[1]
AUDIO_FILE = PROJECT_ROOT / "call_20260819_195003.wav"


@pytest.mark.skipif(
    not AUDIO_FILE.is_file(),
    reason=f"Required test audio file is missing: {AUDIO_FILE}",
)
def test_voice_brain_pipeline():
    # 1. Speech to Text
    stt = STTService(
        model_size="small",
        device="cuda",
        compute_type="float16",
    )

    question = stt.transcribe(AUDIO_FILE)

    assert isinstance(question, str)
    assert question.strip(), "Speech-to-text returned an empty transcript."

    # 2. RAG + Local LLM
    rag = RAGService()
    result = rag.ask(question)

    # 3. Validate final result
    assert isinstance(result, dict)
    assert isinstance(result.get("answer"), str)
    assert result["answer"].strip()
    assert isinstance(result.get("sources"), list)
