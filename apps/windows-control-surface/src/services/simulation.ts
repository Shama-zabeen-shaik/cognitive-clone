import { api } from "../api/client";
import type { ScenarioMeta, SimulationStatus } from "../types/api";

export const simulationService = {
  scenarios: () => api.get<{ default_seed: number; scenarios: ScenarioMeta[] }>("/simulation/scenarios"),
  status: () => api.get<SimulationStatus>("/simulation/status"),
  start: (scenario: string, seed?: number, speedMultiplier = 20) =>
    api.post<SimulationStatus>("/simulation/start", { scenario, seed, speed_multiplier: speedMultiplier }),
  stop: () => api.post<SimulationStatus>("/simulation/stop"),
};
