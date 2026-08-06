import { api } from "../api/client";
import type { SignalHistoryPoint } from "../types/api";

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
  state: () => api.get<Record<string, unknown>>("/devices/watch/state"),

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
