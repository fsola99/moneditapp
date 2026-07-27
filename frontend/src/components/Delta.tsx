import { percent, signedMoney, toNumber } from "../format";
import type { Currency, Money } from "../types";

/** The class that colours a figure: up when it gained, down when it lost. */
export function tone(value: Money | null | undefined): string {
  const amount = toNumber(value);
  if (amount > 0) return "up";
  if (amount < 0) return "down";
  return "flat";
}

interface Props {
  amount: Money | null;
  percentage?: Money | null;
  currency: Currency;
}

/** A gain or loss, signed and coloured, with its percentage when there is one. */
export function Delta({ amount, percentage, currency }: Props) {
  if (amount === null) return <span className="flat">—</span>;

  return (
    <span className={`num ${tone(amount)}`}>
      {signedMoney(amount, currency)}
      {percentage !== null && percentage !== undefined && (
        <span style={{ opacity: 0.75 }}> ({percent(percentage, true)})</span>
      )}
    </span>
  );
}
