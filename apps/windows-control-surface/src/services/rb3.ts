import { api } from "../api/client";
import type { SignalHistoryPoint } from "../types/api";

export interface Rb3DeviceState {
  connected: boolean;
  device_id: string | null;
  session_id: string | null;
  transport_mode: string | null;
  capabilities: Array<{ name: string; state: string; notes?: string }>;
  last_heartbeat: string | null;
  last_feature_at: string | null;
  last_sequence_number: number | null;
  queue_size_reported: number | null;
  capture_paused: boolean;
  baseline_maturity: number | null;
  source_mode: string;
}

export interface Rb3CommandDispatchResponse {
  command_id: string;
  control_type: string;
  issued_at: string;
}

export interface Rb3CommandStatus {
  command_id: string;
  control_type: string;
  status: string;
  detail: string | null;
  dispatched_at: string | null;
  acked_at: string | null;
}

export const rb3Service = {
  state: () => api.get<Rb3DeviceState>("/devices/rb3/state"),

  dispatchCommand: (controlType: string, extra?: Record<string, unknown>) =>
    api.post<Rb3CommandDispatchResponse>("/devices/rb3/commands", {
      controlType,
      ...extra,
    }),

  commandStatus: (commandId: string) =>
    api.get<Rb3CommandStatus>(`/devices/rb3/commands/${commandId}`),

  forceDisconnect: () =>
    api.post<{ disconnected: boolean }>("/devices/rb3/disconnect"),

  recentSignals: (deviceId: string, minutes = 15) =>
    api.get<SignalHistoryPoint[]>(
      `/signals/history?minutes=${minutes}&device_id=${encodeURIComponent(deviceId)}`,
    ),

  pairingToken: () =>
    api.get<{ pairing_token: string }>("/devices/rb3/pairing-token"),
};
