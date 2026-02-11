import { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  AreaChart,
  Area,
} from "recharts";

const distributionData = [
  { range: "0–20", count: 28 },
  { range: "20–40", count: 31 },
  { range: "40–60", count: 39 },
  { range: "60–80", count: 28 },
  { range: "80–100", count: 24 },
];

const densityData = [
  { midpoint: 10, count: 28 },
  { midpoint: 30, count: 31 },
  { midpoint: 50, count: 39 },
  { midpoint: 70, count: 28 },
  { midpoint: 90, count: 24 },
];

const total = distributionData.reduce((s, d) => s + d.count, 0);
const COLORS = { primary: "#7A1C2E", muted: "#666", inactive: "#999" };

const CustomTooltip = ({ active, payload, label, showPercent = false }) => {
  if (!active || !payload?.length) return null;
  const count = payload[0]?.value ?? 0;
  const pct = total ? ((count / total) * 100).toFixed(1) : 0;
  return (
    <div className="graphisme-tooltip">
      {label && <div className="graphisme-tooltip-label">{label}</div>}
      <div>Count: {count}</div>
      {showPercent && <div>% of total: {pct}%</div>}
    </div>
  );
};

export default function GraphismeSection() {
  const [view, setView] = useState("histogram");

  return (
    <section className="graphisme-section">
      <h2 className="graphisme-title">Graphisme</h2>
      <p className="graphisme-subtitle">A visual interpretation of engagement distribution</p>

      <div className="graphisme-toggle">
        <button
          type="button"
          className={`graphisme-toggle-btn ${view === "histogram" ? "active" : ""}`}
          onClick={() => setView("histogram")}
        >
          Histogram
        </button>
        <button
          type="button"
          className={`graphisme-toggle-btn ${view === "density" ? "active" : ""}`}
          onClick={() => setView("density")}
        >
          Density
        </button>
      </div>

      <div className="graphisme-chart-wrap">
        {view === "histogram" && (
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={distributionData} margin={{ top: 16, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" horizontal={false} />
              <XAxis
                dataKey="range"
                tick={{ fontFamily: "system-ui", fontSize: 12, fill: COLORS.muted }}
                axisLine={{ stroke: "#e5e5e5" }}
                tickLine={false}
              />
              <YAxis
                tick={{ fontFamily: "system-ui", fontSize: 12, fill: COLORS.muted }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip content={<CustomTooltip showPercent />} />
              <Bar
                dataKey="count"
                fill={COLORS.primary}
                radius={[4, 4, 0, 0]}
                animationDuration={600}
                animationBegin={0}
              />
            </BarChart>
          </ResponsiveContainer>
        )}

        {view === "density" && (
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={densityData} margin={{ top: 16, right: 16, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={COLORS.primary} stopOpacity={0.25} />
                  <stop offset="100%" stopColor={COLORS.primary} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" horizontal={false} />
              <XAxis
                dataKey="midpoint"
                tick={{ fontFamily: "system-ui", fontSize: 12, fill: COLORS.muted }}
                axisLine={{ stroke: "#e5e5e5" }}
                tickLine={false}
                tickFormatter={(v) => `${v}`}
              />
              <YAxis
                tick={{ fontFamily: "system-ui", fontSize: 12, fill: COLORS.muted }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                content={({ active, payload, label }) => (
                  <CustomTooltip
                    active={active}
                    payload={payload}
                    label={label ? `Score ~${label}` : null}
                    showPercent
                  />
                )}
              />
              <Area
                type="monotone"
                dataKey="count"
                stroke={COLORS.primary}
                strokeWidth={2}
                fill="url(#areaFill)"
                animationDuration={600}
                animationBegin={0}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </section>
  );
}
