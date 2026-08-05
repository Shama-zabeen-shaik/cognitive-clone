import { api } from "../api/client";
import type { SystemStatus } from "../types/api";

export const systemService = {
  status: () => api.get<SystemStatus>("/system/status"),
};
