import json
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from app.config import settings

SCORE_PROMPT = """Given this conversation turn and proposed memory, score 0.0–1.0.
Respond ONLY with JSON: {"score": float, "reason": "one sentence"}

Scoring:
  +0.4 if this is a genuine decision, preference, or fact (not small talk)
  +0.3 if it is specific and actionable
  +0.2 if it is novel (not obvious common knowledge)
  +0.1 if the source context is clear
  -0.3 if it sounds like filler, greeting, or irrelevant chat"""


class ConfidenceScorer:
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

    async def score(
        self,
        conversation_turn: str,
        proposed_title: str,
        proposed_content: str,
    ) -> tuple[float, str]:
        try:
            prompt = (
                f"conversation_turn:\n{conversation_turn}\n\n"
                f"proposed_memory_title: {proposed_title}\n"
                f"proposed_content:\n{proposed_content}"
            )
            response = await self.llm.ainvoke([
                SystemMessage(content=SCORE_PROMPT),
                HumanMessage(content=prompt),
            ])
            clean_json = response.content.strip()
            if clean_json.startswith("```json"):
                clean_json = clean_json[7:]
            if clean_json.endswith("```"):
                clean_json = clean_json[:-3]
            data = json.loads(clean_json.strip())
            score = max(0.0, min(1.0, float(data["score"])))
            return score, data.get("reason", "")
        except Exception:
            return 0.5, "Scoring failed — using default"


confidence_scorer = ConfidenceScorer()
