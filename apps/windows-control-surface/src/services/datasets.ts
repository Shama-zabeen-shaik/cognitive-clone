import { api } from "../api/client";
import type { FeatureSchemaResponse } from "../types/api";

export interface SignalHistoryPoint {
  timestamp: string;
  device_id: string;
  device_type: string;
  signal_type: string;
  value: number;
  source_mode: string;
}

export const signalsService = {
  history: (minutes: number, deviceId?: string, signalType?: string) => {
    const params = new URLSearchParams({ minutes: String(minutes) });
    if (deviceId) params.set("device_id", deviceId);
    if (signalType) params.set("signal_type", signalType);
    return api.get<SignalHistoryPoint[]>(`/signals/history?${params.toString()}`);
  },
  availableTypes: () => api.get<{ signal_types: string[]; device_ids: string[] }>("/signals/available-types"),
};

export const datasetsService = {
  available: () => api.get<{ adapters: string[]; sample_dataset_path: string }>("/datasets/available"),
  validate: (datasetPath: string, adapter: string) =>
    api.post<{ mapping_report: unknown; validation_report: unknown; human_summary: string }>(
      `/datasets/validate?dataset_path=${encodeURIComponent(datasetPath)}&adapter=${adapter}`,
    ),
  featureSchema: () => api.get<FeatureSchemaResponse>("/features/schema"),
};
