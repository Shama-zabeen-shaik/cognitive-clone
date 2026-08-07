import { api } from "../api/client";
import type { SignalHistoryPoint, SystemStatus } from "../types/api";

export const systemService = {
  status: () => api.get<SystemStatus>("/system/status"),
  recentDeviceSignals: (deviceId: string) =>
    api.get<SignalHistoryPoint[]>(`/signals/history?minutes=15&device_id=${encodeURIComponent(deviceId)}`),
};
