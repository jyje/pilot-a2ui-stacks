import React, { useEffect, useRef } from "react"
import L from "leaflet"
import "leaflet/dist/leaflet.css"

export const DAY_COLORS = ["#1d4ed8", "#c2410c", "#047857", "#7e22ce", "#be123c"]

export function RouteMap({ label, stops, connect = true }) {
  const container = useRef(null)

  useEffect(() => {
    const map = L.map(container.current, { scrollWheelZoom: false })
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map)
    const points = stops.map((stop) => [stop.lat, stop.lon])
    if (connect) L.polyline(points, { color: "#475569", weight: 2, dashArray: "6 6" }).addTo(map)
    stops.forEach((stop, index) => {
      L.marker(points[index], {
        title: `${index + 1} ${stop.name}`,
        icon: L.divIcon({
          className: "",
          iconSize: [26, 26],
          html: `<span class="route-pin" style="background:${DAY_COLORS[stop.day - 1]}">${index + 1}</span>`,
        }),
      }).addTo(map).bindTooltip(stop.name)
    })
    const fit = () => {
      map.invalidateSize()
      map.fitBounds(points, { padding: [28, 28], maxZoom: 15, animate: false })
    }
    fit()
    // The container is resized when a tab opens or the window changes.
    const observer = new ResizeObserver(fit)
    observer.observe(container.current)
    return () => {
      observer.disconnect()
      map.remove()
    }
  }, [stops, connect])

  return <div ref={container} role="region" aria-label={label} className="isolate h-44 w-full overflow-hidden rounded-xl border sm:h-56" />
}
