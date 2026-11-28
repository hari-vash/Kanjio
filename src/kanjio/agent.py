from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_google_genai import ChatGoogleGenerativeAI

from kanjio.tools import TOOLS
from kanjio.prompts import SYSTEM_PROMPT
from kanjio.schemas import KanjioState
from kanjio.middleware import TurnGuardMiddleware

MODEL_NAME = "gemma-4-26b-a4b-it"

def make_agent(checkpointer=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    model = ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        thinking_level="minimal",
        max_output_tokens=2048,
        timeout=60,
        max_retries=1,
    )

    agent = create_agent(
        model=model,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        state_schema=KanjioState,
        middleware=[TurnGuardMiddleware()],
        checkpointer=checkpointer
    )

    return agent