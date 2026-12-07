# Architecture and verification

The Python 3.15 fixture API returns three A2UI 1.0 messages: `createSurface`, `updateComponents`, and `updateDataModel`. The browser passes them to the official `@a2ui/web_core` message processor and the `@a2ui/lit` renderer. The two scenes use the same component definitions and different values. Each switch creates a fresh processor and surface.

```mermaid
flowchart LR
  API[Python fixture API] -->|A2UI JSON| Processor[Official message processor]
  Processor --> Renderer[Official Lit renderer]
  Renderer --> Browser[Browser preview]
```

This is a deterministic demonstration, not a live agent. It does not yet implement streamed messages, a user-action round trip, authentication, or production deployment.

The browser test exercises each scene and the API error state at desktop and mobile sizes, checks for horizontal overflow, and detects uncaught JavaScript errors. The Python tests check message structure and unknown scenarios.
