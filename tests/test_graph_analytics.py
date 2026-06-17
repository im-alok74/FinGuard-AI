from datetime import datetime

from backend.graph_engine.analytics import GraphAnalyticsEngine


def test_cycle_detection_and_metrics():
    engine = GraphAnalyticsEngine()
    transactions = [
        {
            "transaction_id": "t1",
            "sender_account": "A",
            "receiver_account": "B",
            "amount": 100,
            "timestamp": "2026-06-17T12:00:00",
            "risk_score": 0.1,
        },
        {
            "transaction_id": "t2",
            "sender_account": "B",
            "receiver_account": "C",
            "amount": 100,
            "timestamp": "2026-06-17T12:05:00",
            "risk_score": 0.2,
        },
        {
            "transaction_id": "t3",
            "sender_account": "C",
            "receiver_account": "A",
            "amount": 100,
            "timestamp": "2026-06-17T12:10:00",
            "risk_score": 0.3,
        },
    ]

    graph = engine.build_graph(transactions)
    metrics = engine.compute_metrics(graph)

    assert graph.number_of_nodes() == 3
    assert graph.number_of_edges() == 3
    assert metrics["node_count"] == 3
    assert metrics["edge_count"] == 3
    assert len(metrics["fraud_loops"]) == 1
    assert set(metrics["fraud_loops"][0]) == {"A", "B", "C"}


def test_explanation_contains_metric_formulas():
    engine = GraphAnalyticsEngine()
    explanations = engine.explain_metrics()

    assert "degree_centrality" in explanations
    assert "betweenness_centrality" in explanations
    assert "pagerank" in explanations
    assert "C_B" in explanations["betweenness_centrality"]
