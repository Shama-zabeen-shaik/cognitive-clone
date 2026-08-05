import { api } from "../api/client";
import type { CommandDispatchResponse, CommandType, PhoneCommandStatus, PhoneDeviceState, SignalHistoryPoint } from "../types/api";

export const phoneService = {
  state: () => api.get<PhoneDeviceState>("/devices/phone/state"),

  dispatchCommand: (commandType: CommandType, payload?: Record<string, unknown>) =>
    api.post<CommandDispatchResponse>("/devices/phone/commands", { commandType, payload }),

  commandStatus: (commandId: string) => api.get<PhoneCommandStatus>(`/devices/phone/commands/${commandId}`),

  forceDisconnect: () => api.post<{ disconnected: boolean }>("/devices/phone/disconnect"),

  recentSignals: (deviceId: string, minutes = 15) =>
    api.get<SignalHistoryPoint[]>(`/signals/history?minutes=${minutes}&device_id=${encodeURIComponent(deviceId)}`),
};
