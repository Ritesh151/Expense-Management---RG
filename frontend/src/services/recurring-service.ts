import { apiRequest } from "@/lib/api-client";
import type {
  RecurringCalendarResponse,
  RecurringDashboardSummary,
  RecurringForecastResponse,
  RecurringOccurrenceItem,
  RecurringRuleCreatePayload,
  RecurringRuleItem,
  RecurringRuleStatus,
  RecurringRuleUpdatePayload,
  RecurringTxType,
} from "@/types/recurring";

export const recurringService = {
  getDashboard: (params: { type?: RecurringTxType; status?: RecurringRuleStatus } = {}) => {
    const s = new URLSearchParams();
    if (params.type) s.set("type", params.type);
    if (params.status) s.set("status", params.status);
    const qs = s.toString();
    return apiRequest<RecurringDashboardSummary>(
      `/api/v1/recurring${qs ? `?${qs}` : ""}`,
    );
  },

  getRule: async (recurringId: string): Promise<RecurringRuleItem> => {
    const data = await apiRequest<{ rule: RecurringRuleItem }>(
      `/api/v1/recurring/${recurringId}`,
    );
    return data.rule;
  },

  createRule: async (payload: RecurringRuleCreatePayload): Promise<RecurringRuleItem> => {
    const data = await apiRequest<{ rule: RecurringRuleItem }>("/api/v1/recurring", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return data.rule;
  },

  updateRule: async (
    recurringId: string,
    payload: RecurringRuleUpdatePayload,
  ): Promise<RecurringRuleItem> => {
    const data = await apiRequest<{ rule: RecurringRuleItem }>(
      `/api/v1/recurring/${recurringId}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      },
    );
    return data.rule;
  },

  cancelRule: async (recurringId: string): Promise<void> => {
    await apiRequest<{ message: string }>(`/api/v1/recurring/${recurringId}`, {
      method: "DELETE",
    });
  },

  pauseRule: async (recurringId: string): Promise<RecurringRuleItem> => {
    const data = await apiRequest<{ rule: RecurringRuleItem }>(
      `/api/v1/recurring/${recurringId}/pause`,
      { method: "POST" },
    );
    return data.rule;
  },

  resumeRule: async (recurringId: string): Promise<RecurringRuleItem> => {
    const data = await apiRequest<{ rule: RecurringRuleItem }>(
      `/api/v1/recurring/${recurringId}/resume`,
      { method: "POST" },
    );
    return data.rule;
  },

  skipNext: async (recurringId: string): Promise<RecurringRuleItem> => {
    const data = await apiRequest<{ rule: RecurringRuleItem }>(
      `/api/v1/recurring/${recurringId}/skip-next`,
      { method: "POST" },
    );
    return data.rule;
  },

  getRuleHistory: async (recurringId: string): Promise<RecurringOccurrenceItem[]> => {
    const data = await apiRequest<{ history: RecurringOccurrenceItem[] }>(
      `/api/v1/recurring/${recurringId}/history`,
    );
    return data.history;
  },

  getAllOccurrences: async (): Promise<RecurringOccurrenceItem[]> => {
    const data = await apiRequest<{ occurrences: RecurringOccurrenceItem[] }>(
      "/api/v1/recurring/occurrences",
    );
    return data.occurrences;
  },

  getCalendar: (startDate?: string, endDate?: string) => {
    const s = new URLSearchParams();
    if (startDate) s.set("start_date", startDate);
    if (endDate) s.set("end_date", endDate);
    const qs = s.toString();
    return apiRequest<RecurringCalendarResponse>(
      `/api/v1/recurring/calendar${qs ? `?${qs}` : ""}`,
    );
  },

  getForecast: (horizonDays = 30, currency?: string) => {
    const s = new URLSearchParams({ horizon_days: String(horizonDays) });
    if (currency) s.set("currency", currency);
    return apiRequest<RecurringForecastResponse>(
      `/api/v1/recurring/forecast?${s.toString()}`,
    );
  },
};
