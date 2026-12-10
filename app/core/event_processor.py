"""Top-level event processing orchestrator connecting validation, ordering, rules, and banking."""

from typing import Any

from app.banking.analyst import apply_analyst_verdict
from app.banking.ledger import process_money_event
from app.core.event_ordering import EventOrderingCoordinator
from app.core.session_manager import SessionManager
from app.core.validation import (
    ValidationError,
    validate_account_membership,
    validate_event_payload,
)
from app.features.history_manager import record_event_in_history
from app.models.events import MONEY_EVENT_TYPES, EventType, ValidatedEvent
from app.models.responses import build_ack_response
from app.models.session import SessionState
from app.rules.parser import RuleCompileError
from app.rules.rule_manager import update_session_ruleset


class EventProcessor:
    """Processes incoming /decide JSON objects end-to-end."""

    def __init__(self, session_manager: SessionManager | None = None) -> None:
        self.session_manager = session_manager or SessionManager()
        self.coordinator = EventOrderingCoordinator(self._execute_in_order)

    def _execute_in_order(
        self, session: SessionState, event: ValidatedEvent
    ) -> tuple[int, dict[str, Any]]:
        """Execute a validated event inside session.lock in strict seq order."""
        etype = event.type

        if etype == EventType.SESSION_START:
            compile_ok = getattr(session, "_initial_compile_ok", True)
            if not compile_ok:
                return 422, {"error": "COMPILATION_FAILED"}
            record_event_in_history(session, event)
            return 200, build_ack_response()

        if etype == EventType.RULES_UPDATE:
            try:
                update_session_ruleset(session, event.raw["rules"])
            except RuleCompileError:
                return 422, {"error": "COMPILATION_FAILED"}
            record_event_in_history(session, event)
            return 200, build_ack_response()

        if etype == EventType.ANALYST_VERDICT:
            apply_analyst_verdict(
                session,
                ref_seq=event.raw["ref_seq"],
                verdict=event.raw["verdict"],
            )
            record_event_in_history(session, event)
            return 200, build_ack_response()

        if etype.value in MONEY_EVENT_TYPES:
            response = process_money_event(session, event)
            record_event_in_history(session, event)
            return 200, response

        # Remaining non-money events: LOGIN, SIM_SWAP, DEVICE_CHANGE,
        # PASSWORD_RESET, BENEFICIARY_ADD, SESSION_END
        record_event_in_history(session, event)
        return 200, build_ack_response()

    async def process_raw(self, raw_payload: Any) -> tuple[int, dict[str, Any]]:
        """Validate and process one parsed JSON body from POST /decide."""
        try:
            event = validate_event_payload(raw_payload)
        except ValidationError as exc:
            return exc.status_code, {"error": exc.error_code}

        if event.type == EventType.SESSION_START:
            session = await self.session_manager.get_session(event.session_id)
            if session is None:
                if event.seq != 1:
                    return 400, {"error": "INVALID_FIELD"}
                session, _ = await self.session_manager.get_or_create_session_for_start(event)
            return await self.coordinator.submit(session, event)

        session = await self.session_manager.get_session(event.session_id)
        if session is None:
            return 400, {"error": "UNKNOWN_SESSION"}

        try:
            validate_account_membership(event, set(session.accounts.keys()))
        except ValidationError as exc:
            return exc.status_code, {"error": exc.error_code}

        return await self.coordinator.submit(session, event)
