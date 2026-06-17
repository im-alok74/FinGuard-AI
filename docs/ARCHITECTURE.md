# FinGuard AI Architecture Design

## 1. System Overview

FinGuard AI is a real-time fraud and AML platform that combines:
- transaction ingestion and persistence,
- graph analytics over account/transaction relationships,
- ML inference for fraud scoring,
- explainable alerts for investigators,
- a dashboard for monitoring and case review.

The system treats accounts as nodes and transactions as directed edges. This enables graph-based anomaly detection, loop detection, account clustering, and behavior-based scoring.

---

## 2. Target Architecture

### High-Level Components
1. Ingestion Layer
   - CSV batch importer
   - Kafka producer/consumer
   - API ingestion endpoint
2. Transaction Engine
   - PostgreSQL persistence
   - Redis cache / counters / hot set access
3. Graph Analytics Engine
   - NetworkX for batch analytics
   - dynamic graph updates from streaming events
   - sliding window aggregations
4. ML Layer
   - GCN, GraphSAGE, GAT
   - baseline models: Logistic Regression, Random Forest, XGBoost
5. Explainability Layer
   - SHAP / feature attribution for tabular models
   - neighbor-based explanation for graph models
6. API Layer
   - FastAPI backend
7. UI Layer
   - React + TypeScript dashboard
8. Deployment Layer
   - Docker Compose

---

## 3. Folder Structure

```text
backend/
  api/
    routers/
    deps/
    schemas/
    middleware/
  ingestion/
    csv_loader.py
    kafka_producer.py
    kafka_consumer.py
  graph_engine/
    graph_builder.py
    graph_features.py
    windows.py
    analytics.py
  ml/
    base.py
    gcn.py
    graphsage.py
    gat.py
    baselines.py
    trainer.py
    inference.py
  streaming/
    consumer.py
    producer.py
  analytics/
    risk_scoring.py
    explainability.py
  tests/
    unit/
    integration/
  config/
  services/
  main.py

frontend/
  src/
    components/
      graph/
      alerts/
      dashboard/
      investigation/
    pages/
    services/
    hooks/
    utils/
    styles/

infra/
  docker/
    backend.Dockerfile
    frontend.Dockerfile
    docker-compose.yml
    nginx.conf

scripts/
  seed_data.py
  load_sample_csv.py
```

---

## 4. Database Schema

### Accounts
```sql
CREATE TABLE accounts (
  account_id VARCHAR(64) PRIMARY KEY,
  account_type VARCHAR(32),
  customer_id VARCHAR(64),
  status VARCHAR(32),
  created_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL,
  risk_score DOUBLE PRECISION DEFAULT 0,
  risk_level VARCHAR(16) DEFAULT 'low',
  is_verified BOOLEAN DEFAULT TRUE,
  country_code VARCHAR(8),
  device_fingerprint VARCHAR(128),
  metadata JSONB DEFAULT '{}'::jsonb
);
```

### Transactions
```sql
CREATE TABLE transactions (
  transaction_id VARCHAR(64) PRIMARY KEY,
  sender_account VARCHAR(64) NOT NULL,
  receiver_account VARCHAR(64) NOT NULL,
  amount DOUBLE PRECISION NOT NULL,
  currency VARCHAR(8) DEFAULT 'USD',
  timestamp TIMESTAMPTZ NOT NULL,
  transaction_type VARCHAR(32),
  location VARCHAR(128),
  device_id VARCHAR(128),
  risk_score DOUBLE PRECISION DEFAULT 0,
  status VARCHAR(32) DEFAULT 'pending',
  created_at TIMESTAMPTZ NOT NULL,
  metadata JSONB DEFAULT '{}'::jsonb,
  FOREIGN KEY (sender_account) REFERENCES accounts(account_id),
  FOREIGN KEY (receiver_account) REFERENCES accounts(account_id)
);
```

### Fraud Alerts
```sql
CREATE TABLE fraud_alerts (
  alert_id VARCHAR(64) PRIMARY KEY,
  transaction_id VARCHAR(64),
  account_id VARCHAR(64),
  alert_type VARCHAR(64),
  severity VARCHAR(16),
  score DOUBLE PRECISION,
  status VARCHAR(32) DEFAULT 'open',
  explanation TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  resolved_at TIMESTAMPTZ,
  metadata JSONB DEFAULT '{}'::jsonb
);
```

### Risk Scores
```sql
CREATE TABLE risk_scores (
  risk_id VARCHAR(64) PRIMARY KEY,
  account_id VARCHAR(64) NOT NULL,
  window_size VARCHAR(32),
  score DOUBLE PRECISION NOT NULL,
  model_name VARCHAR(64),
  computed_at TIMESTAMPTZ NOT NULL,
  metadata JSONB DEFAULT '{}'::jsonb
);
```

### Model Predictions
```sql
CREATE TABLE model_predictions (
  prediction_id VARCHAR(64) PRIMARY KEY,
  transaction_id VARCHAR(64),
  account_id VARCHAR(64),
  model_name VARCHAR(64),
  prediction_label VARCHAR(32),
  fraud_probability DOUBLE PRECISION,
  explanation JSONB,
  created_at TIMESTAMPTZ NOT NULL
);
```

### Recommended Indexes
- `transactions(timestamp)`
- `transactions(sender_account, timestamp)`
- `transactions(receiver_account, timestamp)`
- `fraud_alerts(status, severity, created_at)`
- `risk_scores(account_id, computed_at)`

---

## 5. Graph Schema

### Node Schema
Each account is represented as a node with attributes:
- account_id
- degree
- total_inflow
- total_outflow
- avg_amount
- velocity
- recency
- device_profile
- risk_score
- labels (if known)

### Edge Schema
Each transaction is represented as a directed edge with attributes:
- transaction_id
- sender_account
- receiver_account
- amount
- timestamp
- transaction_type
- location
- device_id
- risk_score
- directionality

### Dynamic Graph Views
- global graph: all accounts and edges
- window graph: last 5m / 1h / 24h / 7d
- suspicious subgraph: accounts with high risk or flagged alerts
- community graph: detected clusters

### Graph Features Computed
- degree centrality
- betweenness centrality
- closeness centrality
- eigenvector centrality
- PageRank
- community labels
- SCCs
- fraud loop detection
- local clustering coefficient

---

## 6. Data Flow

### Batch Flow
1. CSV uploaded via API or admin tool.
2. Loader validates schema and normalizes fields.
3. Records inserted into PostgreSQL.
4. Graph builder computes features.
5. ML model scores accounts and transactions.
6. Alerts written to fraud_alerts.

### Streaming Flow
1. Kafka producer emits transactions at high throughput.
2. Kafka consumer receives events.
3. Consumer writes to PostgreSQL and updates Redis caches.
4. Graph engine updates dynamic graph incrementally.
5. Inference service computes fraud score.
6. Alerts are published back to Kafka or exposed over API.

### Investigation Flow
1. Analyst opens account or cluster view.
2. UI fetches account metadata, transaction history, and graph neighborhood.
3. Explainability service returns top influencing neighbors and suspicious paths.
4. Analyst can mark case as reviewed / escalated.

---

## 7. ML Pipeline

### Models
- GCN: node-level fraud detection and graph semantics
- GraphSAGE: scalable inductive learning for large dynamic graphs
- GAT: attention-based neighbor influence modeling

### Baselines
- Logistic Regression
- Random Forest
- XGBoost

### Training Targets
- fraudulent account detection
- suspicious transaction detection
- node classification
- risk scoring

### Features Used
- graph features
- account history features
- transaction velocity features
- temporal features
- device/location features
- peer-network features

### Evaluation Metrics
- Accuracy
- Precision
- Recall
- F1 Score
- ROC-AUC
- PR-AUC

### Training Strategy
- time-based train/validation/test split
- class imbalance handling with weighted loss / sampling
- feature scaling for tabular baselines
- graph snapshots for temporal evaluation

---

## 8. Fraud Detection Methodology

### Patterns Detected
- circular transaction loops
- rapid money movement
- layering techniques
- account hopping
- fraud rings
- shell company structures
- Sybil attacks
- high-risk clusters

### Detection Logic
- Temporal anomaly detection: spikes in velocity, frequency, and amount
- Graph anomaly detection: suspicious subgraph density and loops
- Community detection: clusters with shared device/location patterns
- Link prediction / edge anomaly scoring: unusual sender-receiver behavior
- Risk propagation: a high-risk account increases risk in neighboring accounts

### Explainability Output
For each prediction, provide:
- fraud score
- risk level
- influential neighbors
- suspicious transaction path
- statement of why the decision was made

---

## 9. API Design

### Core Endpoints
- `POST /transactions`
- `POST /stream/start`
- `POST /predict`
- `GET /account/{id}`
- `GET /network`
- `GET /fraud-clusters`
- `GET /analytics`
- `GET /metrics`

### Example Response Concepts
- `/predict` returns fraud probability, risk level, explanation, related accounts
- `/analytics` returns graph metrics, fraud alert counts, window stats
- `/metrics` returns throughput, latency, and model health

---

## 10. Frontend Dashboard Requirements

- interactive transaction graph (React Flow / D3)
- real-time fraud alerts streaming panel
- suspicious cluster visualization
- risk heatmap
- account investigation side panel
- model performance dashboard
- transaction replay mode

---

## 11. Scaling & Performance Strategy

### Performance Targets
- sub-50ms inference latency for scored events
- 1000+ transactions/sec throughput

### Scaling Plan
- Kafka partitions by account or region to preserve ordering where needed
- Redis cache for frequently accessed account metrics and recent activity
- asynchronous model inference workers
- batched inference for graph snapshots
- horizontal scaling of API and consumers
- use PostgreSQL read replicas for analytics APIs if needed

### Reliability
- idempotent ingestion keys
- dead-letter topics for failed events
- retries with exponential backoff
- observability via logs, metrics, and tracing

---

## 12. Security & Governance

- role-based access for analysts/admins
- encrypted secrets via environment variables / secret manager
- audit logging for investigations and model decisions
- data minimization and retention controls
- model versioning and experiment tracking

---

## 13. Implementation Roadmap

Phase 1
- schema and API scaffolding
- batch ingestion
- base dashboard

Phase 2
- streaming pipeline
- graph feature computation
- baseline models

Phase 3
- GCN, GraphSAGE, GAT
- explainability and risk propagation

Phase 4
- operational hardening, latency tuning, deployment automation

---

## 14. Approval Gate

Implementation should begin only after approval of:
1. schema design,
2. graph modeling approach,
3. ML model choices,
4. streaming architecture,
5. dashboard scope.
