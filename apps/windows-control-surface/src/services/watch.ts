import { api } from "../api/client";
import type { SignalHistoryPoint } from "../types/api";

export interface WatchDeviceState {
  connected: boolean;
  device_id: string | null;
  session_id: string | null;
  transport_mode: string | null;
  capabilities: Array<{ name: string; state: string; notes?: string }>;
  last_heartbeat: string | null;
  last_feature_at: string | null;
  last_sequence_number: number | null;
  queue_size_reported: number | null;
  battery_level: number | null;
  baseline_maturity: number | null;
  source_mode: string;
}

export interface WatchCommandDispatchResponse {
  command_id: string;
  intervention_type: string;
  issued_at: string;
}

export interface WatchCommandStatus {
  command_id: string;
  intervention_type: string;
  status: string;
  detail: string | null;
  dispatched_at: string | null;
  acked_at: string | null;
  user_feedback: string | null;
}

export const watchService = {
  state: () => api.get<WatchDeviceState>("/devices/watch/state"),

  dispatchCommand: (interventionType: string, extra?: Record<string, unknown>) =>
    api.post<WatchCommandDispatchResponse>("/devices/watch/commands", {
      interventionType,
      ...extra,
    }),

  commandStatus: (commandId: string) =>
    api.get<WatchCommandStatus>(`/devices/watch/commands/${commandId}`),

  forceDisconnect: () =>
    api.post<{ disconnected: boolean }>("/devices/watch/disconnect"),

  recentSignals: (deviceId: string, minutes = 15) =>
    api.get<SignalHistoryPoint[]>(
      `/signals/history?minutes=${minutes}&device_id=${encodeURIComponent(deviceId)}`,
    ),

  pairingToken: () =>
    api.get<{ pairing_token: string }>("/devices/watch/pairing-token"),
};
