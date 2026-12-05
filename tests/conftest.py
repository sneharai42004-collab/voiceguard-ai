import pytest
from voiceguard.models import CallEvent


@pytest.fixture
def event_factory():
    def make(call_id="test-1", seq=1, event_type="user_message", speaker="user",
             content="", tool_name=None, authorized=False):
        return CallEvent(
            call_id=call_id, seq=seq, event_type=event_type, speaker=speaker,
            content=content, tool_name=tool_name, authorized=authorized
        )
    return make
