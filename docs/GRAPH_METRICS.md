# Graph Metrics for FinGuard AI

This document explains the core graph metrics used by the analytics engine and the mathematics behind each metric.

## 1. Degree Centrality

For a node v in a graph with n nodes, degree centrality is defined as:

$$C_D(v) = \frac{\deg(v)}{n - 1}$$

For directed graphs, the engine computes both incoming and outgoing activity separately:
- in-degree: how many other accounts send money to v
- out-degree: how many other accounts receive money from v

Interpretation in fraud analytics:
- very high out-degree may indicate rapid account hopping
- very high in-degree may indicate recipient concentration or layering

## 2. Betweenness Centrality

Betweenness centrality captures how often a node lies on shortest paths between other nodes:

$$C_B(v) = \sum_{s \neq v \neq t} \frac{\sigma_{st}(v)}{\sigma_{st}}$$

where:
- $\sigma_{st}$ is the number of shortest paths from s to t
- $\sigma_{st}(v)$ is the number of those shortest paths passing through v

Interpretation:
- accounts with high betweenness are likely bridges between otherwise unrelated communities
- these are useful for detecting intermediary accounts in money laundering chains

## 3. Closeness Centrality

Closeness measures how quickly a node can reach the rest of the network:

$$C_C(v) = \frac{n - 1}{\sum_{u \neq v} d(v,u)}$$

where $d(v,u)$ is the shortest-path distance from v to u.

Interpretation:
- nodes with high closeness can quickly propagate information or transactions across the graph
- a sudden increase in closeness may indicate a newly connected fraud cluster

## 4. Eigenvector Centrality

Eigenvector centrality assigns larger values to nodes connected to other highly central nodes:

$$A x = \lambda x$$

where:
- $A$ is the adjacency matrix
- $x$ is the eigenvector of centrality scores
- $\lambda$ is the dominant eigenvalue

Interpretation:
- a node is important not just because it has many edges, but because it is connected to important nodes
- this helps detect influential accounts inside suspicious ecosystems

## 5. PageRank

PageRank is a random-walk-based score:

$$PR(i) = \frac{1-d}{n} + d \sum_{j \to i} \frac{PR(j)}{\text{outdeg}(j)}$$

where:
- $d$ is the damping factor (typically 0.85)
- $n$ is the number of nodes
- $\text{outdeg}(j)$ is the out-degree of node j

Interpretation:
- PageRank identifies nodes that receive attention from important neighbors
- in fraud detection, high PageRank can reveal accounts that act as hubs in suspicious flows

## 6. Community Detection

Community detection partitions nodes into groups where intra-group connectivity is stronger than inter-group connectivity.

A common criterion is modularity:

$$Q = \sum_i \left(e_{ii} - a_i^2\right)$$

where:
- $e_{ii}$ is the fraction of edges within community i
- $a_i$ is the expected fraction of edges incident to community i

Interpretation:
- communities often correspond to fraud rings or shell-account clusters
- sudden changes in community structure can signal coordinated activity

## 7. Strongly Connected Components (SCCs)

A strongly connected component is a maximal set of nodes S such that for every pair of nodes u and v in S:

$$u \leadsto v \quad \text{and} \quad v \leadsto u$$

meaning each node can reach every other node by a directed path.

Interpretation:
- SCCs are useful for detecting tightly coupled circular movement and potential layering loops
- large SCCs can indicate cyclical transaction structures

## 8. Fraud Loop Detection

A fraud loop is a directed cycle:

$$v_1 \to v_2 \to \cdots \to v_k \to v_1$$

with $k \ge 3$ for a simple cycle.

Interpretation:
- repeated cycles often suggest circular transfers, fund rotation, or layering behavior
- these patterns are strong indicators of coordinated money laundering
