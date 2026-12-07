import React, { useId } from "react"
import { ComponentContext } from "@a2ui/web_core"
import { RouteMap } from "./route-map"
import { Button } from "./ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "./ui/card"
import { Input } from "./ui/input"
import { Slider } from "./ui/slider"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./ui/tabs"
import { Textarea } from "./ui/textarea"

function binding(value) {
  return value && typeof value === "object" ? value["@path"] ?? value.path : undefined
}

function read(surface, value) {
  const path = binding(value)
  return path ? surface.dataModel.get(path) : value
}

// A closed surface is the record of an earlier turn: values stay, controls and media go.
export function TravelSurfaceNode({ surface, id, onDataChange, onError, readOnly = false }) {
  const inputId = useId()
  const model = surface.componentsModel.get(id)
  if (!model) return null
  const props = model.properties

  const render = (childId) => (
    <TravelSurfaceNode key={childId} surface={surface} id={childId} onDataChange={onDataChange} onError={onError} readOnly={readOnly} />
  )
  const value = (property) => read(surface, property)
  const write = (next) => {
    const path = binding(props.value)
    if (!path) return
    surface.dataModel.set(path, next)
    onDataChange()
  }

  if (readOnly) {
    if (["Button", "RouteMap", "Image"].includes(model.type)) return null
    if (["TextField", "DateTimeInput", "Slider", "ChoicePicker"].includes(model.type)) {
      const current = value(props.value)
      const text = model.type === "ChoicePicker"
        ? props.options.filter((option) => current?.includes(option.value)).map((option) => value(option.label)).join(", ")
        : String(current ?? "").trim()
      return text ? <p className="text-xs"><span className="text-muted-foreground">{value(props.label)}: </span>{text}</p> : null
    }
    if (model.type === "Tabs") {
      return (
        <div className="grid min-w-0 gap-2">
          {props.tabs.map((tab) => (
            <div key={tab.child} className="grid gap-1">
              <p className="text-xs font-medium">{value(tab.title)}</p>
              {render(tab.child)}
            </div>
          ))}
        </div>
      )
    }
    // A list of stop lines collapses into one sentence.
    if (model.type === "List" && surface.componentsModel.get(props.children[0])?.type === "Row") {
      const names = props.children.map((row) => {
        const column = surface.componentsModel.get(surface.componentsModel.get(row).properties.children[0])
        return value(surface.componentsModel.get(column.properties.children[0]).properties.text)
      })
      return <p className="text-xs">{names.join(" → ")}</p>
    }
  }

  switch (model.type) {
    case "Text":
      return (
        <p className={props.variant === "caption" ? "text-xs text-muted-foreground" : "text-sm whitespace-pre-line"}>
          {value(props.text)}
        </p>
      )
    case "Column":
      return <div className="grid min-w-0 gap-2">{props.children.map(render)}</div>
    case "Row": {
      // A text column followed by an action reads as one list line.
      const line = surface.componentsModel.get(props.children[0])?.type === "Column"
      return (
        <div className={line
          ? "flex min-w-0 items-center justify-between gap-2 [&>button]:h-7 [&>button]:shrink-0 [&>button]:text-xs [&>div]:flex [&>div]:min-w-0 [&>div]:flex-1 [&>div]:items-baseline [&>div]:gap-2 [&>div>p:first-child]:min-w-0 [&>div>p:first-child]:truncate [&>div>p:last-child]:shrink-0"
          : "flex min-w-0 flex-wrap gap-2"}>
          {props.children.map(render)}
        </div>
      )
    }
    case "RouteMap":
      return <RouteMap label={props.label} stops={props.stops} connect={props.connect} />
    case "List": {
      const lines = surface.componentsModel.get(props.children[0])?.type === "Row"
      return (
        <ul className={lines ? "min-w-0 list-none divide-y" : "grid min-w-0 list-none gap-3"}>
          {props.children.map((child) => <li key={child}>{render(child)}</li>)}
        </ul>
      )
    }
    case "Card": {
      const container = surface.componentsModel.get(props.child)
      const children = container?.type === "Column" ? container.properties.children : [props.child]
      const elements = children.map((child) => surface.componentsModel.get(child))
      const titleIndex = elements[0]?.type === "Image" ? 1 : 0
      const heading = elements[titleIndex]?.type === "Text" ? elements[titleIndex] : undefined
      const image = elements[0]?.type === "Image" ? elements[0] : undefined
      return (
        <Card size="sm" className={readOnly ? "min-w-0 gap-1 border border-dashed py-2 shadow-none" : "min-w-0 gap-2 border border-border/70 py-3 shadow-none"}>
          {image && render(image.id)}
          {heading && <CardHeader><CardTitle>{value(heading.properties.text)}</CardTitle></CardHeader>}
          <CardContent className="grid min-w-0 gap-2">
            {children.filter((child) => child !== heading?.id && child !== image?.id).map(render)}
          </CardContent>
        </Card>
      )
    }
    case "Button": {
      const child = surface.componentsModel.get(props.child)
      const label = child?.type === "Text" ? value(child.properties.text) : props.child
      const variant = { primary: "default", default: "outline", borderless: "ghost" }[props.variant] ?? "outline"

      async function activate() {
        try {
          const context = new ComponentContext(surface, id)
          const action = await context.dataContext.resolveAction(props.action, { userActivation: true })
          if (action) await context.dispatchAction(action)
        } catch (error) {
          onError(error)
        }
      }

      return (
        <Button type="button" size="sm" variant={variant} className="w-fit max-w-full whitespace-normal" onClick={() => void activate()}>
          {label}
        </Button>
      )
    }
    case "Tabs":
      return (
        <Tabs defaultValue={props.tabs[0]?.child} className="min-w-0">
          <TabsList className="max-w-full flex-wrap">
            {props.tabs.map((tab) => <TabsTrigger key={tab.child} value={tab.child}>{value(tab.title)}</TabsTrigger>)}
          </TabsList>
          {props.tabs.map((tab) => <TabsContent key={tab.child} value={tab.child}>{render(tab.child)}</TabsContent>)}
        </Tabs>
      )
    case "Image":
      return <img src={value(props.url)} alt={value(props.description) ?? ""} className="max-h-44 w-full object-contain" loading="lazy" />
    case "DateTimeInput":
      return (
        <div className="grid max-w-sm gap-1.5">
          <label htmlFor={inputId} className="text-sm font-medium">{value(props.label)}</label>
          <Input id={inputId} type="date" value={value(props.value) ?? ""} min={value(props.min)} max={value(props.max)} onChange={(event) => write(event.target.value)} />
        </div>
      )
    case "ChoicePicker": {
      const selected = value(props.value) ?? []
      const multiple = props.variant === "multipleSelection"
      const toggle = (option) => {
        if (!multiple) return write([option])
        write(selected.includes(option) ? selected.filter((item) => item !== option) : [...selected, option])
      }
      return (
        <div role="group" aria-labelledby={inputId} className="grid gap-2">
          <span id={inputId} className="text-sm font-medium">{value(props.label)}</span>
          <div className="flex flex-wrap gap-2">
            {props.options.map((option) => (
              <Button
                key={option.value}
                type="button"
                size="sm"
                variant={selected.includes(option.value) ? "default" : "outline"}
                aria-pressed={selected.includes(option.value)}
                className="max-w-full whitespace-normal"
                onClick={() => toggle(option.value)}
              >
                {value(option.label)}
              </Button>
            ))}
          </div>
        </div>
      )
    }
    case "TextField": {
      const Field = props.variant === "longText" ? Textarea : Input
      return (
        <div className="grid max-w-lg gap-1.5">
          <label htmlFor={inputId} className="text-sm font-medium">{value(props.label)}</label>
          <Field id={inputId} inputMode={props.variant === "number" ? "decimal" : undefined} value={value(props.value) ?? ""} placeholder={value(props.placeholder)} maxLength={200} onChange={(event) => write(event.target.value)} />
        </div>
      )
    }
    case "Slider": {
      const min = props.min ?? 0
      const current = value(props.value) ?? min
      const label = value(props.label)
      return (
        <div className="grid max-w-sm gap-2">
          <div className="flex justify-between gap-4 text-sm">
            <span id={inputId}>{label}</span><span className="tabular-nums">{current}</span>
          </div>
          <Slider
            aria-labelledby={inputId}
            value={[current]}
            min={min}
            max={props.max}
            step={props.steps ? (props.max - min) / props.steps : 1}
            onValueChange={(next) => write(Array.isArray(next) ? next[0] : next)}
          />
        </div>
      )
    }
    default:
      return null
  }
}
