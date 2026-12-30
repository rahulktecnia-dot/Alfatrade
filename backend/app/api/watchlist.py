from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.audit import write_audit
from app.core.db import get_db
from app.data.instruments import instrument_store
from app.models.db import Watchlist
from app.models.schemas import WatchlistItemCreate, WatchlistItemOut

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[WatchlistItemOut])
def list_watchlist(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WatchlistItemOut]:
    rows = db.scalars(select(Watchlist).where(Watchlist.active.is_(True)).order_by(Watchlist.id)).all()
    return [
        WatchlistItemOut(
            id=r.id,
            exchange=r.exchange,
            tradingsymbol=r.tradingsymbol,
            instrument_token=r.instrument_token,
            segment=r.segment,
            active=r.active,
        )
        for r in rows
    ]


@router.post("", response_model=WatchlistItemOut, status_code=status.HTTP_201_CREATED)
def add_watchlist_item(
    payload: WatchlistItemCreate,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistItemOut:
    symbol = payload.tradingsymbol.upper().strip()
    existing = db.scalar(
        select(Watchlist).where(
            Watchlist.exchange == payload.exchange,
            Watchlist.tradingsymbol == symbol,
        )
    )
    if existing is not None:
        if not existing.active:
            existing.active = True
            db.commit()
            db.refresh(existing)
        return WatchlistItemOut(
            id=existing.id,
            exchange=existing.exchange,
            tradingsymbol=existing.tradingsymbol,
            instrument_token=existing.instrument_token,
            segment=existing.segment,
            active=existing.active,
        )

    info = instrument_store.get_by_symbol(payload.exchange, symbol)
    token = payload.instrument_token or (info.instrument_token if info else None)
    segment = payload.segment or (info.segment if info else None)

    item = Watchlist(
        exchange=payload.exchange,
        tradingsymbol=symbol,
        instrument_token=token,
        segment=segment,
        active=True,
    )
    db.add(item)
    write_audit(
        db,
        actor=current_user,
        action="watchlist.added",
        details={"exchange": payload.exchange, "tradingsymbol": symbol},
    )
    db.commit()
    db.refresh(item)
    return WatchlistItemOut(
        id=item.id,
        exchange=item.exchange,
        tradingsymbol=item.tradingsymbol,
        instrument_token=item.instrument_token,
        segment=item.segment,
        active=item.active,
    )


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_watchlist_item(
    item_id: int,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    item = db.get(Watchlist, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist item not found")
    item.active = False
    write_audit(
        db,
        actor=current_user,
        action="watchlist.removed",
        details={"id": item_id, "tradingsymbol": item.tradingsymbol},
    )
    db.commit()
