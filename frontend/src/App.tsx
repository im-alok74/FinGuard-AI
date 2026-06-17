import { useEffect, useMemo, useState } from 'react'

interface FraudCluster {
  members: string[]
  score: number
  type: string
}

interface EventPayload {
  message?: string
  node_count?: number
  edge_count?: number
  fraud_ring_count?: number
  fraud_rings?: FraudCluster[]
  recent_transactions?: Array<Record<string, unknown>>
}

export default function App() {
  const [clusters, setClusters] = useState<FraudCluster[]>([])
  const [metrics, setMetrics] = useState<EventPayload>({})
  const [status, setStatus] = useState('Connecting...')

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [clustersRes, metricsRes] = await Promise.all([
          fetch('http://localhost:8000/fraud-clusters'),
          fetch('http://localhost:8000/metrics'),
        ])

        const clustersData = await clustersRes.json()
        const metricsData = await metricsRes.json()

        setClusters(clustersData.fraud_rings || [])
        setMetrics(metricsData)
      } catch {
        setClusters([])
        setMetrics({})
      }
    }

    fetchData()

    const ws = new WebSocket('ws://localhost:8000/ws/live')
    ws.onopen = () => setStatus('Live stream connected')
    ws.onmessage = (event) => {
      const payload = JSON.parse(event.data) as EventPayload
      if (payload.fraud_rings) setClusters(payload.fraud_rings)
      setMetrics(payload)
      setStatus(payload.message || 'Live updates')
    }
    ws.onerror = () => setStatus('Live stream unavailable')
    ws.onclose = () => setStatus('Live stream closed')

    return () => ws.close()
  }, [])

  const totalRisk = useMemo(() => {
    return clusters.reduce((sum, cluster) => sum + cluster.score, 0)
  }, [clusters])

  return (
    <main style={{ padding: 24, fontFamily: 'Inter, sans-serif', background: '#0f172a', color: 'white', minHeight: '100vh' }}>
      <h1 style={{ marginBottom: 8 }}>FinGuard AI Dashboard</h1>
      <p style={{ color: '#cbd5e1', marginBottom: 16 }}>{status}</p>

      <section style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 24 }}>
        <div style={{ background: '#111827', padding: 16, borderRadius: 10 }}>
          <div style={{ color: '#94a3b8' }}>Fraud Rings</div>
          <h2>{metrics.fraud_ring_count ?? clusters.length}</h2>
        </div>
        <div style={{ background: '#111827', padding: 16, borderRadius: 10 }}>
          <div style={{ color: '#94a3b8' }}>Node Count</div>
          <h2>{metrics.node_count ?? 0}</h2>
        </div>
        <div style={{ background: '#111827', padding: 16, borderRadius: 10 }}>
          <div style={{ color: '#94a3b8' }}>Edge Count</div>
          <h2>{metrics.edge_count ?? 0}</h2>
        </div>
      </section>

      <section style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 16 }}>
        <div style={{ background: '#0b1120', padding: 16, borderRadius: 10 }}>
          <h2>Fraud Clusters</h2>
          <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {clusters.map((cluster, index) => (
              <li key={`${cluster.type}-${index}`} style={{ marginBottom: 12, background: '#111827', padding: 12, borderRadius: 8 }}>
                <strong>{cluster.type}</strong>
                <div>Score: {cluster.score.toFixed(2)}</div>
                <div>Members: {cluster.members.join(', ')}</div>
              </li>
            ))}
          </ul>
        </div>

        <div style={{ background: '#0b1120', padding: 16, borderRadius: 10 }}>
          <h2>Risk Snapshot</h2>
          <div>Total cluster risk: {totalRisk.toFixed(2)}</div>
          <div style={{ marginTop: 12 }}>
            {metrics.recent_transactions?.slice(0, 6).map((tx, idx) => (
              <div key={idx} style={{ background: '#111827', padding: 8, borderRadius: 6, marginBottom: 6 }}>
                {String(tx.sender_account)} → {String(tx.receiver_account)}
              </div>
            ))}
          </div>
        </div>
      </section>
    </main>
  )
}
