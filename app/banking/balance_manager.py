"""Account balance operations using strict integer arithmetic."""

from app.models.session import SessionState


def get_available_balance(session: SessionState, account_id: str) -> int:
    """Return the current available balance for account_id."""
    return session.accounts[account_id].available_balance


def credit_account(session: SessionState, account_id: str, amount: int) -> int:
    """Credit positive integer amount to account_id and return new available balance."""
    account = session.accounts[account_id]
    account.available_balance += amount
    return account.available_balance


def debit_account(session: SessionState, account_id: str, amount: int) -> int:
    """Debit positive integer amount from account_id and return new available balance."""
    account = session.accounts[account_id]
    if account.available_balance < amount:
        raise ValueError(
            f"Attempted debit of {amount} exceeding available balance {account.available_balance}"
        )
    account.available_balance -= amount
    return account.available_balance
