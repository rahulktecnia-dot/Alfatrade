from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.audit import write_audit
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.security import encrypt_secret
from app.llm.gateway import resolve_provider_api_key
from app.llm.providers import DEFAULT_MODELS, get_provider_adapter
from app.models.db import ProviderKey

router = APIRouter(prefix="/api/settings", tags=["settings"])

SUPPORTED_PROVIDERS = ("anthropic", "gemini", "openai", "deepseek")


class ProviderUpdateRequest(BaseModel):
    api_key: str = Field(min_length=6)
    default_model: str | None = None


class ProviderStatusOut(BaseModel):
    provider: str
    configured: bool
    source: Literal["db", "env", "none"]
    default_model: str
    status: str


@router.get("/providers", response_model=list[ProviderStatusOut])
def list_providers(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ProviderStatusOut]:
    """Return masked provider status (keys are never returned to frontend)."""
    env_keys = {
        "anthropic": settings.anthropic_api_key,
        "gemini": settings.google_api_key,
        "openai": settings.openai_api_key,
        "deepseek": settings.deepseek_api_key,
    }
    result: list[ProviderStatusOut] = []
    for prov in SUPPORTED_PROVIDERS:
        row = db.get(ProviderKey, prov)
        if row is not None and row.encrypted_key:
            result.append(
                ProviderStatusOut(
                    provider=prov,
                    configured=True,
                    source="db",
                    default_model=row.default_model or DEFAULT_MODELS[prov],
                    status=row.status,
                )
            )
        elif env_keys.get(prov):
            result.append(
                ProviderStatusOut(
                    provider=prov,
                    configured=True,
                    source="env",
                    default_model=DEFAULT_MODELS[prov],
                    status="env_configured",
                )
            )
        else:
            result.append(
                ProviderStatusOut(
                    provider=prov,
                    configured=False,
                    source="none",
                    default_model=DEFAULT_MODELS[prov],
                    status="unconfigured",
                )
            )
    return result


@router.put("/providers/{provider}", response_model=ProviderStatusOut)
def update_provider_key(
    provider: str,
    payload: ProviderUpdateRequest,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProviderStatusOut:
    """Encrypt and store an LLM provider API key."""
    prov = provider.lower().strip()
    if prov not in SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported provider")

    encrypted = encrypt_secret(payload.api_key.strip(), settings=settings)
    model = payload.default_model or DEFAULT_MODELS[prov]
    row = db.get(ProviderKey, prov)
    if row is None:
        row = ProviderKey(
            provider=prov,
            encrypted_key=encrypted,
            default_model=model,
            status="saved",
        )
        db.add(row)
    else:
        row.encrypted_key = encrypted
        row.default_model = model
        row.status = "saved"

    write_audit(
        db,
        actor=current_user,
        action="settings.provider_updated",
        details={"provider": prov, "default_model": model},
    )
    db.commit()
    return ProviderStatusOut(
        provider=prov,
        configured=True,
        source="db",
        default_model=model,
        status="saved",
    )


@router.post("/providers/{provider}/test")
async def test_provider_connection(
    provider: str,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Send a minimal health prompt to verify a provider API key."""
    prov = provider.lower().strip()
    if prov not in SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported provider")

    api_key = resolve_provider_api_key(prov, db=db, settings=settings)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No API key configured for {prov}",
        )

    row = db.get(ProviderKey, prov)
    model = (row.default_model if row and row.default_model else None) or DEFAULT_MODELS[prov]
    adapter = get_provider_adapter(prov)
    try:
        await adapter.complete(
            messages=[{"role": "user", "content": 'Return JSON: {"ok": true}'}],
            model=model,
            api_key=api_key,
            temperature=0.0,
            timeout=15,
        )
        if row is not None:
            row.status = "ok"
            db.commit()
        write_audit(db, actor=current_user, action="settings.provider_tested", details={"provider": prov, "status": "ok"})
        db.commit()
        return {"provider": prov, "status": "ok"}
    except Exception as exc:
        if row is not None:
            row.status = "failed"
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Provider test failed: {exc}",
        ) from exc
