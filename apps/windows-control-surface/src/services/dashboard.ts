import { api } from "../api/client";
import type { CurrentState, ModelInputSnapshot, StateHistory } from "../types/api";

export const dashboardService = {
  currentState: () => api.get<CurrentState>("/dashboard/current-state"),
  history: (minutes = 15) => api.get<StateHistory>(`/dashboard/history?minutes=${minutes}`),
  modelInputs: () => api.get<ModelInputSnapshot>("/signals/model-inputs"),
};
