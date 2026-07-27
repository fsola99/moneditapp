import { Delta, tone } from "./Delta";
import { money, monthName, percent, quantity, toNumber, unitPrice } from "../format";
import { KIND_LABELS, type Currency, type Portfolio } from "../types";

interface Props {
  portfolio: Portfolio;
  currency: Currency;
  onEdit: () => void;
}

export function PortfolioView({ portfolio, currency, onEdit }: Props) {
  const isBaseline = portfolio.gain_percentage === null;

  if (portfolio.holdings.length === 0) {
    return (
      <div className="panel empty">
        <h3>Nothing recorded for {monthName(portfolio.month)}</h3>
        <p>
          Enter what you held at the end of the month and moneditapp will value it, then
          measure it against the month before.
        </p>
        <p style={{ marginTop: 18 }}>
          <button className="action" onClick={onEdit}>
            Record this month
          </button>
        </p>
      </div>
    );
  }

  return (
    <>
      {portfolio.unpriced.length > 0 && (
        <div className="notice warn">
          No price available for {portfolio.unpriced.join(", ")}. Those holdings are
          counted as zero until a price comes back.
        </div>
      )}

      <div className="headline">
        <div className="figure lead">
          <div className="label">Net worth — {monthName(portfolio.month)}</div>
          <div className="value num">{money(portfolio.total, currency)}</div>
          <div className="note">
            {isBaseline ? (
              "First month recorded — the baseline everything after is measured from."
            ) : (
              <>
                was {money(portfolio.previous_total, currency)} last month
              </>
            )}
          </div>
        </div>

        <div className="figure">
          <div className="label">{isBaseline ? "Gain" : "Gain this month"}</div>
          <div className={`value num ${isBaseline ? "flat" : tone(portfolio.gain)}`}>
            {isBaseline ? "—" : money(portfolio.gain, currency)}
          </div>
          <div className="note">
            {isBaseline ? "Nothing to compare against yet" : percent(portfolio.gain_percentage, true)}
          </div>
        </div>

        <div className="figure">
          <div className="label">Paid in</div>
          <div className="value num">{money(portfolio.contributions, currency)}</div>
          <div className="note">Money you added, not counted as gain</div>
        </div>
      </div>

      <div className="panel">
        <h2>Holdings</h2>
        <p className="hint">
          What each position is worth, and what it did since last month with your
          contributions taken out.
        </p>

        <div className="scroller">
          <table>
            <thead>
              <tr>
                <th>Asset</th>
                <th>Quantity</th>
                <th>Price</th>
                <th>Value</th>
                <th>Share</th>
                <th>Change</th>
              </tr>
            </thead>
            <tbody>
              {portfolio.holdings.map((holding) => (
                <tr key={holding.asset_id}>
                  <td>
                    <div className="asset-name">
                      <span>{holding.name}</span>
                      <span className="kind">{KIND_LABELS[holding.kind]}</span>
                    </div>
                  </td>
                  <td className="num">{quantity(holding.quantity)}</td>
                  <td className="num">
                    {holding.priced ? unitPrice(holding.price, currency) : "—"}
                  </td>
                  <td className="num">{money(holding.value, currency)}</td>
                  <td>
                    <div className="share">
                      <span className="num">{percent(holding.share)}</span>
                      <span className="track">
                        <span
                          className="fill"
                          style={{ width: `${Math.min(toNumber(holding.share), 100)}%` }}
                        />
                      </span>
                    </div>
                  </td>
                  <td>
                    <Delta
                      amount={holding.change}
                      percentage={holding.change_percentage}
                      currency={currency}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
