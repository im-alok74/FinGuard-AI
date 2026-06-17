from __future__ import annotations

import random
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Deque, Dict, Optional

from backend.graph_engine.analytics import GraphAnalyticsEngine
from backend.ingestion.kafka_consumer import TransactionConsumer
from backend.ingestion.kafka_producer import TransactionProducer


@dataclass
class StreamingService:
    """
    Lightweight streaming service for simulating high-throughput transaction ingestion.
    It updates the graph analytics engine as transactions arrive.
    """

    engine: GraphAnalyticsEngine = field(default_factory=GraphAnalyticsEngine)
    producer: TransactionProducer = field(default_factory=TransactionProducer)
    consumer: TransactionConsumer = field(default_factory=TransactionConsumer)
    callback: Optional[Callable[[Dict[str, Any]], None]] = None
    _stop_event: threading.Event = field(default_factory=threading.Event, init=False)
    _thread: Optional[threading.Thread] = field(default=None, init=False)
    _recent_transactions: Deque[Dict[str, Any]] = field(default_factory=deque, init=False)

    def start(self, rate_per_second: int = 1000) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_simulation,
            args=(rate_per_second,),
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=1)

    def process_transaction(self, transaction: Dict[str, Any]) -> None:
        self._recent_transactions.append(transaction)
        if len(self._recent_transactions) > 200:
            self._recent_transactions.popleft()

        self.engine.add_transaction(transaction)
        if self.callback is not None:
            self.callback(transaction)

    def get_recent_transactions(self) -> list[Dict[str, Any]]:
        return list(self._recent_transactions)

    def _run_simulation(self, rate_per_second: int) -> None:
        interval = max(1.0 / rate_per_second, 1e-6)
        account_pool = [f"acct_{i:06d}" for i in range(1, 200)]

        while not self._stop_event.is_set():
            for _ in range(min(rate_per_second // 10, 100)):
                sender = random.choice(account_pool)
                receiver = random.choice(account_pool)
                while receiver == sender:
                    receiver = random.choice(account_pool)

                transaction = {
                    "transaction_id": f"txn_{int(time.time()*1_000_000)}_{random.randint(1, 9999)}",
                    "sender_account": sender,
                    "receiver_account": receiver,
                    "amount": round(random.uniform(10.0, 5000.0), 2),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "transaction_type": random.choice(["transfer", "card_purchase", "atm_withdrawal"]),
                    "location": random.choice(["NYC", "SF", "LON", "TOK", "DXB"]),
                    "device_id": f"device_{random.randint(1, 100)}",
                    "risk_score": round(random.uniform(0.0, 1.0), 3),
                }
                self.producer.produce("transactions", transaction)
                self.consumer.push_buffered(transaction)
                self.process_transaction(transaction)

            time.sleep(interval)
