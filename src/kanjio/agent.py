from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from kanjio.tools import TOOLS

MODEL_NAME = "google_genai:gemini-3.5-flash-lite"

def make_agent(checkpointer=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    agent = create_agent(
        model=MODEL_NAME,
        tools=TOOLS,
        system_prompt="You are a Japanese kanji tutor. When the learner asks about a kanji, call find_kanji first. If no card exists, call lookup_kanji_facts, draft a card from those facts, and call save_card.",
        checkpointer=checkpointer
    )

    return agent