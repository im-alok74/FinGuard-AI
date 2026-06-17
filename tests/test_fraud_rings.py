from backend.graph_engine.fraud_rings import FraudRingDetector


def test_fraud_ring_detector_identifies_circular_loops():
    detector = FraudRingDetector()

    graph = {
        "A": {"B": {"amount": 10}, "C": {"amount": 11}},
        "B": {"C": {"amount": 12}},
        "C": {"A": {"amount": 13}},
    }

    import networkx as nx

    g = nx.DiGraph()
    for source, targets in graph.items():
        g.add_node(source, risk_score=0.1)
        for target, data in targets.items():
            g.add_node(target, risk_score=0.2)
            g.add_edge(source, target, **data)

    result = detector.detect(g)
    assert result
    assert any(candidate["type"] == "fraud_ring" or candidate["type"] == "circular_loop" for candidate in result)
