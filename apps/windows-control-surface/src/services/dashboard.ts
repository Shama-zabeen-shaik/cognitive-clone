import { api } from "../api/client";
import type { CurrentState, StateHistory } from "../types/api";

export const dashboardService = {
  currentState: () => api.get<CurrentState>("/dashboard/current-state"),
  history: (minutes = 15) => api.get<StateHistory>(`/dashboard/history?minutes=${minutes}`),
};
