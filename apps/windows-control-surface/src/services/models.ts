import { api } from "../api/client";
import type { ModelMetadata } from "../types/api";

export interface FeatureImportance {
  model_id: string;
  global_importance: Record<string, number>;
  method: string;
}

export const modelsService = {
  list: (target?: string) => api.get<ModelMetadata[]>(`/models${target ? `?target=${target}` : ""}`),
  get: (modelId: string) => api.get<ModelMetadata>(`/models/${modelId}`),
  activate: (modelId: string) => api.post<ModelMetadata>(`/models/${modelId}/activate`),
  importance: (modelId: string) => api.get<FeatureImportance>(`/models/${modelId}/importance`),
};
