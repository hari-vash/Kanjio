from contextlib import contextmanager
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from kanjio.config import KanjioConfig, load_config
from kanjio.middleware import TurnGuardMiddleware
from kanjio.paths import checkpoints_path
from kanjio.prompts import SYSTEM_PROMPT
from kanjio.schemas import KanjioState
from kanjio.tools import TOOLS

PRIMARY_MODEL_NAME = "gemma-4-26b-a4b-it"
FALLBACK_MODEL_NAME = "gemini-3.5-flash-lite"


def _build_chat_model(model_name: str, *, max_retries: int) -> ChatGoogleGenerativeAI:
    kwargs: dict[str, Any] = {
        "model": model_name,
        "max_output_tokens": 2048,
        "timeout": 60,
        "max_retries": max_retries,
    }
    if model_name.startswith("gemma-4"):
        kwargs["thinking_level"] = "minimal"
    return ChatGoogleGenerativeAI(**kwargs)


@contextmanager
def open_agent(db_path: Path | None = None, config: KanjioConfig | None = None):
    cfg = config if config is not None else load_config()
    path = db_path or checkpoints_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with SqliteSaver.from_conn_string(str(path)) as checkpointer:
        checkpointer.setup()
        yield make_agent(
            checkpointer=checkpointer,
            primary_model=cfg.primary_model,
            fallback_model=cfg.fallback_model,
        )


def make_agent(checkpointer=None,*,primary_model: str | None = None,fallback_model: str | None = None):
    if checkpointer is None:
        checkpointer = InMemorySaver()

    primary_name = primary_model or PRIMARY_MODEL_NAME
    fallback_name = fallback_model or FALLBACK_MODEL_NAME

    model = _build_chat_model(primary_name, max_retries=1)
    fallback = _build_chat_model(fallback_name, max_retries=2)

    return create_agent(
        model=model,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        state_schema=KanjioState,
        middleware=[TurnGuardMiddleware(), ModelFallbackMiddleware(fallback)],
        checkpointer=checkpointer,
    )