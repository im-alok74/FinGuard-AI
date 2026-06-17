from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

try:
    from kafka import KafkaConsumer
except ImportError:  # pragma: no cover
    KafkaConsumer = None  # type: ignore


@dataclass
class TransactionConsumer:
    """
    Kafka-style consumer wrapper.

    In environments without Kafka, it falls back to reading from an in-memory buffer.
    """

    bootstrap_servers: Optional[str] = None
    topic: str = "transactions"
    _consumer: Any = field(default=None, init=False)
    _buffer: list[Dict[str, Any]] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        if KafkaConsumer is not None and self.bootstrap_servers:
            self._consumer = KafkaConsumer(
                self.topic,
                bootstrap_servers=self.bootstrap_servers,
                value_deserializer=lambda value: value.decode("utf-8"),
            )

    def consume(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        if self._consumer is not None:
            for msg in self._consumer:
                callback({"raw": msg.value})
                return
            return

        while self._buffer:
            callback(self._buffer.pop(0))

    def push_buffered(self, payload: Dict[str, Any]) -> None:
        self._buffer.append(payload)
