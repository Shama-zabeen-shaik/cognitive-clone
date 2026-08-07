import { api } from "../api/client";
import type { CurrentState, ModelInputSnapshot, StateHistory, SupportActionResponse, WorkweekOverview } from "../types/api";

export const dashboardService = {
  currentState: () => api.get<CurrentState>("/dashboard/current-state"),
  history: (minutes = 15) => api.get<StateHistory>(`/dashboard/history?minutes=${minutes}`),
  modelInputs: () => api.get<ModelInputSnapshot>("/signals/model-inputs"),
  workweek: () => api.get<WorkweekOverview>("/dashboard/workweek"),
  support: (mode: "guided_breathing" | "calm" | "clear", durationSeconds = 60) =>
    api.post<SupportActionResponse>("/dashboard/support", {
      mode,
      duration_seconds: durationSeconds,
      audio_allowed: false,
    }),
};
