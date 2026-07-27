import { useEffect, useState } from "react";

import { api } from "../api";
import { monthName } from "../format";
import { KIND_LABELS, type Asset, type Entry } from "../types";

interface Props {
  month: string;
  assets: Asset[];
  onSaved: () => void;
  onCancel: () => void;
  onManageAssets: () => void;
}

type Draft = Record<number, { quantity: string; contribution: string }>;

export function SnapshotEditor({ month, assets, onSaved, onCancel, onManageAssets }: Props) {
  const [draft, setDraft] = useState<Draft>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);

    // Start from the month being edited; if it is empty, carry the previous month
    // forward so an unchanged position does not have to be typed again.
    (async () => {
      try {
        const own = await api.entries(month);
        let source = own;

        if (own.length === 0) {
          const months = await api.months();
          const earlier = months.filter((candidate) => candidate < month).pop();
          if (earlier) source = await api.entries(earlier);
        }

        if (cancelled) return;
        const next: Draft = {};
        for (const entry of source) {
          next[entry.asset_id] = {
            quantity: entry.quantity,
            // Contributions belong to the month they were made in, never carried over.
            contribution: own.length === 0 ? "0" : entry.contribution_usd,
          };
        }
        setDraft(next);
      } catch (problem) {
        if (!cancelled) setError((problem as Error).message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [month]);

  const set = (assetId: number, field: "quantity" | "contribution", value: string) =>
    setDraft((current) => ({
      ...current,
      [assetId]: {
        quantity: current[assetId]?.quantity ?? "",
        contribution: current[assetId]?.contribution ?? "",
        [field]: value,
      },
    }));

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const entries: Entry[] = assets
        .map((asset) => ({
          asset_id: asset.id,
          quantity: (draft[asset.id]?.quantity || "").trim(),
          contribution_usd: (draft[asset.id]?.contribution || "").trim() || "0",
        }))
        // A blank or zero quantity means the position is not held that month.
        .filter((entry) => entry.quantity !== "" && Number(entry.quantity) !== 0);

      await api.saveEntries(month, entries);
      onSaved();
    } catch (problem) {
      setError((problem as Error).message);
    } finally {
      setSaving(false);
    }
  };

  if (assets.length === 0) {
    return (
      <div className="panel empty">
        <h3>No assets yet</h3>
        <p>Add what you hold — a bank account, dollars, bitcoin — and then record a month.</p>
        <p style={{ marginTop: 18 }}>
          <button className="action" onClick={onManageAssets}>
            Add assets
          </button>
        </p>
      </div>
    );
  }

  return (
    <div className="panel">
      <h2>Record {monthName(month)}</h2>
      <p className="hint">
        Enter what you held at the end of the month, and how much of your own money you
        put in during it. Separating the two is what keeps a deposit from looking like a
        gain. Leave a quantity blank for anything you did not hold.
      </p>

      {error && <div className="notice bad">{error}</div>}

      {loading ? (
        <p className="hint">Loading…</p>
      ) : (
        <>
          <div className="scroller">
            <table>
              <thead>
                <tr>
                  <th>Asset</th>
                  <th>Quantity held</th>
                  <th>Paid in (US$)</th>
                </tr>
              </thead>
              <tbody>
                {assets.map((asset) => (
                  <tr key={asset.id}>
                    <td>
                      <div className="asset-name">
                        <span>{asset.name}</span>
                        <span className="kind">{KIND_LABELS[asset.kind]}</span>
                      </div>
                    </td>
                    <td>
                      <input
                        className="num"
                        inputMode="decimal"
                        placeholder="0"
                        value={draft[asset.id]?.quantity ?? ""}
                        onChange={(event) => set(asset.id, "quantity", event.target.value)}
                      />
                    </td>
                    <td>
                      <input
                        className="num"
                        inputMode="decimal"
                        placeholder="0"
                        value={draft[asset.id]?.contribution ?? ""}
                        onChange={(event) => set(asset.id, "contribution", event.target.value)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="row end" style={{ marginTop: 18 }}>
            <button className="quiet" onClick={onCancel}>
              Cancel
            </button>
            <button className="action" onClick={save} disabled={saving}>
              {saving ? "Saving…" : `Save ${monthName(month)}`}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
