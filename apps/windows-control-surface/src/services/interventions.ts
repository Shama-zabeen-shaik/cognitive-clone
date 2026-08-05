import { api } from "../api/client";
import type { InterventionRecord } from "../types/api";

export const interventionsService = {
  list: () => api.get<InterventionRecord[]>("/interventions"),
  feedback: (
    id: string,
    feedback: { accepted?: boolean; dismissed?: boolean; post_intervention_score?: number; helpful_feedback?: boolean },
  ) => api.post<InterventionRecord>(`/interventions/${id}/feedback`, feedback),
};
