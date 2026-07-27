import { useCallback, useEffect, useState } from "react";

import { api } from "./api";
import { AssetsView } from "./components/AssetsView";
import { HistoryView } from "./components/HistoryView";
import { PortfolioView } from "./components/PortfolioView";
import { SnapshotEditor } from "./components/SnapshotEditor";
import { monthName, shiftMonth, thisMonth } from "./format";
import type { Asset, Currency, HistoryPoint, Portfolio, Rates } from "./types";

type Tab = "portfolio" | "history" | "assets";

export default function App() {
  const [tab, setTab] = useState<Tab>("portfolio");
  const [currency, setCurrency] = useState<Currency>("usd");
  const [month, setMonth] = useState(thisMonth());
  const [editing, setEditing] = useState(false);

  const [assets, setAssets] = useState<Asset[]>([]);
  const [months, setMonths] = useState<string[]>([]);
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [points, setPoints] = useState<HistoryPoint[]>([]);
  const [rates, setRates] = useState<Rates | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const [loadedAssets, loadedMonths, loadedPortfolio, loadedPoints, loadedRates] =
        await Promise.all([
          api.assets(),
          api.months(),
          api.portfolio(month, currency),
          api.history(currency),
          api.rates(),
        ]);
      setAssets(loadedAssets);
      setMonths(loadedMonths);
      setPortfolio(loadedPortfolio);
      setPoints(loadedPoints);
      setRates(loadedRates);
    } catch (problem) {
      setError((problem as Error).message);
    }
  }, [month, currency]);

  useEffect(() => {
    void load();
  }, [load]);

  const saved = () => {
    setEditing(false);
    void load();
  };

  return (
    <div className="shell">
      <header className="masthead">
        <h1 className="wordmark">
          monedit<span>app</span>
        </h1>

        <nav className="tabs" role="tablist">
          {(["portfolio", "history", "assets"] as Tab[]).map((option) => (
            <button
              key={option}
              role="tab"
              aria-selected={tab === option}
              onClick={() => {
                setTab(option);
                setEditing(false);
              }}
            >
              {option[0].toUpperCase() + option.slice(1)}
            </button>
          ))}
        </nav>

        <div className="spacer" />

        <div className="toggle">
          <button aria-pressed={currency === "usd"} onClick={() => setCurrency("usd")}>
            US$
          </button>
          <button aria-pressed={currency === "ars"} onClick={() => setCurrency("ars")}>
            ARS
          </button>
        </div>
      </header>

      {error && <div className="notice bad">{error}</div>}

      {rates && rates.source_errors.length > 0 && (
        <div className="notice warn">{rates.source_errors.join(". ")}.</div>
      )}

      {currency === "ars" && (
        <div className="notice warn">
          Shown in pesos. Under inflation almost everything looks green in pesos — the
          dollar view is the one that says whether you actually gained.
        </div>
      )}

      {tab === "portfolio" && (
        <>
          <div className="row" style={{ marginBottom: 18 }}>
            <button className="quiet" onClick={() => setMonth(shiftMonth(month, -1))}>
              ←
            </button>
            <strong style={{ minWidth: 170, textAlign: "center" }}>{monthName(month)}</strong>
            <button className="quiet" onClick={() => setMonth(shiftMonth(month, 1))}>
              →
            </button>
            <div style={{ flex: 1 }} />
            {!editing && (
              <button className="action" onClick={() => setEditing(true)}>
                {months.includes(month) ? "Edit this month" : "Record this month"}
              </button>
            )}
          </div>

          {editing ? (
            <SnapshotEditor
              month={month}
              assets={assets}
              onSaved={saved}
              onCancel={() => setEditing(false)}
              onManageAssets={() => {
                setEditing(false);
                setTab("assets");
              }}
            />
          ) : (
            portfolio && (
              <PortfolioView
                portfolio={portfolio}
                currency={currency}
                onEdit={() => setEditing(true)}
              />
            )
          )}
        </>
      )}

      {tab === "history" && <HistoryView points={points} currency={currency} />}

      {tab === "assets" && <AssetsView assets={assets} rates={rates} onChanged={load} />}
    </div>
  );
}
