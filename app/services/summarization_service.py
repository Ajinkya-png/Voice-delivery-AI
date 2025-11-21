import logging
from typing import List

logger = logging.getLogger(__name__)


class SummarizationService:
    @staticmethod
    def summarize(messages: List[str], max_length: int = 200) -> str:
        if not messages:
            return ""
        joined = " ".join(messages[:5])
        if len(joined) > max_length:
            return joined[:max_length].rsplit(" ", 1)[0] + "..."
        return joined
