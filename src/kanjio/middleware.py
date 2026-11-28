from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.messages import AIMessage, ToolMessage
from langchain.tools.tool_node import ToolCallRequest
from langgraph.runtime import Runtime
from langgraph.types import Command

from kanjio.schemas import KanjioState

PENDING_ONLY_TOOLS = frozenset({"save_card", "discard_card"})


def _get_tool_name(tool: Any) -> str | None:
    if isinstance(tool, dict):
        return tool.get("name") or tool.get("function", {}).get("name")
    return getattr(tool, "name", None)


class TurnGuardMiddleware(AgentMiddleware):
    state_schema = KanjioState

    def before_agent(self, state: KanjioState, runtime: Runtime) -> dict[str, Any]:
        return {
            "drafted_this_turn": False,
            "read_card": None,
        }

    def wrap_tool_call(self,request: ToolCallRequest,handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]]) -> ToolMessage | Command[Any]:
        if request.tool_call["name"] != "save_card":
            return handler(request)

        state = request.state
        drafted_this_turn = bool(state.get("drafted_this_turn", False))

        messages = state.get("messages") or []
        same_batch_build = False
        if messages and isinstance(messages[-1], AIMessage):
            same_batch_build = any(tc.get("name") == "build_card" for tc in (messages[-1].tool_calls or []))

        if drafted_this_turn or same_batch_build:
            return ToolMessage(
                content=(
                    "STATUS: BLOCKED_SAME_TURN | Draft was just created or updated on this turn.\n"
                    "NEXT STEP: Stop calling tools now. Ask the learner to review the displayed "
                    "draft and confirm before saving."
                ),
                tool_call_id=request.tool_call["id"],
            )

        return handler(request)

    def wrap_model_call(self,request: ModelRequest,handler: Callable[[ModelRequest], ModelResponse]) -> ModelResponse:
        state = request.state
        has_pending = bool(state.get("pending_card"))
        drafted_this_turn = bool(state.get("drafted_this_turn", False))

        if not has_pending or drafted_this_turn:
            filtered_tools = [t for t in request.tools if _get_tool_name(t) not in PENDING_ONLY_TOOLS]
            return handler(request.override(tools=filtered_tools))

        return handler(request)