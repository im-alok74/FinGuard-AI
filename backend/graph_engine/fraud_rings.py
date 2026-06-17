from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Sequence

import networkx as nx


@dataclass(slots=True)
class FraudRingDetector:
    """
    Detect coordinated fraud rings and shell-account networks in transaction graphs.

    A fraud ring is identified by combining three signals:
    1. repeated directed cycles (circular loops),
    2. dense connectivity between accounts, and
    3. a suspicious concentration of low-diversity activity patterns.
    """

    def detect(
        self,
        graph: nx.DiGraph,
        min_ring_size: int = 3,
        min_edge_density: float = 0.5,
        min_cycle_frequency: int = 2,
    ) -> List[Dict[str, Any]]:
        """
        Return a list of suspicious fraud-ring candidates.

        Each result contains the ring members, supporting evidence, and metrics.
        """
        if graph.number_of_nodes() < min_ring_size:
            return []

        sccs = [list(component) for component in nx.strongly_connected_components(graph) if len(component) >= min_ring_size]
        cycle_candidates = self._find_cycle_candidates(graph, min_ring_size)
        community_candidates = self._find_community_candidates(graph)

        ring_candidates: List[Dict[str, Any]] = []

        for component in sccs:
            density = self._density(graph.subgraph(component))
            if density < min_edge_density:
                continue
            cycle_count = self._count_component_cycles(graph, component)
            if cycle_count < min_cycle_frequency:
                continue
            score = self._score_component(graph, component)
            ring_candidates.append(
                {
                    "members": sorted(component),
                    "score": score,
                    "density": density,
                    "cycle_count": cycle_count,
                    "type": "shell_account_network" if self._looks_like_shell_network(graph, component) else "fraud_ring",
                    "evidence": self._build_evidence(graph, component),
                }
            )

        # Add cycle-based detections that may not form a full SCC but still show loops.
        for cycle in cycle_candidates:
            cycle_set = set(cycle)
            if any(candidate["members"] == sorted(cycle_set) for candidate in ring_candidates):
                continue
            density = self._density(graph.subgraph(cycle_set))
            if density >= min_edge_density:
                ring_candidates.append(
                    {
                        "members": sorted(cycle_set),
                        "score": self._score_component(graph, cycle_set),
                        "density": density,
                        "cycle_count": 1,
                        "type": "circular_loop",
                        "evidence": self._build_evidence(graph, cycle_set),
                    }
                )

        # Merge near-duplicate communities with overlapping members.
        ring_candidates = self._merge_candidates(ring_candidates)

        return sorted(ring_candidates, key=lambda item: item["score"], reverse=True)

    def _find_cycle_candidates(self, graph: nx.DiGraph, min_size: int) -> List[List[str]]:
        """Return simple directed cycles of minimum size."""
        return [cycle for cycle in nx.simple_cycles(graph) if len(cycle) >= min_size]

    def _find_community_candidates(self, graph: nx.DiGraph) -> List[Sequence[str]]:
        """Return dense communities using a greedy modularity heuristic."""
        if graph.number_of_nodes() <= 1:
            return []
        undirected = graph.to_undirected()
        return [
            sorted(component)
            for component in nx.community.greedy_modularity_communities(undirected)
            if len(component) >= 3
        ]

    def _count_component_cycles(self, graph: nx.DiGraph, component: Sequence[str]) -> int:
        subgraph = graph.subgraph(component)
        return sum(1 for cycle in nx.simple_cycles(subgraph) if len(cycle) >= 3)

    def _score_component(self, graph: nx.DiGraph, component: Sequence[str]) -> float:
        nodes = list(component)
        subgraph = graph.subgraph(nodes)
        density = self._density(subgraph)
        cycle_count = self._count_component_cycles(graph, component)
        avg_risk = sum(graph.nodes[node].get("risk_score", 0.0) for node in nodes) / len(nodes)
        return density * 10.0 + cycle_count * 3.0 + avg_risk * 5.0

    def _build_evidence(self, graph: nx.DiGraph, component: Sequence[str]) -> Dict[str, Any]:
        nodes = list(component)
        subgraph = graph.subgraph(nodes)
        in_degree = {node: subgraph.in_degree(node) for node in nodes}
        out_degree = {node: subgraph.out_degree(node) for node in nodes}
        return {
            "avg_in_degree": sum(in_degree.values()) / len(nodes) if nodes else 0.0,
            "avg_out_degree": sum(out_degree.values()) / len(nodes) if nodes else 0.0,
            "top_in_degree": sorted(in_degree.items(), key=lambda item: item[1], reverse=True)[:3],
            "top_out_degree": sorted(out_degree.items(), key=lambda item: item[1], reverse=True)[:3],
            "risk_profile": {
                node: graph.nodes[node].get("risk_score", 0.0) for node in nodes
            },
        }

    def _looks_like_shell_network(self, graph: nx.DiGraph, component: Sequence[str]) -> bool:
        nodes = list(component)
        if len(nodes) < 3:
            return False

        edge_count = graph.subgraph(nodes).number_of_edges()
        if edge_count == 0:
            return False

        unique_devices = {graph.nodes[node].get("device_id") for node in nodes if graph.nodes[node].get("device_id")}
        unique_locations = {graph.nodes[node].get("location") for node in nodes if graph.nodes[node].get("location")}
        return len(unique_devices) <= 2 or len(unique_locations) <= 2

    def _merge_candidates(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        merged: List[Dict[str, Any]] = []
        for candidate in candidates:
            if not merged:
                merged.append(candidate)
                continue

            if any(set(candidate["members"]) & set(existing["members"]) for existing in merged):
                # Keep the higher-scoring candidate and merge member sets.
                for index, existing in enumerate(merged):
                    if set(candidate["members"]) & set(existing["members"]):
                        merged[index] = self._merge_pair(existing, candidate)
                        break
            else:
                merged.append(candidate)
        return merged

    @staticmethod
    def _merge_pair(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
        members = sorted(set(left["members"]) | set(right["members"]))
        score = max(left["score"], right["score"])
        return {
            "members": members,
            "score": score,
            "density": max(left["density"], right["density"]),
            "cycle_count": left["cycle_count"] + right["cycle_count"],
            "type": left["type"] if left["type"] == right["type"] else "fraud_ring",
            "evidence": {
                "avg_in_degree": max(left["evidence"].get("avg_in_degree", 0.0), right["evidence"].get("avg_in_degree", 0.0)),
                "avg_out_degree": max(left["evidence"].get("avg_out_degree", 0.0), right["evidence"].get("avg_out_degree", 0.0)),
                "top_in_degree": left["evidence"].get("top_in_degree", []) or right["evidence"].get("top_in_degree", []),
                "top_out_degree": left["evidence"].get("top_out_degree", []) or right["evidence"].get("top_out_degree", []),
                "risk_profile": {**left["evidence"].get("risk_profile", {}), **right["evidence"].get("risk_profile", {})},
            },
        }

    @staticmethod
    def _density(graph: nx.DiGraph) -> float:
        nodes = graph.number_of_nodes()
        edges = graph.number_of_edges()
        if nodes <= 1:
            return 0.0
        return edges / (nodes * (nodes - 1))
