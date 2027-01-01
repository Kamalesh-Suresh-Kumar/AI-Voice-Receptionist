import pytest
from app.voice.conversation_service import ConversationService


def test_sessions_are_isolated():
    memory = ConversationService(max_turns=3)
    memory.start_session("call-a")
    memory.start_session("call-b")
    memory.add_turn("call-a", "My name is Sam", "Hello Sam")
    assert memory.get_history("call-a") == [
        {"role": "user", "content": "My name is Sam"},
        {"role": "assistant", "content": "Hello Sam"},
    ]
    assert memory.get_history("call-b") == []


def test_history_is_bounded_by_turn_pairs():
    memory = ConversationService(max_turns=2)
    memory.start_session("call-a")
    for n in range(1, 4):
        memory.add_turn("call-a", f"Q{n}", f"A{n}")
    assert memory.get_history("call-a") == [
        {"role": "user", "content": "Q2"},
        {"role": "assistant", "content": "A2"},
        {"role": "user", "content": "Q3"},
        {"role": "assistant", "content": "A3"},
    ]


def test_clear_does_not_recreate_session():
    memory = ConversationService()
    memory.start_session("call-a")
    memory.clear_session("call-a")
    assert memory.get_history("call-a") == []
    assert memory.add_turn("call-a", "Q", "A") is False


def test_invalid_session_id_is_rejected():
    with pytest.raises(ValueError):
        ConversationService().start_session("")
