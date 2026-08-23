import { useState, useEffect, useRef } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import CycloneMap from './components/CycloneMap'
import { RadialBarChart, RadialBar, ResponsiveContainer, Tooltip } from 'recharts'
import {
  Wind, MapPin, AlertTriangle, Activity, Radio, Shield,
  MessageSquare, RefreshCw, ChevronRight, Wifi, WifiOff,
  Thermometer, Navigation, Clock, Send, Bot, User,
  Info, Zap, Target, Eye, BarChart3, AlertCircle, Play, Pause
} from 'lucide-react'
import api, { getDashboard } from './services/api'
import 'leaflet/dist/leaflet.css'
import { ForecastPanel } from './components/ForecastPanel'

const REFRESH_INTERVAL = 60000

// Optional: set VITE_OWM_KEY in frontend/.env to enable the live wind
// overlay (OpenWeatherMap free tier). Map works fine without it.
const OWM_KEY = import.meta.env.VITE_OWM_KEY

// --- Utilities ---
const riskColor = (level) => ({
  LOW: '#10b981', MODERATE: '#f59e0b', HIGH: '#f97316', EXTREME: '#ef4444'
}[level] || '#8899bb')

const severityColor = (s) => ({
  ADVISORY: '#10b981', WATCH: '#f59e0b', WARNING: '#f97316', EMERGENCY: '#ef4444'
}[s] || '#8899bb')

const fmt = (v, unit = '', decimals = 1) =>
  v != null ? `${Number(v).toFixed(decimals)}${unit}` : '—'



// Small ring icon used for the scrub cursor, colored per point kind
const scrubIcon = (color) => L.divIcon({
  className: '',
  html: `<div style="width:20px;height:20px;border-radius:50%;border:3px solid ${color};box-shadow:0 0 8px ${color}"></div>`,
  iconSize: [20, 20],
  iconAnchor: [10, 10],
})

// --- Header ---
function Header({ data, lastUpdated, loading, onRefresh }) {
  const isActive = data?.active
  const [now, setNow] = useState(new Date())
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(t) }, [])

  return (
    <header style={{ background: 'var(--bg-card)', borderBottom: '1px solid var(--border)', padding: '0 20px', height: 56, display: 'flex', alignItems: 'center', gap: 16, position: 'sticky', top: 0, zIndex: 100 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flex: 1 }}>
        <div style={{ width: 32, height: 32, borderRadius: 6, background: 'linear-gradient(135deg,#1d4ed8,#7c3aed)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Radio size={16} color="white" />
        </div>
        <div>
          <div style={{ fontWeight: 700, fontSize: 15, letterSpacing: 0.5, color: '#e8edf8' }}>CYCLONE AI COMMAND CENTER</div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)', letterSpacing: 1 }}>DISASTER INTELLIGENCE PLATFORM</div>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 20 }}>
        {/* System status */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '4px 10px', background: isActive ? 'rgba(239,68,68,0.1)' : 'rgba(16,185,129,0.1)', borderRadius: 20, border: `1px solid ${isActive ? '#ef4444' : '#10b981'}40` }}>
          <div className="pulse-dot" style={{ width: 6, height: 6, borderRadius: '50%', background: isActive ? '#ef4444' : '#10b981' }} />
          <span style={{ fontSize: 11, fontWeight: 600, letterSpacing: 0.5, color: isActive ? '#ef4444' : '#10b981' }}>
            {isActive ? 'ACTIVE CYCLONE' : 'ALL CLEAR'}
          </span>
        </div>

        {/* Clock */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-secondary)', fontSize: 12 }}>
          <Clock size={13} />
          <span style={{ fontVariantNumeric: 'tabular-nums' }}>{now.toUTCString().slice(17, 25)} UTC</span>
        </div>

        {/* Last updated */}
        {lastUpdated && (
          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            Updated {new Date(lastUpdated).toLocaleTimeString()}
          </div>
        )}

        {/* Refresh */}
        <button onClick={onRefresh} style={{ background: 'var(--border)', border: 'none', borderRadius: 6, padding: '6px 8px', cursor: 'pointer', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: 4 }}>
          <RefreshCw size={13} style={{ animation: loading ? 'spin 1s linear infinite' : 'none' }} />
        </button>
      </div>
    </header>
  )
}

// --- Stat Card ---
function StatCard({ icon: Icon, label, value, sub, color = '#1d6ef5', badge, children }) {
  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ width: 28, height: 28, borderRadius: 6, background: `${color}22`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <Icon size={14} color={color} />
          </div>
          <span style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, textTransform: 'uppercase', fontWeight: 600 }}>{label}</span>
        </div>
        {badge && <span style={{ fontSize: 10, padding: '2px 8px', borderRadius: 10, background: `${badge.color}22`, color: badge.color, fontWeight: 700, letterSpacing: 0.5 }}>{badge.text}</span>}
      </div>
      {children || (
        <>
          <div style={{ fontSize: 28, fontWeight: 700, color: '#e8edf8', letterSpacing: -0.5 }}>{value}</div>
          {sub && <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{sub}</div>}
        </>
      )}
    </div>
  )
}

// --- Risk Gauge ---
function RiskGauge({ score, level }) {
  const color = riskColor(level)
  const r = 54; const circ = 2 * Math.PI * r
  const offset = circ - (score / 100) * circ

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
      <svg width={140} height={90} viewBox="-10 -10 160 105">
        {/* Background arc */}
        <path d="M 130 70 A 60 60 0 0 0 10 70" fill="none" stroke="var(--border)" strokeWidth="10" strokeLinecap="round" />
        {/* Score arc */}
        <path d="M 130 70 A 60 60 0 0 0 10 70" fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
          strokeDasharray={`${(score / 100) * 188} 188`}
          style={{ filter: `drop-shadow(0 0 6px ${color})` }} />
        {/* Center */}
        <text x="70" y="62" textAnchor="middle" fontSize="24" fontWeight="700" fill="#e8edf8">{score}</text>
        <text x="70" y="78" textAnchor="middle" fontSize="10" fill={color} fontWeight="600">{level}</text>
      </svg>
    </div>
  )
}

// Recenters the map when the scrub cursor moves
function ScrubRecenter({ position }) {
  const map = useMap()
  useEffect(() => {
    if (position) map.panTo(position, { animate: true, duration: 0.5 })
  }, [position, map])
  return null
}


// --- Risk Factors Panel ---
function RiskFactors({ risk }) {
  if (!risk?.factors?.length) return (
    <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>No risk data available</div>
  )
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {risk.factors.map((f, i) => (
        <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: 8, padding: '8px 10px', background: 'rgba(255,255,255,0.03)', borderRadius: 6, border: '1px solid var(--border)' }}>
          <ChevronRight size={14} color={riskColor(risk.level)} style={{ marginTop: 1, flexShrink: 0 }} />
          <span style={{ fontSize: 13, color: 'var(--text-primary)' }}>{f}</span>
        </div>
      ))}
      {risk.reasoning && (
        <div style={{ marginTop: 4, padding: '8px 10px', background: 'rgba(29,110,245,0.08)', borderRadius: 6, border: '1px solid #1d6ef530', fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
          {risk.reasoning}
        </div>
      )}
    </div>
  )
}

// --- AI Analysis Panel ---
function AIAnalysis({ ai, cyclone }) {
  if (!ai?.summary) return <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>No analysis available</div>
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ padding: '10px 12px', background: 'rgba(29,110,245,0.08)', borderRadius: 6, border: '1px solid #1d6ef530', fontSize: 13, color: 'var(--text-primary)', lineHeight: 1.7 }}>
        {ai.summary}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
        {[['Intensity', ai.intensity], ['Trend', ai.trend], ['Movement', ai.movement], ['Forecast', ai.forecast_summary]].map(([k, v]) => v && (
          <div key={k} style={{ padding: '8px 10px', background: 'rgba(255,255,255,0.03)', borderRadius: 6, border: '1px solid var(--border)' }}>
            <div style={{ fontSize: 10, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 3 }}>{k.toUpperCase()}</div>
            <div style={{ fontSize: 12, color: 'var(--text-primary)' }}>{v}</div>
          </div>
        ))}
      </div>
      {ai.confidence != null && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>DATA CONFIDENCE</div>
          <div style={{ flex: 1, height: 4, background: 'var(--border)', borderRadius: 2, overflow: 'hidden' }}>
            <div style={{ width: `${ai.confidence}%`, height: '100%', background: '#1d6ef5', borderRadius: 2 }} />
          </div>
          <span style={{ fontSize: 11, color: '#1d6ef5', fontWeight: 600 }}>{ai.confidence}%</span>
        </div>
      )}
    </div>
  )
}

// --- Active Alerts Panel ---
function AlertsPanel({ alerts }) {
  if (!alerts?.length) return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--text-muted)', fontSize: 13 }}>
      <div style={{ width: 8, height: 8, borderRadius: '50%', background: '#10b981' }} />
      No active alerts — system nominal
    </div>
  )
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {alerts.map((a) => {
        const color = severityColor(a.severity)
        return (
          <div key={a.id} style={{ padding: '12px 14px', borderRadius: 8, background: `${color}11`, border: `1px solid ${color}40` }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
              <AlertTriangle size={14} color={color} />
              <span style={{ fontWeight: 700, fontSize: 12, color, letterSpacing: 0.5 }}>{a.severity}</span>
              <span style={{ fontSize: 13, color: 'var(--text-primary)', fontWeight: 600 }}>{a.title}</span>
            </div>
            <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6, marginBottom: 8 }}>{a.message}</p>
            {a.actions?.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                {a.actions.map((act, i) => (
                  <div key={i} style={{ display: 'flex', gap: 6, fontSize: 12, color: 'var(--text-secondary)' }}>
                    <span style={{ color }}>›</span> {act}
                  </div>
                ))}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

// --- Impact Locations Panel ---
function ImpactPanel({ impact }) {
  const locations = impact?.locations || []
  const actions = impact?.actions || []
  if (!locations.length && !actions.length) return (
    <div style={{ color: 'var(--text-muted)', fontSize: 13 }}>No impact data available</div>
  )
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {locations.length > 0 && (
        <div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 6 }}>AFFECTED LOCATIONS</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {locations.map((l, i) => (
              <span key={i} style={{ padding: '3px 10px', background: 'rgba(239,68,68,0.1)', border: '1px solid #ef444440', borderRadius: 12, fontSize: 12, color: '#ef4444' }}>{l}</span>
            ))}
          </div>
        </div>
      )}
      {actions.length > 0 && (
        <div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 6 }}>RESPONSE ACTIONS</div>
          {actions.slice(0, 5).map((a, i) => (
            <div key={i} style={{ display: 'flex', gap: 8, padding: '6px 0', borderBottom: '1px solid var(--border)', fontSize: 12 }}>
              <span style={{ color: 'var(--text-muted)', minWidth: 16, fontVariantNumeric: 'tabular-nums' }}>P{a.priority}</span>
              <span style={{ color: 'var(--text-primary)' }}>{a.action}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// --- Chat Panel ---
function ChatPanel({ dashData }) {
  const [messages, setMessages] = useState([
    { role: 'assistant', text: 'Cyclone AI ready. Ask me about the current situation, risk levels, or what actions to take.' }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const send = async () => {
    if (!input.trim() || loading) return
    const q = input.trim()
    setInput('')
    setMessages(m => [...m, { role: 'user', text: q }])
    setLoading(true)
    try {
      const { data } = await api.post('/assistant', { question: q, context: { active: dashData?.active, cyclone_name: dashData?.cyclone?.name, risk_level: dashData?.risk?.level, risk_score: dashData?.risk?.score, wind_kph: dashData?.cyclone?.wind?.kph } })
      setMessages(m => [...m, { role: 'assistant', text: data.answer, aiPowered: data.ai_powered }])
    } catch {
      setMessages(m => [...m, { role: 'assistant', text: 'Unable to reach the AI assistant. Check backend connectivity.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 10, paddingBottom: 8 }}>
        {messages.map((m, i) => (
          <div key={i} style={{ display: 'flex', gap: 8, alignItems: 'flex-start', flexDirection: m.role === 'user' ? 'row-reverse' : 'row' }}>
            <div style={{ width: 26, height: 26, borderRadius: '50%', background: m.role === 'user' ? '#1d6ef5' : '#1e2d4a', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, marginTop: 1 }}>
              {m.role === 'user' ? <User size={13} color="white" /> : <Bot size={13} color="#8899bb" />}
            </div>
            <div style={{ maxWidth: '80%', padding: '8px 12px', borderRadius: m.role === 'user' ? '12px 12px 2px 12px' : '12px 12px 12px 2px', background: m.role === 'user' ? '#1d6ef5' : 'var(--bg-card-hover)', border: '1px solid var(--border)', fontSize: 13, lineHeight: 1.6, color: 'var(--text-primary)' }}>
              {m.text}
              {m.aiPowered === true && <span style={{ display: 'block', fontSize: 10, color: '#8899bb', marginTop: 3 }}>✦ Gemini</span>}
              {m.aiPowered === false && <span style={{ display: 'block', fontSize: 10, color: '#4a5a7a', marginTop: 3 }}>Rule-based mode</span>}
            </div>
          </div>
        ))}
        {loading && (
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <div style={{ width: 26, height: 26, borderRadius: '50%', background: '#1e2d4a', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Bot size={13} color="#8899bb" />
            </div>
            <div style={{ padding: '8px 14px', background: 'var(--bg-card-hover)', border: '1px solid var(--border)', borderRadius: '12px 12px 12px 2px', color: 'var(--text-muted)', fontSize: 13 }}>
              Analyzing...
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <div style={{ display: 'flex', gap: 8, paddingTop: 10, borderTop: '1px solid var(--border)' }}>
        <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()}
          placeholder="Ask about the cyclone..."
          style={{ flex: 1, background: 'var(--bg-card-hover)', border: '1px solid var(--border)', borderRadius: 6, padding: '8px 12px', color: 'var(--text-primary)', fontSize: 13, outline: 'none' }} />
        <button onClick={send} disabled={loading || !input.trim()}
          style={{ background: '#1d6ef5', border: 'none', borderRadius: 6, padding: '8px 14px', cursor: 'pointer', color: 'white', display: 'flex', alignItems: 'center', gap: 4, opacity: loading || !input.trim() ? 0.5 : 1 }}>
          <Send size={14} />
        </button>
      </div>
    </div>
  )
}

// --- No Cyclone State ---
function NoCyclone({ message }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: 200, gap: 12, color: 'var(--text-muted)' }}>
      <div style={{ width: 48, height: 48, borderRadius: '50%', background: 'rgba(16,185,129,0.1)', border: '1px solid #10b98130', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Shield size={22} color="#10b981" />
      </div>
      <div style={{ fontSize: 15, color: '#10b981', fontWeight: 600 }}>{message || 'No Active Cyclone'}</div>
      <div style={{ fontSize: 12, color: 'var(--text-muted)', textAlign: 'center', maxWidth: 320 }}>
        The monitored region is clear. The dashboard will update automatically when a tropical cyclone is detected.
      </div>
    </div>
  )
}

// --- Setup Banner ---
function SetupBanner({ message }) {
  return (
    <div style={{ padding: '10px 16px', background: 'rgba(245,158,11,0.1)', border: '1px solid #f59e0b40', borderRadius: 8, display: 'flex', gap: 10, alignItems: 'flex-start', marginBottom: 16 }}>
      <Info size={16} color="#f59e0b" style={{ marginTop: 1, flexShrink: 0 }} />
      <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
        <strong style={{ color: '#f59e0b' }}>Setup required:</strong> {message}
        <span style={{ display: 'block', marginTop: 4, fontSize: 12, color: 'var(--text-muted)' }}>
          Add <code style={{ background: 'var(--border)', padding: '0 4px', borderRadius: 3 }}>AMBEE_API_KEY</code> (and optionally <code style={{ background: 'var(--border)', padding: '0 4px', borderRadius: 3 }}>GEMINI_API_KEY</code>) to <code style={{ background: 'var(--border)', padding: '0 4px', borderRadius: 3 }}>backend/.env</code> and restart.
        </span>
      </div>
    </div>
  )
}

// ============================================================
// MAP DATA ADAPTER
// Converts the existing /dashboard response into the format
// expected by components/CycloneMap.jsx
// ============================================================

function buildMapData(data) {
  const cyclone = data?.cyclone

  if (!cyclone) {
    return {
      track: [],
      riskByIndex: [],
      center: [15.5, 85.0],
    }
  }

  const currentPosition = cyclone.current_position

  // Existing historical track from backend
  const historicalTrack = Array.isArray(cyclone.track)
    ? cyclone.track
        .map((point) => ({
          lat: Number(point.lat),
          lng: Number(point.lng ?? point.lon),
          timestamp: point.timestamp ?? point.observed_at ?? point.time,
          category:
            point.category ??
            point.risk?.category ??
            cyclone.category ??
            data?.risk?.level,
          windKmh:
            point.windKmh ??
            point.wind_kmh ??
            (point.wind_kt != null
              ? Number(point.wind_kt) * 1.852
              : null),
        }))
        .filter(
          (point) =>
            Number.isFinite(point.lat) &&
            Number.isFinite(point.lng)
        )
    : []

  // Current cyclone position
  const currentPoint =
    currentPosition?.lat != null &&
    (currentPosition?.lng != null || currentPosition?.lon != null)
      ? {
          lat: Number(currentPosition.lat),
          lng: Number(
            currentPosition.lng ?? currentPosition.lon
          ),
          timestamp:
            currentPosition.timestamp ??
            cyclone.observed_at ??
            cyclone.timestamp ??
            new Date().toISOString(),
          category:
            cyclone.risk?.category ??
            cyclone.category ??
            data?.risk?.level ??
            'LOW',
          windKmh:
            cyclone.wind?.kph != null
              ? Number(cyclone.wind.kph)
              : cyclone.wind?.kt != null
                ? Number(cyclone.wind.kt) * 1.852
                : null,
        }
      : null

  let track = [...historicalTrack]

  // Avoid adding the current point twice
  if (currentPoint) {
    const last = track[track.length - 1]

    const isDuplicate =
      last &&
      Math.abs(last.lat - currentPoint.lat) < 0.0001 &&
      Math.abs(last.lng - currentPoint.lng) < 0.0001

    if (!isDuplicate) {
      track.push(currentPoint)
    }
  }

  // If there is no historical track, at least show current cyclone
  if (track.length === 0 && currentPoint) {
    track = [currentPoint]
  }

  // ----------------------------------------------------------
  // Risk data
  // ----------------------------------------------------------

  const risk = data?.risk || {}

  const riskScoreMap = {
    LOW: 20,
    MODERATE: 50,
    HIGH: 75,
    EXTREME: 95,
  }

  const currentRiskCategory =
    risk.level ??
    cyclone.risk?.category ??
    cyclone.category ??
    'LOW'

  const currentScore =
    risk.score ??
    riskScoreMap[currentRiskCategory] ??
    20

  const currentConfidence =
    risk.confidence ??
    cyclone.risk?.confidence ??
    0.5

  const riskByIndex = track.map((point, index) => {
    const category = point.category ?? currentRiskCategory

    return {
      score:
        index === track.length - 1
          ? Number(currentScore)
          : riskScoreMap[category] ?? 20,

      confidence:
        index === track.length - 1
          ? Number(currentConfidence)
          : 0.5,
    }
  })

  const center =
    currentPoint
      ? [currentPoint.lat, currentPoint.lng]
      : track.length
        ? [track[track.length - 1].lat, track[track.length - 1].lng]
        : [15.5, 85.0]

  return {
    track,
    riskByIndex,
    center,
  }
}

// --- Main App ---
export default function App() {
  const queryClient = useQueryClient()
  const [lastUpdated, setLastUpdated] = useState(null)

  const { data, isLoading: loading, error } = useQuery({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    refetchInterval: REFRESH_INTERVAL,
    onSuccess: (result) => setLastUpdated(result?.timestamp || new Date().toISOString()),
  })
  const fetchData = () => queryClient.invalidateQueries({ queryKey: ['dashboard'] })

  const cyclone = data?.cyclone
  const risk = data?.risk || { score: 0, level: 'LOW', factors: [] }
  const ai = data?.ai_analysis || data?.ai || {}
  const alerts = data?.alerts || (data?.warning ? [data.warning] : [])
  const impact = data?.impact || { actions: data?.response_plan?.actions || [] }
  const isActive = data?.cyclone?.active ?? data?.active ?? false
  const noKey = data?.message?.includes('AMBEE_API_KEY')
  const mapData = buildMapData(data)

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-base)' }}>
      <Header data={data} lastUpdated={lastUpdated} loading={loading} onRefresh={fetchData} />

      <main style={{ padding: '20px', maxWidth: 1600, margin: '0 auto' }}>
        {/* Setup banner */}
        {noKey && <SetupBanner message={data?.message} />}

        {/* Error banner */}
        {error && (
          <div style={{ padding: '10px 16px', background: 'rgba(239,68,68,0.1)', border: '1px solid #ef444440', borderRadius: 8, marginBottom: 16, display: 'flex', gap: 10, alignItems: 'center' }}>
            <AlertCircle size={15} color="#ef4444" />
            <span style={{ fontSize: 13, color: '#ef4444' }}>Connection error: {error}</span>
          </div>
        )}

        {loading && !data && (
          <div className="card" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, minHeight: 100, marginBottom: 16, color: 'var(--text-secondary)' }}>
            <RefreshCw size={16} style={{ animation: 'spin 1s linear infinite' }} />
            Loading dashboard data...
          </div>
        )}

        {/* --- Top stats row --- */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12, marginBottom: 16 }}>
          {/* Cyclone name/category */}
          <StatCard icon={Radio} label="Active Cyclone" color={isActive ? '#ef4444' : '#10b981'}
            badge={isActive ? { text: cyclone?.category || 'TC', color: '#ef4444' } : { text: 'CLEAR', color: '#10b981' }}>
            <div style={{ fontSize: 24, fontWeight: 700, color: isActive ? '#ef4444' : '#10b981' }}>
              {isActive ? (cyclone?.name || 'UNNAMED') : 'NONE'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {isActive ? `ID: ${cyclone?.id || '—'}` : 'No active system detected'}
            </div>
          </StatCard>

          {/* Risk score */}
          <StatCard icon={Shield} label="Risk Score" color={riskColor(risk.level)}
            badge={{ text: risk.level, color: riskColor(risk.level) }}>
            <div style={{ fontSize: 32, fontWeight: 700, color: riskColor(risk.level) }}>{risk.score}<span style={{ fontSize: 16, color: 'var(--text-muted)' }}>/100</span></div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Deterministic risk assessment</div>
          </StatCard>

          {/* Wind speed */}
          <StatCard icon={Wind} label="Wind Speed" color="#1d6ef5">
            <div style={{ fontSize: 28, fontWeight: 700, color: '#e8edf8' }}>
              {isActive ? fmt(cyclone?.wind?.kph, ' kph', 0) : '—'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {isActive && cyclone?.wind?.kts ? `${fmt(cyclone.wind.kts, ' kts', 0)} · Gust: ${fmt(cyclone?.wind?.gust_kph, ' kph', 0)}` : 'No active cyclone'}
            </div>
          </StatCard>

          {/* Position */}
          <StatCard icon={MapPin} label="Current Position" color="#8b5cf6">
            <div style={{ fontSize: 18, fontWeight: 700, color: '#e8edf8', lineHeight: 1.3 }}>
              {isActive && cyclone?.current_position?.lat ? (
                <>{fmt(cyclone.current_position.lat, '°N', 2)}<br />{fmt(cyclone.current_position.lng, '°E', 2)}</>
              ) : '—'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {isActive && cyclone?.movement?.direction ? `Moving ${cyclone.movement.direction}` : 'Indian Ocean'}
            </div>
          </StatCard>

          {/* Pressure */}
          <StatCard icon={Thermometer} label="Pressure" color="#10b981">
            <div style={{ fontSize: 28, fontWeight: 700, color: '#e8edf8' }}>
              {isActive ? fmt(cyclone?.pressure?.mb, ' mb', 0) : '—'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Central pressure</div>
          </StatCard>
        </div>

        

        {/* --- Main content grid --- */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 380px', gap: 16, marginBottom: 16 }}>
          {/* ============================================================
    SATELLITE CYCLONE MAP
    ============================================================ */}

<div
  className="card"
  style={{
    padding: 0,
    overflow: 'hidden',
    height: 420,
    position: 'relative',
  }}
>
  <div
    style={{
      position: 'absolute',
      top: 10,
      left: 10,
      zIndex: 1000,
      padding: '5px 10px',
      background: 'rgba(10,14,26,0.85)',
      borderRadius: 6,
      border: '1px solid var(--border)',
      fontSize: 11,
      color: 'white',
      letterSpacing: 0.5,
      display: 'flex',
      alignItems: 'center',
      gap: 6,
    }}
  >
    <Eye size={11} />
    {isActive
      ? 'LIVE SATELLITE · CYCLONE TRACK'
      : 'SATELLITE VIEW · INDIAN OCEAN'}
  </div>

  <div
    style={{
      position: 'absolute',
      top: 10,
      right: 10,
      zIndex: 1000,
      padding: '5px 9px',
      background: 'rgba(10,14,26,0.85)',
      borderRadius: 6,
      border: '1px solid var(--border)',
      fontSize: 10,
      color: '#cbd5e1',
    }}
  >
    NASA GIBS · VIIRS
  </div>

  <CycloneMap
    track={mapData.track}
    riskByIndex={mapData.riskByIndex}
    center={mapData.center}
    height="420px"
  />
</div>

          {/* Right sidebar */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* Risk Gauge */}
            <div className="card">
              <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
                <BarChart3 size={12} /> RISK ASSESSMENT
              </div>
              <RiskGauge score={risk.score} level={risk.level} />
            </div>

            {/* AI Summary card */}
            <div className="card" style={{ flex: 1 }}>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 10, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Zap size={12} color="#1d6ef5" /> AI SITUATION OVERVIEW
              </div>
              {isActive
                ? <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.7 }}>{ai.summary}</div>
                : <div style={{ fontSize: 13, color: 'var(--text-muted)' }}>{ai.summary || 'Monitoring for cyclone activity...'}</div>
              }
              {ai.trend && (
                <div style={{ marginTop: 10, display: 'flex', gap: 6 }}>
                  <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>TREND</span>
                  <span style={{ fontSize: 11, color: ai.trend === 'strengthening' ? '#ef4444' : ai.trend === 'weakening' ? '#10b981' : '#f59e0b', fontWeight: 600, textTransform: 'uppercase' }}>{ai.trend}</span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* --- Bottom panels row --- */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 16 }}>
          {/* Risk Factors */}
          <div className="card">
            <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
              <Target size={12} /> RISK FACTORS
            </div>
            <RiskFactors risk={risk} />
          </div>

          {/* AI Analysis Detail */}
          <div className="card">
            <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
              <Activity size={12} /> DETAILED ANALYSIS
            </div>
            {isActive ? <AIAnalysis ai={ai} cyclone={cyclone} /> : <NoCyclone />}
          </div>

          {/* Impact Panel */}
          <div className="card">
            <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
              <Navigation size={12} /> IMPACT & RESPONSE
            </div>
            {isActive ? <ImpactPanel impact={impact} /> : <NoCyclone />}
          </div>

          {/* Alerts */}
          <div className="card">
            <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
              <AlertTriangle size={12} /> ACTIVE ALERTS
            </div>
            <AlertsPanel alerts={alerts} />
          </div>
        </div>

        {/* --- Chat panel --- */}
        <div className="card" style={{ marginTop: 16, height: 380 }}>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', letterSpacing: 0.5, marginBottom: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
            <MessageSquare size={12} color="#1d6ef5" /> ASK CYCLONE AI
            <span style={{ marginLeft: 'auto', fontSize: 10, color: 'var(--text-muted)' }}>Powered by Gemini when configured</span>
          </div>
          <div style={{ height: 'calc(100% - 30px)' }}>
            <ChatPanel dashData={data} />
          </div>
        </div>
      </main>
    </div>
  )
}