import React from "react";

function formatTimestamp(isoString) {
  if (!isoString) {
    return "Not updated yet";
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return "Not updated yet";
  }
  return date.toLocaleString();
}

function ageLabel(isoString) {
  if (!isoString) return null;
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return null;
  const sec = Math.max(0, Math.round((Date.now() - d.getTime()) / 1000));
  if (sec < 60) return `${sec}s ago`;
  if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
  return `${Math.floor(sec / 3600)}h ago`;
}

export default function Header({
  nodeId,
  backendConnected,
  mqttConnected,
  lastUpdatedAt,
  lastMqttMessageAt
}) {
  return (
    <header className="dashboard-header">
      <div>
        <p className="eyebrow">Smart Agriculture Control Center</p>
        <h1>IoT-Enabled Smart Agriculture Monitoring System</h1>
      </div>

      <div className="header-meta">
        <div className="meta-pill">
          <span className="meta-label">Node</span>
          <strong>{nodeId}</strong>
        </div>

        <div className={`meta-pill ${backendConnected ? "pill-ok" : "pill-err"}`}>
          <span className="status-dot" />
          <span>Backend: {backendConnected ? "Connected" : "Disconnected"}</span>
        </div>

        <div className={`meta-pill ${mqttConnected ? "pill-ok" : "pill-warn"}`}>
          <span className="status-dot" />
          <span>MQTT: {mqttConnected ? "Connected" : "Offline"}</span>
        </div>

        <div className="meta-pill">
          <span className="meta-label">Last Reading</span>
          <strong>{formatTimestamp(lastUpdatedAt)}</strong>
        </div>

        <div className={`meta-pill ${lastMqttMessageAt ? "pill-ok" : "pill-warn"}`}>
          <span className="meta-label">Last MQTT Msg</span>
          <strong>{lastMqttMessageAt ? `${formatTimestamp(lastMqttMessageAt)} (${ageLabel(lastMqttMessageAt) || ""})` : "None received"}</strong>
        </div>
      </div>
    </header>
  );
}
