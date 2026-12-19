import React from "react";

function formatTimestamp(isoString) {
  if (!isoString) {
    return "—";
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return isoString;
  }
  return date.toLocaleString();
}

export default function CommandHistory({ commands = [], backendConnected }) {
  return (
    <section className="card panel-card command-history-card">
      <div className="section-heading">
        <h2>Command History</h2>
        <span className="card-subtext">Latest {commands.length} recorded attempts</span>
      </div>

      {commands.length === 0 ? (
        <div className="empty-state">
          {backendConnected
            ? "No commands sent yet. Use Pump & Safety Controls to publish one."
            : "Backend unavailable — command history cannot be loaded."}
        </div>
      ) : (
        <div className="command-table-wrap">
          <table className="command-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Command</th>
                <th>Node</th>
                <th>Published</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {commands.map((item) => (
                <tr key={item.id ?? `${item.created_at}-${item.command}`}>
                  <td>{formatTimestamp(item.created_at)}</td>
                  <td><strong>{item.command}</strong></td>
                  <td>{item.node_id}</td>
                  <td>
                    <span className={`badge ${item.published ? "badge-ok" : "badge-err"}`}>
                      {item.published ? "Yes" : "No"}
                    </span>
                  </td>
                  <td>{item.status_message || item.topic || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
