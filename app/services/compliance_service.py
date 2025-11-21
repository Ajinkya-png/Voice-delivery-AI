import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class ComplianceService:
    @staticmethod
    def mask_phone(phone: str) -> str:
        """Mask a phone number except last 4 digits."""
        if not phone or len(phone) < 4:
            return "****"
        return "*" * (len(phone) - 4) + phone[-4:]

    @staticmethod
    def record_consent(session_id: str, consent_payload: Dict[str, Any]):
        logger.info(f"Consent recorded for session {session_id}: {consent_payload}")
