from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

try:
    from kafka import KafkaProducer
except ImportError:  # pragma: no cover
    KafkaProducer = None  # type: ignore


@dataclass
class TransactionProducer:
    """
    Kafka-style producer wrapper.

    If Kafka dependencies are unavailable, it falls back to an in-memory queue.
    """

    bootstrap_servers: Optional[str] = None
    _producer: Any = field(default=None, init=False)
    _memory_buffer: list[Dict[str, Any]] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        if KafkaProducer is not None and self.bootstrap_servers:
            self._producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda value: value.encode("utf-8"),
            )

    def produce(self, topic: str, payload: Dict[str, Any]) -> None:
        if self._producer is not None:
            self._producer.send(topic, value=str(payload))
            self._producer.flush()
            return
        self._memory_buffer.append(payload)

    def get_buffered_messages(self) -> list[Dict[str, Any]]:
        return list(self._memory_buffer)
