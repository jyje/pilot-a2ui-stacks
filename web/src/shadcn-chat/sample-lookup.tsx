import * as React from "react"
import { Button } from "./ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card"
import { Input } from "./ui/input"
import type { SampleQuery, TravelOptions } from "./travel-types"

export function sampleDefaults(options: TravelOptions): SampleQuery {
  return {
    country: options.countries[0].code,
    date: options.lastDate,
    kind: "both",
    target: "USD",
    amount: "10000",
  }
}

export function SampleLookup({
  options,
  busy,
  onLookup,
}: {
  options: TravelOptions
  busy: boolean
  onLookup: (query: SampleQuery, text: string) => void
}) {
  const [query, setQuery] = React.useState(() => sampleDefaults(options))
  const country = options.countries.find((item) => item.code === query.country)!
  const selectClass = "h-9 min-w-0 rounded-md border bg-background px-2 text-sm"
  const change = <Key extends keyof SampleQuery>(key: Key, value: SampleQuery[Key]) =>
    setQuery((current) => ({ ...current, [key]: value }))

  return (
    <Card size="sm">
      <CardHeader>
        <CardTitle>날씨·환율 샘플 직접 조회</CardTitle>
        <CardDescription>합성 자료 · {options.firstDate}~{options.lastDate}</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2" onSubmit={(event) => {
          event.preventDefault()
          const kind = { both: "Weather and exchange rates", weather: "Weather", currency: "Exchange rates" }[query.kind]
          const amount = query.kind === "weather" ? "" : ` · ${query.amount} ${country.currency} → ${query.target}`
          onLookup(query, `${kind} for ${country.name} on ${query.date}${amount}`)
        }}>
          <label className="grid gap-1">Country
            <select aria-label="Country" className={selectClass} value={query.country} onChange={(event) => change("country", event.target.value)}>
              {options.countries.map((item) => <option key={item.code} value={item.code}>{item.name}</option>)}
            </select>
          </label>
          <label className="grid gap-1">Snapshot date
            <Input type="date" value={query.date} min={options.firstDate} max={options.lastDate} required onChange={(event) => change("date", event.target.value)} />
          </label>
          <label className="grid gap-1">Show
            <select aria-label="Show" className={selectClass} value={query.kind} onChange={(event) => change("kind", event.target.value as SampleQuery["kind"])}>
              <option value="both">Weather and exchange rates</option>
              <option value="weather">Weather</option>
              <option value="currency">Exchange rates</option>
            </select>
          </label>
          {query.kind !== "weather" && <>
            <label className="grid gap-1">Amount ({country.currency})
              <Input type="number" min="0.01" max="10000000" step="0.01" required value={query.amount} onChange={(event) => change("amount", event.target.value)} />
            </label>
            <label className="grid gap-1">Convert to
              <select aria-label="Convert to" className={selectClass} value={query.target} onChange={(event) => change("target", event.target.value)}>
                {options.currencies.map((currency) => <option key={currency}>{currency}</option>)}
              </select>
            </label>
          </>}
          <Button type="submit" disabled={busy} className="self-end">Look up data</Button>
        </form>
      </CardContent>
    </Card>
  )
}
