export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export const DEFAULT_NODE_ID = import.meta.env.VITE_NODE_ID || "node1";

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {})
    }
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const detail = data?.detail;
    const detailMessage =
      typeof detail === "string"
        ? detail
        : detail?.message || `Request failed with HTTP ${response.status}`;

    const error = new Error(detailMessage);
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}

export function fetchHealth(signal) {
  return requestJson("/", { signal });
}

export function fetchDeviceStatus(nodeId = DEFAULT_NODE_ID, signal) {
  const params = new URLSearchParams({ node_id: nodeId });
  return requestJson(`/api/status?${params.toString()}`, { signal });
}

export function fetchLatestSensors(nodeId = DEFAULT_NODE_ID, signal) {
  const params = new URLSearchParams({ node_id: nodeId });
  return requestJson(`/api/sensors/latest?${params.toString()}`, { signal });
}

export function fetchSensorHistory(nodeId = DEFAULT_NODE_ID, limit = 30, signal) {
  const params = new URLSearchParams({
    node_id: nodeId,
    limit: String(limit)
  });
  return requestJson(`/api/sensors/history?${params.toString()}`, { signal });
}

export function sendPumpCommand(command, nodeId = DEFAULT_NODE_ID) {
  return requestJson("/api/commands", {
    method: "POST",
    body: JSON.stringify({
      command,
      node_id: nodeId
    })
  });
}

export function fetchCommandHistory(nodeId = DEFAULT_NODE_ID, limit = 20, signal) {
  const params = new URLSearchParams({
    node_id: nodeId,
    limit: String(limit)
  });
  return requestJson(`/api/commands/history?${params.toString()}`, { signal });
}
