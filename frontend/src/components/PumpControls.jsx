import React, { useState } from "react";

const COMMAND_BUTTONS = [
  { command: "PUMP_ON", label: "Pump ON", variant: "btn-primary" },
  { command: "PUMP_OFF", label: "Pump OFF", variant: "btn-neutral" },
  { command: "AUTO", label: "Auto Mode", variant: "btn-secondary" },
  { command: "STOP", label: "Emergency STOP", variant: "btn-danger" },
  { command: "RESET", label: "Reset Stop", variant: "btn-outline" }
];

export default function PumpControls({
  onSendCommand,
  emergencyStop,
  backendConnected
}) {
  const [submittingCmd, setSubmittingCmd] = useState(null);
  const [feedback, setFeedback] = useState(null);

  async function handleClick(command) {
    setSubmittingCmd(command);
    setFeedback(null);
    try {
      const result = await onSendCommand(command);
      if (command === "PUMP_ON" && emergencyStop) {
        setFeedback({
          type: "warn",
          text: `Command ${result.command} was published, but Emergency Stop is active on the node — send RESET first.`
        });
      } else {
        setFeedback({
          type: "ok",
          text: result.message || `Command ${result.command} published to ${result.topic}.`
        });
      }
    } catch (err) {
      if (err.status === 503) {
        setFeedback({
          type: "err",
          text: `Command could not be sent to the ESP32 because MQTT is disconnected (${err.message}).`
        });
      } else {
        setFeedback({
          type: "err",
          text: `Command failed: ${err.message}`
        });
      }
    } finally {
      setSubmittingCmd(null);
    }
  }

  return (
    <section className="card panel-card">
      <div className="section-heading">
        <h2>Pump &amp; Safety Controls</h2>
        {emergencyStop && (
          <span className="badge badge-err">Emergency Stop Active</span>
        )}
      </div>

      <p className="card-subtext control-note">
        Commands are published via FastAPI to <code>farm/node1/command</code>. Remote{" "}
        <code>PUMP_ON</code> still enforces the 10s max runtime, 5s cooldown, and Emergency Stop priority.
      </p>

      <div className="controls-row">
        {COMMAND_BUTTONS.map((btn) => {
          const disabled =
            !backendConnected ||
            submittingCmd !== null ||
            (btn.command === "PUMP_ON" && emergencyStop);

          return (
            <button
              key={btn.command}
              type="button"
              className={`btn ${btn.variant}`}
              disabled={disabled}
              onClick={() => handleClick(btn.command)}
            >
              {submittingCmd === btn.command ? "Sending..." : btn.label}
            </button>
          );
        })}
      </div>

      {!backendConnected && (
        <div className="feedback feedback-err">
          Backend is disconnected. Start FastAPI on port 8000 to send pump commands.
        </div>
      )}

      {feedback && (
        <div className={`feedback feedback-${feedback.type}`}>
          {feedback.text}
        </div>
      )}
    </section>
  );
}
