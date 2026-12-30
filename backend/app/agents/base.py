import json
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.llm.gateway import LLMOutputError, generate
from app.llm.providers import LLMProviderAdapter
from app.models.db import AgentConfig
from app.models.schemas import AgentOutput

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def sanitize_untrusted_text(texts: list[str]) -> str:
    """Wrap external news/web text in strict delimiters and neutralize nested tags."""
    cleaned = [
        t.replace("<UNTRUSTED_TEXT>", "[TAG]").replace("</UNTRUSTED_TEXT>", "[/TAG]")
        for t in texts
        if t.strip()
    ]
    return "\n".join(f"- {line}" for line in cleaned) if cleaned else "None"


class BaseAgent:
    """Stateless AI agent worker backed by versioned prompts and the LLM Gateway."""

    agent_name: str = "base_agent"
    prompt_file: str = "market_analyst.md"
    default_provider: str = "gemini"
    default_model: str | None = None

    def load_prompt(self, version: str = "v1") -> str:
        path = PROMPTS_DIR / version / self.prompt_file
        return path.read_text(encoding="utf-8")

    def build_messages(
        self,
        context: dict[str, Any],
        data: dict[str, Any],
        untrusted_texts: list[str] | None = None,
        prompt_version: str = "v1",
        schema_hint: dict[str, Any] | None = None,
    ) -> list[dict[str, str]]:
        system_prompt = self.load_prompt(version=prompt_version)
        if schema_hint is not None:
            system_prompt += f"\n\nJSON Schema:\n{json.dumps(schema_hint)}"

        user_prompt = (
            f"<CONTEXT>\n{json.dumps(context, default=str)}\n</CONTEXT>\n"
            f"<DATA>\n{json.dumps(data, default=str)}\n</DATA>\n"
            f"<UNTRUSTED_TEXT>\n{sanitize_untrusted_text(untrusted_texts or [])}\n</UNTRUSTED_TEXT>"
        )
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def resolve_config(self, db: Session | None) -> tuple[str, str | None, float, bool, str]:
        if db is not None:
            cfg = db.get(AgentConfig, self.agent_name)
            if cfg is not None:
                return (
                    cfg.provider or self.default_provider,
                    cfg.model or self.default_model,
                    cfg.temperature,
                    cfg.enabled,
                    cfg.prompt_version,
                )
        return (self.default_provider, self.default_model, 0.2, True, "v1")

    async def run(
        self,
        instrument: str,
        context: dict[str, Any],
        data: dict[str, Any],
        untrusted_texts: list[str] | None = None,
        run_id: uuid.UUID | None = None,
        db: Session | None = None,
        settings: Settings | None = None,
        fallback_chain: list[tuple[str, str | None]] | None = None,
        adapter_overrides: dict[str, LLMProviderAdapter] | None = None,
    ) -> AgentOutput:
        effective_run_id = run_id or uuid.uuid4()
        provider, model, temperature, enabled, prompt_version = self.resolve_config(db)
        if not enabled:
            return AgentOutput(
                agent=self.agent_name,
                run_id=effective_run_id,
                instrument=instrument,
                verdict="NO_TRADE",
                confidence=0.0,
                key_points=["Agent disabled in config"],
                data_used=[],
                warnings=["agent_disabled"],
            )

        messages = self.build_messages(
            context=context,
            data=data,
            untrusted_texts=untrusted_texts,
            prompt_version=prompt_version,
            schema_hint=AgentOutput.model_json_schema(),
        )
        try:
            return await generate(
                agent=self.agent_name,
                messages=messages,
                schema=AgentOutput,
                provider=provider,
                model=model,
                temperature=temperature,
                fallback_chain=fallback_chain,
                db=db,
                settings=settings,
                run_id=effective_run_id,
                adapter_overrides=adapter_overrides,
            )
        except LLMOutputError as exc:
            return AgentOutput(
                agent=self.agent_name,
                run_id=effective_run_id,
                instrument=instrument,
                verdict="NO_TRADE",
                confidence=0.0,
                key_points=["Failed closed due to LLM output/provider error"],
                data_used=[],
                warnings=[str(exc)],
            )
