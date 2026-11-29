import pytest
from langchain.messages import HumanMessage

from kanjio.agent import open_agent
from kanjio.paths import checkpoints_path


@pytest.fixture(autouse=True)
def dummy_api_key(monkeypatch):
    """ChatGoogleGenerativeAI validates key presence at init even without network calls."""
    monkeypatch.setenv("GOOGLE_API_KEY", "test-dummy-key")


def test_open_agent_creates_default_checkpoints_db():
    expected = checkpoints_path()
    assert not expected.exists()

    with open_agent() as agent:
        snapshot = agent.get_state({"configurable": {"thread_id": "fresh-thread"}})
        assert snapshot.values == {}

    assert expected.exists()


def test_open_agent_persists_state_across_restarts(tmp_path, sample_card, sample_facts):
    cp_db = tmp_path / "nested" / "checkpoints.db"
    config = {"configurable": {"thread_id": "session-1"}}

    with open_agent(db_path=cp_db) as agent_first:
        agent_first.update_state(
            config,
            {
                "messages": [HumanMessage(content="teach me 木")],
                "pending_card": sample_card.model_dump(),
                "kanji_facts": sample_facts.model_dump(),
                "drafted_this_turn": True,
            },
        )

    assert cp_db.exists()

    with open_agent(db_path=cp_db) as agent_reopened:
        snapshot = agent_reopened.get_state(config)

    assert snapshot.values["pending_card"] == sample_card.model_dump()
    assert snapshot.values["kanji_facts"] == sample_facts.model_dump()
    assert snapshot.values["drafted_this_turn"] is True
    assert len(snapshot.values["messages"]) == 1
    assert snapshot.values["messages"][0].content == "teach me 木"


def test_open_agent_isolates_separate_threads(tmp_path, sample_card):
    cp_db = tmp_path / "checkpoints.db"
    cfg_a = {"configurable": {"thread_id": "thread-a"}}
    cfg_b = {"configurable": {"thread_id": "thread-b"}}

    with open_agent(db_path=cp_db) as agent:
        agent.update_state(cfg_a, {"pending_card": sample_card.model_dump()})

    with open_agent(db_path=cp_db) as agent:
        snap_a = agent.get_state(cfg_a)
        snap_b = agent.get_state(cfg_b)

    assert snap_a.values["pending_card"] == sample_card.model_dump()
    assert snap_b.values.get("pending_card") is None