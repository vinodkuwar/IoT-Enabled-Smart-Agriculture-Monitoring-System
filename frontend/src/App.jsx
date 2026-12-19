import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  API_BASE_URL,
  DEFAULT_NODE_ID,
  fetchCommandHistory,
  fetchDeviceStatus,
  fetchHealth,
  fetchLatestSensors,
  fetchSensorHistory,
  sendPumpCommand
} from "./api.js";
import Header from "./components/Header.jsx";
import SensorCards from "./components/SensorCards.jsx";
import IrrigationStatus from "./components/IrrigationStatus.jsx";
import PumpControls from "./components/PumpControls.jsx";
import HistoryCharts from "./components/HistoryCharts.jsx";
import CommandHistory from "./components/CommandHistory.jsx";

const FAST_POLL_MS = 2500;
const HISTORY_POLL_MS = 10000;

export default function App() {
  const nodeId = DEFAULT_NODE_ID;
  const controllerRef = useRef(null);

  const [backendConnected, setBackendConnected] = useState(false);
  const [mqttConnected, setMqttConnected] = useState(false);
  const [backendError, setBackendError] = useState(null);

  const [statusData, setStatusData] = useState(null);
  const [latestData, setLatestData] = useState({ has_data: false, reading: null });
  const [historyReadings, setHistoryReadings] = useState([]);
  const [commandHistory, setCommandHistory] = useState([]);
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null);
  const [lastMqttMessageAt, setLastMqttMessageAt] = useState(null);

  const loadLiveState = useCallback(
    async (signal) => {
      try {
        const [health, status, latest] = await Promise.all([
          fetchHealth(signal),
          fetchDeviceStatus(nodeId, signal),
          fetchLatestSensors(nodeId, signal)
        ]);

        setBackendConnected(true);
        setBackendError(null);
        setMqttConnected(Boolean(health?.mqtt_connected ?? status?.mqtt_connected));
        setStatusData(status);
        setLatestData(latest);
        setLastMqttMessageAt(health?.last_mqtt_message_at || status?.last_mqtt_message_at || null);
        setLastUpdatedAt(
          latest?.reading?.recorded_at || status?.updated_at || health?.timestamp || new Date().toISOString()
        );
      } catch (err) {
        if (err.name === "AbortError") {
          return;
        }
        setBackendConnected(false);
        setMqttConnected(false);
        setBackendError(
          `Cannot reach FastAPI backend at ${API_BASE_URL}. (${err.message})`
        );
      }
    },
    [nodeId]
  );

  const loadHistory = useCallback(
    async (signal) => {
      try {
        const history = await fetchSensorHistory(nodeId, 30, signal);
        setHistoryReadings(Array.isArray(history?.readings) ? history.readings : []);
      } catch (err) {
        if (err.name === "AbortError") {
          return;
        }
        // Keep last chart state if backend temporarily drops; fast poll handles banner
      }
    },
    [nodeId]
  );

  const loadCommands = useCallback(
    async (signal) => {
      try {
        const history = await fetchCommandHistory(nodeId, 20, signal);
        setCommandHistory(Array.isArray(history?.commands) ? history.commands : []);
      } catch (err) {
        if (err.name === "AbortError") {
          return;
        }
        // Keep last command list if backend temporarily drops
      }
    },
    [nodeId]
  );

  useEffect(() => {
    const controller = new AbortController();
    controllerRef.current = controller;

    loadLiveState(controller.signal);
    loadHistory(controller.signal);
    loadCommands(controller.signal);

    const fastTimer = setInterval(() => {
      loadLiveState(controller.signal);
    }, FAST_POLL_MS);

    const historyTimer = setInterval(() => {
      loadHistory(controller.signal);
      loadCommands(controller.signal);
    }, HISTORY_POLL_MS);

    return () => {
      controller.abort();
      controllerRef.current = null;
      clearInterval(fastTimer);
      clearInterval(historyTimer);
    };
  }, [loadLiveState, loadHistory, loadCommands]);

  async function handleCommand(command) {
    const signal = controllerRef.current?.signal;
    try {
      return await sendPumpCommand(command, nodeId);
    } finally {
      await Promise.allSettled([
        loadLiveState(signal),
        loadCommands(signal)
      ]);
    }
  }

  return (
    <div className="app-container">
      <Header
        nodeId={nodeId}
        backendConnected={backendConnected}
        mqttConnected={mqttConnected}
        lastUpdatedAt={lastUpdatedAt}
        lastMqttMessageAt={lastMqttMessageAt}
      />

      {backendError && (
        <div className="banner-error" role="alert">
          {backendError}
        </div>
      )}

      <SensorCards
        reading={latestData?.reading}
        hasData={Boolean(latestData?.has_data)}
        backendConnected={backendConnected}
        lastMqttMessageAt={lastMqttMessageAt}
      />

      <div className="two-col-grid">
        <IrrigationStatus
          statusData={statusData}
          backendConnected={backendConnected}
        />
        <PumpControls
          onSendCommand={handleCommand}
          emergencyStop={Boolean(statusData?.emergency_stop)}
          backendConnected={backendConnected}
        />
      </div>

      <HistoryCharts readings={historyReadings} />

      <CommandHistory
        commands={commandHistory}
        backendConnected={backendConnected}
      />
    </div>
  );
}
