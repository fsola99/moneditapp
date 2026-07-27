// Money arrives as strings so the server's exact decimals survive JSON.
export type Money = string;

export type AssetKind = "ars" | "usd" | "btc" | "spx" | "manual";
export type Currency = "usd" | "ars";

export interface Asset {
  id: number;
  name: string;
  kind: AssetKind;
  manual_price_usd: Money | null;
}

export interface Entry {
  asset_id: number;
  quantity: Money;
  contribution_usd: Money;
}

export interface Holding {
  asset_id: number;
  name: string;
  kind: AssetKind;
  quantity: Money;
  price: Money;
  value: Money;
  contribution: Money;
  share: Money | null;
  change: Money | null;
  change_percentage: Money | null;
  priced: boolean;
}

export interface Portfolio {
  month: string;
  currency: Currency;
  total: Money;
  contributions: Money;
  previous_total: Money;
  gain: Money;
  gain_percentage: Money | null;
  holdings: Holding[];
  unpriced: string[];
}

export interface HistoryPoint {
  month: string;
  total: Money;
  contributions: Money;
  gain: Money;
  gain_percentage: Money | null;
}

export interface Rates {
  ars: Money | null;
  btc: Money | null;
  spx: Money | null;
  ars_per_usd: Money | null;
  source_errors: string[];
}

export const KIND_LABELS: Record<AssetKind, string> = {
  usd: "US dollars",
  ars: "Argentine pesos",
  btc: "Bitcoin",
  spx: "S&P 500",
  manual: "Priced by hand",
};
