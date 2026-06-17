from __future__ import annotations

import json
import threading
import time
from typing import Any, Dict, Generator

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from sse_starlette.sse import EventSourceResponse

from backend.graph_engine.analytics import GraphAnalyticsEngine
from backend.services.streaming_service import StreamingService

router = APIRouter()


def _build_event_payload(engine: GraphAnalyticsEngine, message: str, extra: Dict[str, Any] | None = None) -> Dict[str, Any]:
    metrics = engine.compute_metrics()
    payload = {
        "message": message,
        "node_count": metrics["node_count"],
        "edge_count": metrics["edge_count"],
        "fraud_ring_count": len(metrics.get("fraud_rings", [])),
        "fraud_rings": metrics.get("fraud_rings", []),
        "communities": metrics.get("communities", []),
    }
    if extra:
        payload.update(extra)
    return payload


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket, request: Request):
    await websocket.accept()
    service: StreamingService | None = getattr(request.app.state, "streaming_service", None)
    try:
        while True:
            if service is None:
                await websocket.send_json({"message": "service-not-ready"})
                break
            payload = _build_event_payload(
                service.engine,
                "metrics-update",
                {"recent_transactions": service.get_recent_transactions()},
            )
            await websocket.send_json(payload)
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass


@router.get("/events")
def stream_events(request: Request):
    service: StreamingService | None = getattr(request.app.state, "streaming_service", None)

    def event_generator() -> Generator[str, None, None]:
        while True:
            if service is None:
                yield f"data: {json.dumps({'message': 'service-not-ready'})}\n\n"
            else:
                payload = _build_event_payload(
                    service.engine,
                    "metrics-update",
                    {"recent_transactions": service.get_recent_transactions()},
                )
                yield f"data: {json.dumps(payload)}\n\n"
            time.sleep(1)

    return EventSourceResponse(event_generator())
