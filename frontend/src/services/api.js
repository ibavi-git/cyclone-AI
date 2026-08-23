import axios from 'axios'
import { API_BASE } from '../config/api'

const api = axios.create({
  baseURL: API_BASE,
  timeout: 10000,
  headers: { Accept: 'application/json' },
})

api.interceptors.response.use(
  (response) => {
    const contentType = response.headers['content-type'] || ''
    if (!contentType.includes('application/json')) {
      const body = typeof response.data === 'string' ? response.data : JSON.stringify(response.data)
      const error = new Error(`Expected JSON but received: ${body.substring(0, 300)}`)
      error.response = response
      throw error
    }
    return response
  },
  (error) => {
    if (error.response) {
      const { response } = error
      const contentType = response.headers['content-type'] || 'unknown'
      const body = typeof response.data === 'string' ? response.data : JSON.stringify(response.data)
      error.message = `${error.message} (${response.config?.url}, ${response.status}, ${contentType}): ${body.substring(0, 300)}`
    } else if (error.request) {
      error.message = `No response from ${error.config?.baseURL || API_BASE}`
    }
    console.error(error)
    return Promise.reject(error)
  },
)

export const getDashboard = async () => {
  const response = await api.get('/dashboard')
  const dashboard = response.data?.data ?? response.data
  const toPoints = (geoJson) => (geoJson?.features || [])
    .filter((feature) => feature.geometry?.type === 'Point')
    .map((feature) => ({
      lat: feature.geometry.coordinates[1],
      lng: feature.geometry.coordinates[0],
      ...feature.properties,
    }))

  const warning = dashboard.warning
  const risk = dashboard.risk || {}
  const cyclone = dashboard.cyclone || {}
  return {
    ...dashboard,
    cyclone,
    active: Boolean(cyclone.name || cyclone.current_position?.lat),
    track: toPoints(dashboard.track),
    forecast: toPoints(dashboard.forecast),
    risk: {
      ...risk,
      score: risk.score ?? risk.risk_score ?? 0,
      level: risk.level ?? risk.risk_level ?? 'LOW',
    },
    ai: dashboard.ai_analysis || {},
    alerts: warning ? [{ ...warning, id: 'current-warning', actions: warning.recommended_actions }] : [],
    impact: {
      locations: risk.affected_regions || [],
      actions: dashboard.response_plan?.actions || [],
    },
  }
}

export default api
