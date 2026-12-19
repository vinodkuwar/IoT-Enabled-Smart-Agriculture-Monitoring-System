import React from "react";

function formatValue(value, unit, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return null;
  }
  const num = Number(value);
  return `${digits === 0 ? Math.round(num) : num.toFixed(digits)}${unit}`;
}

function ageSeconds(isoString) {
  if (!isoString) return null;
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return null;
  return Math.max(0, Math.round((Date.now() - d.getTime()) / 1000));
}

export default function SensorCards({ reading, hasData, backendConnected, lastMqttMessageAt }) {
  const unavailableText = backendConnected
    ? "No sensor data yet"
    : "Backend unavailable";

  const cards = [
    {
      title: "Soil Moisture",
      value: hasData ? formatValue(reading?.soil_moisture, "%", 0) : null,
      subtext:
        hasData && reading?.soil_raw !== null && reading?.soil_raw !== undefined
          ? `Raw ADC (GPIO34): ${reading.soil_raw}`
          : unavailableText,
      accent: "card-soil"
    },
    {
      title: "Temperature",
      value: hasData ? formatValue(reading?.temperature, " Ã‚Â°C", 1) : null,
      subtext: !hasData
        ? unavailableText
        : reading?.temperature === null
        ? "DHT22 reading unavailable"
        : "DHT22 Sensor (GPIO4)",
      accent: "card-temp"
    },
    {
      title: "Humidity",
      value: hasData ? formatValue(reading?.humidity, " %", 1) : null,
      subtext: !hasData
        ? unavailableText
        : reading?.humidity === null
        ? "DHT22 reading unavailable"
        : "Relative Humidity (GPIO4)",
      accent: "card-hum"
    },
    {
      title: "Light Level",
      value: hasData ? formatValue(reading?.light_level, " ADC", 0) : null,
      subtext: hasData ? "LDR Analog Reading (GPIO35, 0Ã¢â‚¬â€œ4095)" : unavailableText,
      accent: "card-light"
    }
  ];

  const readingAgeSec = ageSeconds(reading?.recorded_at || lastMqttMessageAt);
  const isStale = readingAgeSec !== null && readingAgeSec > 30;

  return (
    <section className="section-block">
      <div className="section-heading">
        <h2>Live Sensor Readings</h2>
        <div className="heading-badges">
          {hasData && reading?.recorded_at && (
            <span className={`badge ${isStale ? "badge-warn" : "badge-ok"}`}>
              {isStale ? `Stale: ${readingAgeSec}s since reading` : `Live: ${readingAgeSec}s ago`}
            </span>
          )}
          {hasData && reading && reading.sensors_valid === false && (
            <span className="badge badge-warn">Sensor Reading Invalid - Safety Cutoff Active</span>
          )}
        </div>
      </div>
      <div className="sensor-grid">
        {cards.map((card) => (
          <article key={card.title} className={`card sensor-card ${card.accent}`}>
            <h3 className="card-title">{card.title}</h3>
            <p className={`sensor-value ${card.value ? "" : "value-muted"}`}>
              {card.value ?? "Unavailable"}
            </p>
            <p className="card-subtext">{card.subtext}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
