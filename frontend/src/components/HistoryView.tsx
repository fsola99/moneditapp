import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { money, monthName, percent, shortMonth, toNumber } from "../format";
import { tone } from "./Delta";
import type { Currency, HistoryPoint } from "../types";

interface Props {
  points: HistoryPoint[];
  currency: Currency;
}

const UP = "#2ed9a3";
const DOWN = "#ff4767";
const AXIS = "#5d7186";
const GRID = "#23303d";

export function HistoryView({ points, currency }: Props) {
  if (points.length === 0) {
    return (
      <div className="panel empty">
        <h3>No history yet</h3>
        <p>
          Record a couple of months and this becomes a picture of what your money did —
          and how much of it was growth rather than saving.
        </p>
      </div>
    );
  }

  const series = points.map((point) => ({
    month: point.month,
    total: toNumber(point.total),
    gain: toNumber(point.gain),
    contributions: toNumber(point.contributions),
  }));

  const totalGain = series.reduce((sum, point) => sum + point.gain, 0);
  const totalPaidIn = series.reduce((sum, point) => sum + point.contributions, 0);

  const compact = (value: number) =>
    value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });

  const shell = {
    background: "#18222d",
    border: "1px solid #23303d",
    borderRadius: 10,
    fontSize: 13,
  };

  return (
    <>
      <div className="headline">
        <div className="figure">
          <div className="label">Total gained</div>
          <div className={`value num ${tone(totalGain.toString())}`}>
            {money(totalGain.toString(), currency)}
          </div>
          <div className="note">Across {points.length} recorded months</div>
        </div>
        <div className="figure">
          <div className="label">Total paid in</div>
          <div className="value num">{money(totalPaidIn.toString(), currency)}</div>
          <div className="note">Your own money, excluded from gains</div>
        </div>
      </div>

      <div className="panel">
        <h2>Net worth</h2>
        <p className="hint">What everything was worth at the end of each month.</p>
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={series} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
              <defs>
                <linearGradient id="worth" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={UP} stopOpacity={0.32} />
                  <stop offset="100%" stopColor={UP} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis
                dataKey="month"
                tickFormatter={shortMonth}
                stroke={AXIS}
                tickLine={false}
                axisLine={{ stroke: GRID }}
                fontSize={12}
              />
              <YAxis
                tickFormatter={compact}
                stroke={AXIS}
                tickLine={false}
                axisLine={false}
                width={58}
                fontSize={12}
              />
              <Tooltip
                contentStyle={shell}
                labelStyle={{ color: "#e8eef5" }}
                labelFormatter={(month) => monthName(String(month))}
                formatter={(value) => [money(String(value ?? 0), currency), "Net worth"]}
              />
              <Area
                type="monotone"
                dataKey="total"
                stroke={UP}
                strokeWidth={2}
                fill="url(#worth)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="panel">
        <h2>Gain each month</h2>
        <p className="hint">
          Growth only — money you paid in has been taken out, so a green bar is the
          portfolio working rather than you saving.
        </p>
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={series} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis
                dataKey="month"
                tickFormatter={shortMonth}
                stroke={AXIS}
                tickLine={false}
                axisLine={{ stroke: GRID }}
                fontSize={12}
              />
              <YAxis
                tickFormatter={compact}
                stroke={AXIS}
                tickLine={false}
                axisLine={false}
                width={58}
                fontSize={12}
              />
              <Tooltip
                cursor={{ fill: "#ffffff08" }}
                contentStyle={shell}
                labelStyle={{ color: "#e8eef5" }}
                labelFormatter={(month) => monthName(String(month))}
                formatter={(value) => [money(String(value ?? 0), currency), "Gain"]}
              />
              <Bar dataKey="gain" radius={[3, 3, 0, 0]}>
                {series.map((point) => (
                  <Cell key={point.month} fill={point.gain >= 0 ? UP : DOWN} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="legend">
          <span>
            <i style={{ background: UP }} />
            Grew
          </span>
          <span>
            <i style={{ background: DOWN }} />
            Shrank
          </span>
        </div>
      </div>

      <div className="panel">
        <h2>Month by month</h2>
        <div className="scroller">
          <table>
            <thead>
              <tr>
                <th>Month</th>
                <th>Net worth</th>
                <th>Paid in</th>
                <th>Gain</th>
                <th>Return</th>
              </tr>
            </thead>
            <tbody>
              {[...points].reverse().map((point) => (
                <tr key={point.month}>
                  <td>{monthName(point.month)}</td>
                  <td className="num">{money(point.total, currency)}</td>
                  <td className="num">{money(point.contributions, currency)}</td>
                  <td className={`num ${tone(point.gain)}`}>{money(point.gain, currency)}</td>
                  <td className={`num ${tone(point.gain)}`}>
                    {percent(point.gain_percentage, true)}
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
