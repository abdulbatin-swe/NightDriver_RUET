"""Account freeze state management."""

from app.models.session import SessionState


def is_frozen(session: SessionState, account_id: str) -> bool:
    """Return True if account_id is frozen for the remainder of the night."""
    return session.accounts[account_id].frozen


def freeze_account(session: SessionState, account_id: str) -> None:
    """Freeze account_id permanently for the remainder of the night."""
    session.accounts[account_id].frozen = True
