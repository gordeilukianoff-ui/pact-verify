"""Require both a strict majority and evidence in a two-period statement."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from .core import Prediction, Result, _cents, verify


@dataclass(frozen=True)
class PanelResult:
    result: Result
    size: int
    required: int
    votes: int
    abstained: int
    candidate_cents: int | None

    def to_dict(self) -> dict:
        return asdict(self)


def verify_panel(
    document: str, replies: Mapping[str, str | None], *, required: int | None = None
) -> PanelResult:
    """Verify a CURRENT USD payout. Use one key per voter, None for missing replies.

    By default require unanimity. Invalid replies never lower the threshold.
    Keys identify voters, not independent observations. The caller must supply
    the full roster and ensure each source appears only once.
    """
    if not isinstance(replies, Mapping) or not 2 <= len(replies) <= 128:
        raise ValueError("Supply a panel of 2 to 128 voters")
    size = len(replies)
    if required is None:
        required = size
    if type(required) is not int or not size // 2 < required <= size:
        raise ValueError("Require a strict majority of the full panel")
    counts: Counter[int] = Counter()
    seen = set()
    for name, raw in replies.items():
        if (
            not isinstance(name, str)
            or not name.strip()
            or name.strip().casefold() in seen
        ):
            raise ValueError("Voter names must be nonempty and distinct")
        seen.add(name.strip().casefold())
        if not isinstance(raw, str) or len(raw) > 64:
            continue
        amount = _cents(raw.strip().removeprefix("$").lstrip())
        if amount is not None:
            counts[amount] += 1
    abstained = size - sum(counts.values())
    votes = max(counts.values(), default=0)
    if votes < required:
        return PanelResult(
            Result("review", "no_quorum"), size, required, votes, abstained, None
        )
    winner = next(n for n in counts if counts[n] == votes)
    amount_text = f"{winner // 100}.{winner % 100:02d}"
    return PanelResult(
        verify(document, Prediction(amount_text, "USD")),
        size,
        required,
        votes,
        abstained,
        winner,
    )
