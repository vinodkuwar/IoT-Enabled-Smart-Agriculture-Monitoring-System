import React from "react";

export default function IrrigationStatus({ statusData, backendConnected }) {
  const pumpOn = statusData?.pump_state === "ON";
  const availability = statusData?.availability || "unknown";
  const mode = statusData?.mode || "AUTO";
  const emergencyStop = Boolean(statusData?.emergency_stop);
  const runtimeSec = statusData?.runtime_s ?? 0;
  const cooldownSec = statusData?.cooldown_remaining_s ?? 0;
  const reason = statusData?.reason || (backendConnected ? "Waiting for device status..." : "Backend disconnected");

  const availabilityClass =
    availability === "online"
      ? "badge-ok"
      : availability === "offline"
      ? "badge-err"
      : "badge-neutral";

  return (
    <section className="card panel-card">
      <div className="section-heading">
        <h2>Irrigation &amp; Device Status</h2>
        <span className={`badge ${availabilityClass}`}>
          Device: {availability.toUpperCase()}
        </span>
      </div>

      <div className="status-grid">
        <div className="status-item">
          <span className="status-label">Pump State</span>
          <span className={`badge ${pumpOn ? "badge-ok" : "badge-neutral"}`}>
            {pumpOn ? "ON" : "OFF"}
          </span>
        </div>

        <div className="status-item">
          <span className="status-label">Control Mode</span>
          <strong className="status-val">{mode}</strong>
        </div>

        <div className="status-item">
          <span className="status-label">Emergency Stop</span>
          <span className={`badge ${emergencyStop ? "badge-err" : "badge-ok"}`}>
            {emergencyStop ? "ACTIVE (LOCKED OFF)" : "Normal"}
          </span>
        </div>

        <div className="status-item">
          <span className="status-label">
            {pumpOn ? "Current Pump Runtime" : "Cooldown Remaining"}
          </span>
          <strong className="status-val">
            {pumpOn ? `${runtimeSec} s / 10 s` : cooldownSec > 0 ? `${cooldownSec} s` : "None"}
          </strong>
        </div>
      </div>

      <p className="status-reason">
        <strong>Status Detail:</strong> {reason}
      </p>
    </section>
  );
}
