import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass

from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

APP_NAME = "workbench"

OnEvent = Callable[[dict], None]


@dataclass(frozen=True)
class RunResult:
    state: dict
    trace: list[dict]
    text: str
    tool_outputs: list[str]
    llm_calls: int
    tokens: int
    seconds: float


async def run_agent_async(agent, message: str, on_event: OnEvent) -> RunResult:
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id="user")
    content = types.Content(role="user", parts=[types.Part(text=message)])

    trace, tool_outputs = [], []
    text, llm_calls, tokens = "", 0, 0
    started = time.perf_counter()

    async for event in runner.run_async(user_id="user", session_id=session.id, new_message=content):
        parts = event.content.parts or [] if event.content else []
        event_text = "".join(part.text or "" for part in parts)
        text = event_text or text

        for part in parts:
            if part.function_response:
                tool_outputs.append(str(part.function_response.response.get("result", "")))

        # Function nodes speak in the name of the graph, tool results have no text.
        from_graph = isinstance(agent, Workflow) and event.author == agent.name
        calls_tool = any(part.function_call for part in parts)
        if not from_graph and event.author != "user" and (event_text or calls_tool):
            llm_calls += 1
        if event.usage_metadata:
            tokens += event.usage_metadata.total_token_count or 0

        node = event.node_info.path.split("/")[-1].split("@")[0] if event.node_info else ""
        record = {"node": node or event.author, "route": event.actions.route}
        trace.append(record)
        on_event(record)

    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="user", session_id=session.id
    )

    return RunResult(
        state=dict(session.state),
        trace=trace,
        text=text,
        tool_outputs=tool_outputs,
        llm_calls=llm_calls,
        tokens=tokens,
        seconds=round(time.perf_counter() - started, 2),
    )


def run_agent(agent, message: str, on_event: OnEvent = lambda record: None) -> RunResult:
    return asyncio.run(run_agent_async(agent, message, on_event))
