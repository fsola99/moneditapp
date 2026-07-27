import { useState } from "react";

import { api } from "../api";
import { unitPrice } from "../format";
import { KIND_LABELS, type Asset, type AssetKind, type Rates } from "../types";

interface Props {
  assets: Asset[];
  rates: Rates | null;
  onChanged: () => void;
}

const KINDS: AssetKind[] = ["usd", "ars", "btc", "spx", "manual"];

export function AssetsView({ assets, rates, onChanged }: Props) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<AssetKind>("usd");
  const [price, setPrice] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const add = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.createAsset(name, kind, kind === "manual" ? price || "0" : null);
      setName("");
      setPrice("");
      onChanged();
    } catch (problem) {
      setError((problem as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async (asset: Asset) => {
    if (!confirm(`Delete ${asset.name} and every month recorded against it?`)) return;
    try {
      await api.deleteAsset(asset.id);
      onChanged();
    } catch (problem) {
      setError((problem as Error).message);
    }
  };

  const livePrice = (assetKind: AssetKind) => {
    if (!rates) return null;
    if (assetKind === "usd") return "1";
    return { ars: rates.ars, btc: rates.btc, spx: rates.spx, manual: null }[assetKind];
  };

  return (
    <>
      <div className="panel">
        <h2>Add an asset</h2>
        <p className="hint">
          Anything you hold. Dollars, pesos, bitcoin and the S&P 500 are priced
          automatically; choose <em>priced by hand</em> for anything else — a flat, a car,
          a term deposit — and give it a value in dollars.
        </p>

        {error && <div className="notice bad">{error}</div>}

        <form className="row" onSubmit={add}>
          <div className="field" style={{ flex: "2 1 200px" }}>
            <label htmlFor="asset-name">Name</label>
            <input
              id="asset-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Savings account"
              required
            />
          </div>

          <div className="field" style={{ flex: "1 1 170px" }}>
            <label htmlFor="asset-kind">Priced as</label>
            <select
              id="asset-kind"
              value={kind}
              onChange={(event) => setKind(event.target.value as AssetKind)}
            >
              {KINDS.map((option) => (
                <option key={option} value={option}>
                  {KIND_LABELS[option]}
                </option>
              ))}
            </select>
          </div>

          {kind === "manual" && (
            <div className="field" style={{ flex: "1 1 150px" }}>
              <label htmlFor="asset-price">Value per unit (US$)</label>
              <input
                id="asset-price"
                className="num"
                inputMode="decimal"
                value={price}
                onChange={(event) => setPrice(event.target.value)}
                placeholder="0.00"
              />
            </div>
          )}

          <div className="field">
            <label>&nbsp;</label>
            <button className="action" disabled={busy || !name.trim()}>
              Add
            </button>
          </div>
        </form>
      </div>

      <div className="panel">
        <h2>Your assets</h2>
        {assets.length === 0 ? (
          <p className="hint">Nothing yet.</p>
        ) : (
          <div className="scroller">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Priced as</th>
                  <th>Price now (US$)</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {assets.map((asset) => {
                  const current = asset.kind === "manual" ? asset.manual_price_usd : livePrice(asset.kind);
                  return (
                    <tr key={asset.id}>
                      <td>{asset.name}</td>
                      <td style={{ color: "var(--muted)" }}>{KIND_LABELS[asset.kind]}</td>
                      <td className="num">{current ? unitPrice(current, "usd") : "—"}</td>
                      <td>
                        <button className="link" onClick={() => remove(asset)}>
                          Delete
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
