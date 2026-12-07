import type { UIMessage } from "ai"

export type Weather = {
  city: string
  country: string
  rows: { date: string; condition: string; high: number; low: number; precipitation: number }[]
}
export type Currency = {
  base: string
  target: string
  amount: number
  converted: number
  rows: { date: string; rate: number }[]
}
export type TravelMessage = UIMessage<unknown, {
  weather: Weather
  currency: Currency
  a2ui: { messages: object[]; plan?: object }
}>
export type TravelOptions = {
  countries: { code: string; name: string; currency: string }[]
  currencies: string[]
  firstDate: string
  lastDate: string
}
export type SampleQuery = {
  country: string
  date: string
  kind: "both" | "weather" | "currency"
  target: string
  amount: string
}
