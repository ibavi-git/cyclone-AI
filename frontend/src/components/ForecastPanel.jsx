import { BrainCircuit, TrendingUp, Sparkles, MapPinned } from "lucide-react"
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceDot,
} from "recharts"
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"

const SOURCE_LABEL = {
  ml_model: "ML MODEL",
  trend_fallback: "TREND ESTIMATE",
  insufficient_data: "NO DATA",
}

const SOURCE_VARIANT = {
  ml_model: "primary",
  trend_fallback: "moderate",
  insufficient_data: "neutral",
}

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  const point = payload[0].payload
  return (
    <div className="rounded-lg border border-border bg-card px-3 py-2 text-xs shadow-xl">
      <p className="mb-1 font-semibold text-foreground">{label}</p>
      {point.wind_kph != null && (
        <p className="text-muted-foreground">
          Wind: <span className="font-mono text-foreground">{point.wind_kph} kph</span>
        </p>
      )}
      {point.is_prediction && <p className="mt-1 text-primary">Predicted</p>}
    </div>
  )
}

export function ForecastPanel({ forecast }) {
  if (!forecast) return null

  const { source, model_loaded, predicted_wind_kph, predicted_risk_score, predicted_risk_level, trend, predicted_affected_areas, narrative, disclaimer, horizon_hours } = forecast

  const hasTrend = trend && trend.length > 0
  const predictedIndex = hasTrend ? trend.findIndex((t) => t.is_prediction) : -1

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-1.5">
          <BrainCircuit className="h-3.5 w-3.5" /> ML Wind &amp; Risk Forecast
        </CardTitle>
        <Badge variant={SOURCE_VARIANT[source] || "neutral"}>{SOURCE_LABEL[source] || source}</Badge>
      </CardHeader>
      <CardContent className="space-y-4">
        {!hasTrend ? (
          <p className="text-sm text-muted-foreground">
            {disclaimer || "Not enough historical data to forecast a trend yet."}
          </p>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-border bg-muted/40 p-3">
                <p className="text-[10px] uppercase text-muted-foreground">Predicted Wind (+{horizon_hours}h)</p>
                <p className="mt-1 font-mono text-xl font-bold text-foreground">
                  {predicted_wind_kph != null ? `${predicted_wind_kph}` : "—"}
                  <span className="ml-1 text-xs font-normal text-muted-foreground">kph</span>
                </p>
              </div>
              <div className="rounded-lg border border-border bg-muted/40 p-3">
                <p className="text-[10px] uppercase text-muted-foreground">Predicted Risk</p>
                <p className="mt-1 font-mono text-xl font-bold text-foreground">
                  {predicted_risk_score != null ? predicted_risk_score : "—"}
                  <span className="ml-1 text-xs font-normal text-muted-foreground">/100</span>
                </p>
              </div>
              <div className="col-span-2 flex items-center rounded-lg border border-border bg-muted/40 p-3 sm:col-span-1">
                {predicted_risk_level ? (
                  <Badge level={predicted_risk_level}>{predicted_risk_level}</Badge>
                ) : (
                  <span className="text-xs text-muted-foreground">Level unavailable</span>
                )}
              </div>
            </div>

            <div className="h-48 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={trend} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="windFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="hsl(199 89% 55%)" stopOpacity={0.35} />
                      <stop offset="100%" stopColor="hsl(199 89% 55%)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 25% 18%)" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: "hsl(215 15% 60%)", fontSize: 10 }} axisLine={{ stroke: "hsl(222 25% 18%)" }} tickLine={false} />
                  <YAxis tick={{ fill: "hsl(215 15% 60%)", fontSize: 10 }} axisLine={false} tickLine={false} width={36} />
                  <Tooltip content={<CustomTooltip />} />
                  <Area type="monotone" dataKey="wind_kph" stroke="none" fill="url(#windFill)" />
                  <Line
                    type="monotone"
                    dataKey="wind_kph"
                    stroke="hsl(199 89% 55%)"
                    strokeWidth={2}
                    dot={{ r: 3, fill: "hsl(199 89% 55%)" }}
                    connectNulls
                  />
                  {predictedIndex >= 0 && trend[predictedIndex]?.wind_kph != null && (
                    <ReferenceDot
                      x={trend[predictedIndex].label}
                      y={trend[predictedIndex].wind_kph}
                      r={5}
                      fill="hsl(38 92% 50%)"
                      stroke="hsl(222 47% 6%)"
                      strokeWidth={2}
                    />
                  )}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </>
        )}

        {narrative && (
          <div className="flex items-start gap-2 rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm text-foreground">
            <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
            <p>{narrative}</p>
          </div>
        )}

        {predicted_affected_areas?.length > 0 && (
          <div>
            <p className="mb-2 flex items-center gap-1.5 text-[10px] uppercase text-muted-foreground">
              <MapPinned className="h-3 w-3" /> Predicted Affected Areas
            </p>
            <ul className="space-y-1.5">
              {predicted_affected_areas.map((area, i) => (
                <li key={i} className="flex items-center justify-between rounded-md bg-muted/40 px-2.5 py-1.5 text-xs">
                  <span className="text-foreground">{area.name}</span>
                  <span className="flex items-center gap-2">
                    {area.projected_distance_km != null && (
                      <span className="font-mono text-muted-foreground">~{area.projected_distance_km} km</span>
                    )}
                    <Badge level={area.predicted_impact_level}>{area.predicted_impact_level}</Badge>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        <p className="flex items-center gap-1.5 text-[10px] leading-relaxed text-muted-foreground">
          <TrendingUp className="h-3 w-3 shrink-0" />
          {disclaimer}
          {!model_loaded && source !== "insufficient_data" && " Load a trained model to enable real ML predictions."}
        </p>
      </CardContent>
    </Card>
  )
}
