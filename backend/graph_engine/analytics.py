from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Mapping, Optional

import networkx as nx

from backend.graph_engine.fraud_rings import FraudRingDetector


@dataclass(slots=True)
class GraphAnalyticsEngine:
    """
    Graph analytics engine for financial fraud detection.

    The engine builds a directed graph where accounts are nodes and transactions
    are directed edges. It computes graph-level and node-level metrics useful for
    AML and fraud analysis.
    """

    graph: nx.DiGraph = field(default_factory=nx.DiGraph)
    window_size: str = "1h"

    def add_transaction(self, transaction: Mapping[str, Any]) -> None:
        """Add a single transaction to the graph."""
        sender = str(transaction["sender_account"])
        receiver = str(transaction["receiver_account"])
        tx_id = str(transaction.get("transaction_id", f"{sender}->{receiver}@{transaction.get('timestamp')}"))

        self.graph.add_node(sender, node_type="account")
        self.graph.add_node(receiver, node_type="account")
        self.graph.add_edge(
            sender,
            receiver,
            transaction_id=tx_id,
            amount=float(transaction.get("amount", 0.0)),
            timestamp=self._coerce_timestamp(transaction.get("timestamp")),
            transaction_type=str(transaction.get("transaction_type", "transfer")),
            location=str(transaction.get("location", "")),
            device_id=str(transaction.get("device_id", "")),
            risk_score=float(transaction.get("risk_score", 0.0)),
        )

    def build_graph(self, transactions: Iterable[Mapping[str, Any]]) -> nx.DiGraph:
        """Populate and return a graph from a collection of transactions."""
        self.graph = nx.DiGraph()
        for transaction in transactions:
            self.add_transaction(transaction)
        return self.graph

    def filter_by_window(
        self,
        start_time: datetime,
        end_time: datetime,
        graph: Optional[nx.DiGraph] = None,
    ) -> nx.DiGraph:
        """Return a subgraph containing edges in the requested time range."""
        graph = graph or self.graph
        subgraph = nx.DiGraph()

        for source, target, edge_data in graph.edges(data=True):
            edge_time = edge_data.get("timestamp")
            if edge_time is None:
                continue
            if start_time <= edge_time <= end_time:
                subgraph.add_edge(source, target, **edge_data)
                subgraph.add_node(source, **graph.nodes.get(source, {}))
                subgraph.add_node(target, **graph.nodes.get(target, {}))
        return subgraph

    def build_sliding_windows(
        self,
        transactions: Iterable[Mapping[str, Any]],
        window_sizes: Optional[List[str]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Build graph analytics for each requested sliding window.

        Supported windows:
        - 5m
        - 1h
        - 24h
        - 7d
        """
        if window_sizes is None:
            window_sizes = ["5m", "1h", "24h", "7d"]

        tx_list = list(transactions)
        if not tx_list:
            return {key: {} for key in window_sizes}

        timestamps = [self._coerce_timestamp(tx.get("timestamp")) for tx in tx_list]
        min_time = min(timestamps)
        max_time = max(timestamps)

        windows: Dict[str, Dict[str, Any]] = {}
        for size in window_sizes:
            duration = self._window_to_timedelta(size)
            window_metrics: Dict[str, Any] = {}
            for start in self._iter_window_starts(min_time, max_time, duration):
                end = start + duration
                subgraph = self.filter_by_window(start, end, self.build_graph(tx_list))
                if subgraph.number_of_edges() == 0:
                    continue
                window_metrics[f"{start.isoformat()}:{end.isoformat()}"] = self.compute_metrics(subgraph)
            windows[size] = window_metrics
        return windows

    def compute_metrics(self, graph: Optional[nx.DiGraph] = None) -> Dict[str, Any]:
        """Compute all requested graph metrics for the supplied graph."""
        graph = graph or self.graph

        if graph.number_of_nodes() == 0:
            return {
                "node_count": 0,
                "edge_count": 0,
                "degree_centrality": {},
                "betweenness_centrality": {},
                "closeness_centrality": {},
                "eigenvector_centrality": {},
                "pagerank": {},
                "communities": [],
                "strongly_connected_components": [],
                "fraud_loops": [],
                "fraud_rings": [],
            }

        degree = nx.degree_centrality(graph)
        betweenness = nx.betweenness_centrality(graph, normalized=True)
        closeness = nx.closeness_centrality(graph)
        pagerank = self._safe_pagerank(graph)

        try:
            eigenvector = nx.eigenvector_centrality_numpy(graph, max_iter=1000)
        except (nx.PowerIterationFailedConvergence, ImportError, ModuleNotFoundError):
            eigenvector = nx.eigenvector_centrality(graph, max_iter=1000)

        communities = self._detect_communities(graph)
        sccs = [list(component) for component in nx.strongly_connected_components(graph) if len(component) > 1]
        fraud_loops = self._detect_fraud_loops(graph)
        fraud_rings = FraudRingDetector().detect(graph)

        return {
            "node_count": graph.number_of_nodes(),
            "edge_count": graph.number_of_edges(),
            "average_degree": self._average_degree(graph),
            "degree_centrality": degree,
            "betweenness_centrality": betweenness,
            "closeness_centrality": closeness,
            "eigenvector_centrality": eigenvector,
            "pagerank": pagerank,
            "communities": communities,
            "strongly_connected_components": sccs,
            "fraud_loops": fraud_loops,
            "fraud_rings": fraud_rings,
        }

    def explain_metrics(self) -> Dict[str, str]:
        """Return mathematical descriptions of each graph metric."""
        return {
            "degree_centrality": (
                "For node v, degree centrality is C_D(v) = deg(v)/(n-1) for a graph with n nodes. "
                "In a directed graph, this is often split into in-degree and out-degree to capture incoming and outgoing activity."
            ),
            "betweenness_centrality": (
                "For node v, betweenness is C_B(v) = sum_{s!=v!=t} σ_st(v) / σ_st, where σ_st is the number of shortest paths from s to t and σ_st(v) is the number of those paths that pass through v."
            ),
            "closeness_centrality": (
                "For node v, closeness is C_C(v) = (n-1) / sum_u d(v,u), where d(v,u) is the shortest-path distance from v to u. This measures how quickly a node can reach the rest of the graph."
            ),
            "eigenvector_centrality": (
                "Eigenvector centrality solves A x = λ x, where A is the adjacency matrix and x is the vector of centrality scores. A node gets a high score when it is connected to other highly central nodes."
            ),
            "pagerank": (
                "PageRank is PR(i) = (1-d)/n + d * sum_{j->i} PR(j)/outdeg(j), where d is the damping factor. It models the probability that a random walk reaches node i."
            ),
            "community_detection": (
                "Community detection groups nodes so that edges within groups are denser than edges across groups. A common objective is modularity Q = sum_i (e_ii - a_i^2), where e_ii is the fraction of edges within community i and a_i is the expected fraction of edges incident to that community."
            ),
            "strongly_connected_components": (
                "A strongly connected component is a set of nodes where every node can reach every other node. Formally, for all u,v in S, there exists a directed path u -> ... -> v and v -> ... -> u."
            ),
            "fraud_loops": (
                "A fraud loop is a directed cycle in the transaction graph. A simple cycle is a sequence of distinct nodes v1, v2, ..., vk, v1 with k >= 3 that captures possible circular money movement or layering behavior."
            ),
        }

    def _detect_communities(self, graph: nx.DiGraph) -> List[List[str]]:
        """Detect communities using greedy modularity optimization."""
        if graph.number_of_nodes() <= 1:
            return []

        undirected = graph.to_undirected()
        communities = nx.community.greedy_modularity_communities(undirected)
        return [sorted(list(component)) for component in communities]

    def _safe_pagerank(self, graph: nx.DiGraph) -> Dict[str, float]:
        """
        Compute PageRank in a way that avoids SciPy-only code paths when unavailable.
        This implementation uses NetworkX's plain power-iteration method with a
        deterministic fallback to avoid runtime failures in minimal environments.
        """
        try:
            return nx.pagerank(graph, alpha=0.85)
        except ModuleNotFoundError:
            return nx.pagerank_scipy(graph, alpha=0.85) if False else self._pagerank_power_iteration(graph)

    def _pagerank_power_iteration(
        self,
        graph: nx.DiGraph,
        alpha: float = 0.85,
        max_iter: int = 100,
        tol: float = 1e-6,
    ) -> Dict[str, float]:
        """Fallback PageRank implementation using power iteration."""
        nodes = list(graph.nodes())
        if not nodes:
            return {}

        n = len(nodes)
        pr = {node: 1.0 / n for node in nodes}

        for _ in range(max_iter):
            new_pr = {}
            for node in nodes:
                incoming = graph.predecessors(node)
                contribution = 0.0
                for prev in incoming:
                    out_degree = graph.out_degree(prev)
                    if out_degree == 0:
                        contribution += pr[prev] / n
                    else:
                        contribution += pr[prev] / out_degree
                new_pr[node] = (1 - alpha) / n + alpha * contribution
            if max(abs(new_pr[node] - pr[node]) for node in nodes) < tol:
                pr = new_pr
                break
            pr = new_pr

        return pr

    def _detect_fraud_loops(self, graph: nx.DiGraph) -> List[List[str]]:
        """Return suspicious directed cycles of length at least 3."""
        loops = []
        for cycle in nx.simple_cycles(graph):
            if len(cycle) >= 3:
                loops.append(cycle)
        return loops

    def _average_degree(self, graph: nx.DiGraph) -> float:
        return graph.number_of_edges() / graph.number_of_nodes() if graph.number_of_nodes() else 0.0

    @staticmethod
    def _coerce_timestamp(value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            return datetime.fromisoformat(value)
        raise TypeError(f"Unsupported timestamp value: {value!r}")

    @staticmethod
    def _window_to_timedelta(size: str) -> timedelta:
        mapping = {
            "5m": timedelta(minutes=5),
            "1h": timedelta(hours=1),
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
        }
        if size not in mapping:
            raise ValueError(f"Unsupported window size: {size}")
        return mapping[size]

    @staticmethod
    def _iter_window_starts(start: datetime, end: datetime, step: timedelta):
        current = start
        while current <= end:
            yield current
            current += step
