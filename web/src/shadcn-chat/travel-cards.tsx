import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import type { Weather, Currency } from "./travel-types";
const rateFormat = new Intl.NumberFormat('en', { maximumSignificantDigits: 6 });
const money = (value: number, currency: string) => new Intl.NumberFormat('en', {
  style: 'currency', currency, currencyDisplay: 'code',
}).format(value);

export function WeatherCard({ data }: { data: Weather }) {
  const latest = data.rows.at(-1)!;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Daily weather</CardTitle>
        <CardDescription>{data.city}, {data.country} · synthetic observations</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
      <div className="grid gap-1 tabular-nums">
        <strong className="text-2xl text-primary">{latest.high}°C</strong>
        <span className="text-sm text-muted-foreground">{latest.condition} · low {latest.low}°C</span>
      </div>
      <div className="overflow-x-auto text-sm tabular-nums [&_th]:text-left [&_th]:font-medium [&_th]:p-2 [&_td]:p-2 [&_tr]:border-b [&_tr]:whitespace-nowrap">
        <table className="w-full">
          <thead><tr><th scope="col">Date</th><th scope="col">Conditions</th><th scope="col">Low / high</th><th scope="col">Rain</th></tr></thead>
          <tbody>
            {data.rows.map((row) => (
              <tr key={row.date}>
                <th scope="row"><time dateTime={row.date}>{row.date}</time></th>
                <td>{row.condition}</td><td>{row.low} / {row.high}°C</td><td>{row.precipitation} mm</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      </CardContent>
    </Card>
  );
}

export function CurrencyCard({ data }: { data: Currency }) {
  const latest = data.rows.at(-1)!.rate;
  const change = (latest / data.rows[0].rate - 1) * 100;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Exchange rates</CardTitle>
        <CardDescription>{data.base} → {data.target} · synthetic rates</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
      <div className="grid gap-1 tabular-nums">
        <strong className="text-2xl text-primary">{money(data.converted, data.target)}</strong>
        <span className="text-sm text-muted-foreground">{money(data.amount, data.base)} at the selected date’s rate</span>
      </div>
      <p className="text-sm text-muted-foreground">
        1 {data.base} = {rateFormat.format(latest)} {data.target}
        {data.rows.length > 1 && <> · {change > 0 ? '+' : ''}{change.toFixed(2)}% over shown dates</>}
      </p>
      <div className="overflow-x-auto text-sm tabular-nums [&_th]:text-left [&_th]:font-medium [&_th]:p-2 [&_td]:p-2 [&_tr]:border-b [&_tr]:whitespace-nowrap">
        <table className="w-full">
          <thead><tr><th scope="col">Date</th><th scope="col">{data.target} per {data.base}</th></tr></thead>
          <tbody>{data.rows.map((row) => (
            <tr key={row.date}>
              <th scope="row"><time dateTime={row.date}>{row.date}</time></th>
              <td>{rateFormat.format(row.rate)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      </CardContent>
    </Card>
  );
}
