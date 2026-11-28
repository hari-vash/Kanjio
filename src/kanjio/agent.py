from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from kanjio.tools import TOOLS
from kanjio.prompts import SYSTEM_PROMPT
from kanjio.schemas import KanjioState

MODEL_NAME = "google_genai:gemma-4-31b-it"

def make_agent(checkpointer=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    agent = create_agent(
        model=MODEL_NAME,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        state_schema=KanjioState,
        # middleware=[],
        checkpointer=checkpointer
    )

    return agent