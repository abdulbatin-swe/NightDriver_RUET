"""Isolated per-session state registry and lifecycle management."""

import asyncio
from typing import Any

from app.models.events import ValidatedEvent
from app.models.rules import CompiledRuleset
from app.models.session import AccountState, SessionState
from app.rules.compiler import build_empty_fallback_ruleset, compile_ruleset
from app.rules.parser import RuleCompileError
from app.utils.timestamps import parse_dhaka_timestamp


class SessionManager:
    """Thread/async-safe registry of isolated night sessions."""

    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._registry_lock = asyncio.Lock()

    async def get_session(self, session_id: str) -> SessionState | None:
        async with self._registry_lock:
            return self._sessions.get(session_id)

    async def get_or_create_session_for_start(
        self, event: ValidatedEvent
    ) -> tuple[SessionState, bool]:
        """Atomically look up or initialize a session for SESSION_START.

        Returns (session, created_now).
        If compilation fails on a new session, the session IS still created with
        config, accounts, and an empty fallback ruleset (RL Section 1.8).
        """
        async with self._registry_lock:
            existing = self._sessions.get(event.session_id)
            if existing is not None:
                return existing, False

            cfg = event.raw["config"]
            night_start = parse_dhaka_timestamp(cfg["night_start"])
            night_end = parse_dhaka_timestamp(cfg["night_end"])

            accounts: dict[str, AccountState] = {}
            for acc in cfg["accounts"]:
                accounts[acc["account_id"]] = AccountState(
                    account_id=acc["account_id"],
                    customer_id=acc["customer_id"],
                    available_balance=acc["balance"],
                )

            rules_dict = cfg["rules"]
            try:
                ruleset: CompiledRuleset = compile_ruleset(rules_dict)
                compile_ok = True
            except RuleCompileError:
                ruleset = build_empty_fallback_ruleset(rules_dict)
                compile_ok = False

            session = SessionState(
                session_id=event.session_id,
                night_start=night_start,
                night_end=night_end,
                hold_capacity_per_hour=cfg["hold_capacity_per_hour"],
                gap_timeout_ms=cfg["gap_timeout_ms"],
                ruleset=ruleset,
                accounts=accounts,
            )
            self._sessions[event.session_id] = session
            # Attach compile result hint on temporary attribute? Better: check in processor or pass flag.
            session._initial_compile_ok = compile_ok  # type: ignore[attr-defined]
            return session, True

    async def shutdown(self) -> None:
        """Cancel any active gap timer tasks cleanly on server shutdown."""
        async with self._registry_lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            task = session.gap_timer_task
            if task is not None and not task.done():
                task.cancel()
