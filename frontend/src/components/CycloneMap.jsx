// frontend/src/components/CycloneMap.jsx
//
// zoom.earth's cyclone-spiral look comes from real satellite imagery, not
// a drawn shape. This version uses NASA GIBS (gibs.earthdata.nasa.gov) —
// free, no API key, no signup — as the base layer, date-matched to
// whatever point in the track is active. That's what actually shows the
// storm's real cloud structure, including the spiral, when one is present.
//
// Trade-off vs zoom.earth: GIBS is a daily satellite composite, not a
// live minute-by-minute feed, so during replay you'll see one real image
// per day rather than continuous motion. For a hackathon demo this reads
// as "genuine satellite data" rather than "fake decoration," which is the
// more defensible story anyway.
//
// npm install react-leaflet leaflet

import { useState, useEffect, useRef, useMemo } from "react";
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Circle,
  Popup,
  useMap,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";

const CATEGORY_COLORS = {
  low: "#4fc3f7",
  moderate: "#ffee58",
  high: "#fb8c00",
  extreme: "#e53935",
  default: "#90a4ae",
};

function colorFor(category) {
  return CATEGORY_COLORS[(category || "").toLowerCase()] || CATEGORY_COLORS.default;
}

// NASA GIBS true-color satellite composite, one tile layer per calendar date.
// VIIRS gives sharper cloud detail than MODIS; both are free/keyless.
function gibsUrl(dateStr) {
  return `https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_SNPP_CorrectedReflectance_TrueColor/default/${dateStr}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`;
}

function toDateStr(timestamp) {
  const d = timestamp ? new Date(timestamp) : new Date();
  // GIBS imagery usually lags ~1 day behind "today" — fall back a day if
  // no timestamp is given (live/current case) so the tile actually exists.
  if (!timestamp) d.setDate(d.getDate() - 1);
  return d.toISOString().slice(0, 10);
}

function Recenter({ position }) {
  const map = useMap();
  useEffect(() => {
    if (position) map.panTo(position, { animate: true, duration: 0.6 });
  }, [position, map]);
  return null;
}

export default function CycloneMap({
  track = [],          // [{ lat, lng, timestamp, category, windKmh }]
  riskByIndex = [],     // [{ score, confidence }] same length as track
  center = [15.5, 85.0],
  height = "70vh",
}) {
const [activeIdx, setActiveIdx] = useState(
  Math.max(track.length - 1, 0)
)

const [playing, setPlaying] = useState(false)
const timerRef = useRef(null)
const isHistorical = track.length > 1

// Dashboard data arrives asynchronously.
// Reset the active point whenever the track changes.
useEffect(() => {
  setActiveIdx(Math.max(track.length - 1, 0))
}, [track.length])

  useEffect(() => {
    if (playing) {
      timerRef.current = setInterval(() => {
        setActiveIdx((i) => {
          if (i >= track.length - 1) {
            setPlaying(false);
            return i;
          }
          return i + 1;
        });
      }, 900); // slower than before — satellite tiles reload per step
    }
    return () => clearInterval(timerRef.current);
  }, [playing, track.length]);

  const activePoint = track[activeIdx];
  const activeRisk = riskByIndex[activeIdx];
  const satelliteDate = toDateStr(activePoint?.timestamp);

  const coneRadius = useMemo(() => {
    if (!activeRisk) return 0;
    const uncertainty = 1 - (activeRisk.confidence ?? 0.5);
    return 50000 + uncertainty * 250000;
  }, [activeRisk]);

  return (
    <div style={{ position: "relative" }}>
      <MapContainer
        center={activePoint ? [activePoint.lat, activePoint.lng] : center}
        zoom={5}
        style={{ height, width: "100%", borderRadius: 12, background: "#0b1220" }}
        preferCanvas
      >
        {/* Real satellite imagery, date-matched to the active track point */}
        <TileLayer
          key={satelliteDate /* forces reload when the date changes */}
          url={gibsUrl(satelliteDate)}
          attribution="Imagery: NASA EOSDIS GIBS / VIIRS"
          maxNativeZoom={9}
        />

        {track.slice(0, activeIdx + 1).map((pt, i) => {
          if (i === 0) return null;
          const prev = track[i - 1];
          return (
            <Polyline
              key={`seg-${i}`}
              positions={[[prev.lat, prev.lng], [pt.lat, pt.lng]]}
              pathOptions={{ color: colorFor(pt.category), weight: 3 }}
            />
          );
        })}

        {track.slice(0, activeIdx).map((pt, i) => (
          <CircleMarker
            key={`pt-${i}`}
            center={[pt.lat, pt.lng]}
            radius={4}
            pathOptions={{ color: colorFor(pt.category), fillOpacity: 0.85 }}
          />
        ))}

        {activePoint && (
          <>
            <Circle
              center={[activePoint.lat, activePoint.lng]}
              radius={coneRadius}
              pathOptions={{
                color: "#ff1744",
                fillColor: "#ff1744",
                fillOpacity: 0.1,
                dashArray: "6 6",
              }}
            />
            <CircleMarker
              center={[activePoint.lat, activePoint.lng]}
              radius={9}
              pathOptions={{ color: colorFor(activePoint.category), fillOpacity: 1, className: "cyclone-pulse" }}
            >
              <Popup>
                <strong>{activePoint.category || "Unknown"}</strong>
                <br />
                Wind: {activePoint.windKmh ?? "—"} km/h
                <br />
                AI risk: {activeRisk?.score ?? "—"} / 100
                <br />
                Confidence: {activeRisk ? `${Math.round(activeRisk.confidence * 100)}%` : "—"}
                <br />
                Satellite date: {satelliteDate}
              </Popup>
            </CircleMarker>
            <Recenter position={[activePoint.lat, activePoint.lng]} />
          </>
        )}
      </MapContainer>

      {isHistorical && (
        <div
          style={{
            position: "absolute", bottom: 12, left: 12, right: 12,
            background: "rgba(20,20,20,0.75)", borderRadius: 10, padding: "8px 12px",
            display: "flex", alignItems: "center", gap: 10, color: "white", fontSize: 13, zIndex: 1000,
          }}
        >
          <button onClick={() => setPlaying((p) => !p)} style={{ cursor: "pointer" }}>
            {playing ? "⏸" : "▶"}
          </button>
          <input
            type="range" min={0} max={track.length - 1} value={activeIdx}
            onChange={(e) => setActiveIdx(Number(e.target.value))}
            style={{ flex: 1 }}
          />
          <span>{activePoint?.timestamp ? new Date(activePoint.timestamp).toLocaleDateString() : `${activeIdx + 1}/${track.length}`}</span>
        </div>
      )}

      <style>{`
        .cyclone-pulse { animation: cyclonePulse 1.4s ease-out infinite; }
        @keyframes cyclonePulse {
          0%   { filter: drop-shadow(0 0 0px currentColor); }
          70%  { filter: drop-shadow(0 0 10px currentColor); }
          100% { filter: drop-shadow(0 0 0px currentColor); }
        }
      `}</style>
    </div>
  );
}