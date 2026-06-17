from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.api.live import router as live_router
from backend.api.schemas import (
    AccountResponse,
    AnalyticsResponse,
    PredictPayload,
    StreamStartPayload,
    TransactionPayload,
)
from backend.graph_engine.analytics import GraphAnalyticsEngine
from backend.services.streaming_service import StreamingService

app = FastAPI(title="FinGuard AI API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
engine = GraphAnalyticsEngine()
streaming_service = StreamingService(engine=engine)
app.state.streaming_service = streaming_service
app.include_router(live_router)


@app.get("/")
def root() -> dict:
    return {"status": "ok", "service": "FinGuard AI"}


@app.post("/transactions")
def create_transaction(payload: TransactionPayload) -> dict:
    transaction = payload.model_dump()
    streaming_service.process_transaction(transaction)
    return {"status": "accepted", "transaction_id": transaction.get("transaction_id")}


@app.post("/stream/start")
def start_stream(payload: StreamStartPayload) -> dict:
    streaming_service.start(rate_per_second=payload.rate_per_second)
    return {
        "status": "started",
        "rate_per_second": payload.rate_per_second,
        "simulate": payload.simulate,
    }


@app.post("/predict")
def predict(payload: PredictPayload) -> dict:
    metrics = engine.compute_metrics()
    return {
        "account_id": payload.account_id,
        "transaction_id": payload.transaction_id,
        "graph_summary": metrics,
    }


@app.get("/account/{account_id}", response_model=AccountResponse)
def get_account(account_id: str) -> AccountResponse:
    if account_id not in engine.graph.nodes:
        raise HTTPException(status_code=404, detail="Account not found")

    metrics = engine.compute_metrics()
    return AccountResponse(
        account_id=account_id,
        account_type=engine.graph.nodes[account_id].get("node_type", "account"),
        risk_level="high" if engine.graph.nodes[account_id].get("risk_score", 0.0) > 0.7 else "low",
        risk_score=float(engine.graph.nodes[account_id].get("risk_score", 0.0)),
        recent_transactions=[],
        graph_summary=metrics,
    )


@app.get("/network")
def get_network() -> dict:
    return {"nodes": list(engine.graph.nodes()), "edges": list(engine.graph.edges())}


@app.get("/fraud-clusters")
def get_fraud_clusters() -> dict:
    metrics = engine.compute_metrics()
    return {"fraud_rings": metrics.get("fraud_rings", []), "communities": metrics.get("communities", [])}


@app.get("/analytics")
def get_analytics() -> AnalyticsResponse:
    metrics = engine.compute_metrics()
    return AnalyticsResponse(
        total_transactions=metrics["edge_count"],
        total_accounts=metrics["node_count"],
        fraud_alerts=len(metrics.get("fraud_rings", [])),
        graph_summary=metrics,
    )


@app.get("/metrics")
def get_metrics() -> dict:
    metrics = engine.compute_metrics()
    return {
        "node_count": metrics["node_count"],
        "edge_count": metrics["edge_count"],
        "fraud_ring_count": len(metrics.get("fraud_rings", [])),
    }
