import type {
  Asset,
  AssetKind,
  Currency,
  Entry,
  HistoryPoint,
  Portfolio,
  Rates,
} from "./types";

export class ApiError extends Error {}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) detail = body.detail[0].msg;
    } catch {
      // A non-JSON error body leaves the status-based message in place.
    }
    throw new ApiError(detail);
  }

  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}

export const api = {
  assets: () => request<Asset[]>("/assets"),

  createAsset: (name: string, kind: AssetKind, manualPrice: string | null) =>
    request<Asset>("/assets", {
      method: "POST",
      body: JSON.stringify({ name, kind, manual_price_usd: manualPrice }),
    }),

  deleteAsset: (id: number) => request<void>(`/assets/${id}`, { method: "DELETE" }),

  months: () => request<string[]>("/months"),

  entries: (month: string) => request<Entry[]>(`/entries/${month}`),

  saveEntries: (month: string, entries: Entry[]) =>
    request<{ month: string; saved: number }>(`/entries/${month}`, {
      method: "PUT",
      body: JSON.stringify(entries),
    }),

  deleteMonth: (month: string) => request<void>(`/entries/${month}`, { method: "DELETE" }),

  portfolio: (month: string, currency: Currency) =>
    request<Portfolio>(`/portfolio/${month}?currency=${currency}`),

  history: (currency: Currency) => request<HistoryPoint[]>(`/history?currency=${currency}`),

  rates: () => request<Rates>("/rates"),
};
