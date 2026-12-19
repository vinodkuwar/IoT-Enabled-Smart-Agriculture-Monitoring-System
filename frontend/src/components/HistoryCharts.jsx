import React, { useMemo } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

function formatShortTime(isoString) {
  if (!isoString) {
    return "";
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  });
}

export default function HistoryCharts({ readings }) {
  // Backend returns readings newest-first (ORDER BY id DESC); reverse for chronological charts
  const chartData = useMemo(() => {
    if (!Array.isArray(readings) || readings.length === 0) {
      return [];
    }
    return [...readings].reverse().map((item) => ({
      time: formatShortTime(item.recorded_at),
      soil_moisture: item.soil_moisture,
      temperature: item.temperature,
      humidity: item.humidity
    }));
  }, [readings]);

  if (chartData.length === 0) {
    return (
      <section className="card panel-card">
        <div className="section-heading">
          <h2>Historical Sensor Charts</h2>
        </div>
        <div className="empty-state">
          No historical sensor readings available yet. Start your ESP32 simulation and MQTT broker to record telemetry.
        </div>
      </section>
    );
  }

  return (
    <section className="card panel-card">
      <div className="section-heading">
        <h2>Historical Sensor Charts</h2>
        <span className="card-subtext">Showing latest {chartData.length} readings</span>
      </div>

      <div className="charts-grid">
        <div className="chart-box">
          <h3>Soil Moisture (%)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8e0" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} minTickGap={20} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} unit="%" />
              <Tooltip />
              <Legend />
              <Line
                type="monotone"
                dataKey="soil_moisture"
                name="Soil Moisture (%)"
                stroke="#2e7d32"
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="chart-box">
          <h3>Temperature (°C) &amp; Humidity (%)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8e0" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} minTickGap={20} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Line
                type="monotone"
                dataKey="temperature"
                name="Temperature (°C)"
                stroke="#d97706"
                strokeWidth={2}
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="humidity"
                name="Humidity (%)"
                stroke="#0284c7"
                strokeWidth={2}
                dot={false}
                connectNulls={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </section>
  );
}
