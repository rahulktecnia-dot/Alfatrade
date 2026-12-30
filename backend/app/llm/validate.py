import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.DOTALL)


def extract_json_payload(raw_text: str) -> str:
    """Strip optional markdown code fences and locate JSON object."""
    cleaned = _CODE_FENCE_RE.sub("", raw_text.strip()).strip()
    if cleaned.startswith("{") and cleaned.endswith("}"):
        return cleaned
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def parse_and_validate(raw_text: str, schema: type[T]) -> T:
    """Parse raw LLM text as JSON and validate against a Pydantic schema."""
    payload = extract_json_payload(raw_text)
    data = json.loads(payload)
    return schema.model_validate(data)


def build_repair_prompt(raw_text: str, error: Exception, schema: type[BaseModel]) -> str:
    """Construct a single-shot repair instruction for invalid JSON/schema output."""
    return (
        "Your previous response failed JSON/schema validation.\n"
        f"Error: {error}\n"
        f"Required JSON schema: {json.dumps(schema.model_json_schema())}\n"
        "Return ONLY valid JSON matching the schema. Do not include markdown or prose.\n"
        f"Previous output:\n{raw_text[:1500]}"
    )


__all__ = ["ValidationError", "build_repair_prompt", "extract_json_payload", "parse_and_validate"]
