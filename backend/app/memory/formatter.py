import json
from dataclasses import dataclass
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings


@dataclass
class FormattedMemory:
    canonical_summary: str
    storage_format: str  # summary | json | key_value
    formatted_content: str


SYSTEM_PROMPT = """You are a memory formatter for an Executive AI system.
Given raw conversation content and its memory class, produce ONLY this JSON
(no markdown, no explanation):
{
  "canonical_summary": "2-4 sentence plain English summary always suitable for display",
  "storage_format": "summary" | "json" | "key_value",
  "formatted_content": "<content in the chosen format>"
}

Format guide:
  personal, session → storage_format: "summary" (narrative prose)
  project → storage_format: "json"
    keys: objective, decisions, stakeholders, next_steps, risks
  task → storage_format: "json"
    keys: task_title, assigned_to, due_date, status, dependencies, notes
  org → storage_format: "key_value"
    format: rule_name: rule_text (one per line)
  external_research → storage_format: "key_value"
    format: source: finding (one per line)"""


class MemoryFormatter:
    def __init__(self):
        self._llm = None

    @property
    def llm(self):
        if self._llm is None:
            self._llm = AzureChatOpenAI(
                azure_endpoint=settings.azure_openai_endpoint,
                azure_deployment=settings.azure_openai_full_deployment,
                api_version=settings.azure_openai_api_version,
                api_key=settings.azure_openai_api_key,
                temperature=1.0,
            )
        return self._llm

    async def format(self, memory_class: str, raw_content: str) -> FormattedMemory:
        try:
            response = await self.llm.ainvoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(
                    content=f"memory_class: {memory_class}\n\nraw_content:\n{raw_content}"
                ),
            ])
            data = json.loads(response.content)
            fc = data["formatted_content"]
            return FormattedMemory(
                canonical_summary=data["canonical_summary"],
                storage_format=data["storage_format"],
                formatted_content=fc if isinstance(fc, str) else json.dumps(fc),
            )
        except Exception:
            # Graceful fallback — never leave a memory without formatting
            return FormattedMemory(
                canonical_summary=raw_content[:300],
                storage_format="summary",
                formatted_content=raw_content,
            )


memory_formatter = MemoryFormatter()
