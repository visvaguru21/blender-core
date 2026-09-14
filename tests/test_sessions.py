import os
import pytest
import json
import asyncio
from blender_core.paramacraft.sessions import BridgeSession, SessionMetadata, SessionCommand, SessionPlayer, SessionRecorder

@pytest.fixture
def sample_session():
    metadata = SessionMetadata(name="Test Session")
    session = BridgeSession(metadata=metadata)
    session.commands.append(
        SessionCommand(
            tool="generate",
            arguments={"template_id": "desk_organizer", "parameters": {"compartments_x": 2}},
            description="Generate a desk organizer"
        )
    )
    return session

def test_session_serialization(sample_session, tmp_path):
    file_path = tmp_path / "session.json"
    sample_session.save(str(file_path))
    assert file_path.exists()
    
    loaded = BridgeSession.load(str(file_path))
    assert loaded.metadata.name == "Test Session"
    assert len(loaded.commands) == 1
    assert loaded.commands[0].tool == "generate"
    assert loaded.commands[0].arguments["template_id"] == "desk_organizer"

def test_session_player(sample_session):
    player = SessionPlayer()
    
    # We must run it with asyncio
    loop = asyncio.get_event_loop()
    loop.run_until_complete(player.play(sample_session))
    
    # If it completed without raising, it was successful.
