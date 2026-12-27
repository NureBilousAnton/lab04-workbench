import json
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field


class ScriptedLlm(BaseLlm):
    """Answers from a script: {fragment of the agent's instruction: [replies]}.

    The last reply repeats. Agents are told apart by their instructions, so the order
    of parallel calls does not matter.
    """

    script: dict[str, list[dict]]
    calls: list[str] = Field(default_factory=list)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction)
        marker = next(marker for marker in self.script if marker in instruction)
        self.calls.append(marker)

        replies = self.script[marker]
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        part = types.Part(text=json.dumps(reply, ensure_ascii=False))

        yield LlmResponse(content=types.Content(role="model", parts=[part]))


class SearchingLlm(BaseLlm):
    """Searches the knowledge base for the question itself, then gives a fixed answer."""

    answer: str

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1].parts[0]
        if last.function_response:
            part = types.Part(text=self.answer)
        else:
            call = types.FunctionCall(name="search_knowledge", args={"query": last.text})
            part = types.Part(function_call=call)

        yield LlmResponse(content=types.Content(role="model", parts=[part]))
