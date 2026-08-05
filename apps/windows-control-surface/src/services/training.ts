import { api } from "../api/client";
import type { TrainingRunRequest, TrainingRunSummary } from "../types/api";

export const trainingService = {
  start: (request: TrainingRunRequest) => api.post<TrainingRunSummary>("/training/run", request),
  list: () => api.get<TrainingRunSummary[]>("/training/runs"),
  get: (runId: string) => api.get<TrainingRunSummary>(`/training/runs/${runId}`),
};
