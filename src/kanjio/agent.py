from contextlib import contextmanager
from pathlib import Path
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents.middleware import ModelFallbackMiddleware

from kanjio.tools import TOOLS
from kanjio.prompts import SYSTEM_PROMPT
from kanjio.schemas import KanjioState
from kanjio.middleware import TurnGuardMiddleware
from kanjio.paths import checkpoints_path

PRIMARY_MODEL_NAME = "gemma-4-26b-a4b-it"
FALLBACK_MODEL_NAME = "gemini-3.5-flash-lite"

@contextmanager
def open_agent(db_path: Path | None = None):
    path = db_path or checkpoints_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with SqliteSaver.from_conn_string(str(path)) as checkpointer:
        checkpointer.setup()
        yield make_agent(checkpointer=checkpointer)


def make_agent(checkpointer=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    model = ChatGoogleGenerativeAI(
        model=PRIMARY_MODEL_NAME,
        thinking_level="minimal",
        max_output_tokens=2048,
        timeout=60,
        max_retries=1,
    )

    fallback_model = ChatGoogleGenerativeAI(
        model=FALLBACK_MODEL_NAME,
        max_output_tokens=2048,
        timeout=60,
        max_retries=2,
    )

    agent = create_agent(
        model=model,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        state_schema=KanjioState,
        middleware=[TurnGuardMiddleware(),ModelFallbackMiddleware(fallback_model)],
        checkpointer=checkpointer
    )

    return agent