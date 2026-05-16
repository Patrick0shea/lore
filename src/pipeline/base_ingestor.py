from abc import ABC, abstractmethod
from pathlib import Path

from src.models.raw_message import RawMessage


class BaseIngestor(ABC):
    """Interface for all source-specific ingestors.

    Adding a new source (Teams, email) requires implementing this class only.
    No changes to the CLI, storage layer, or downstream pipeline are needed.
    """

    @abstractmethod
    def ingest(self, source: Path) -> list[RawMessage]:
        """Parse source file and return normalized RawMessage records.

        Args:
            source: Path to the source file (e.g., a Slack channel day JSON).

        Returns:
            List of normalized RawMessage instances. Returns empty list if
            the source contains no human messages after bot/system filtering.
        """
        ...
