# shadcn Chat source

[Base Rhea Chat example](https://ui.shadcn.com/docs/ai-elements/base/chat) uses the
[upstream ChatDemo](https://github.com/shadcn-ui/ui/blob/e4734c7c1a09272e5fad0713cee2b35979eedad4/apps/v4/examples/base/chat-demo.tsx).
This port retains the message scroller, anchored user turns, bubble, empty state,
reset, composer, and context-menu composition. The transport renders the
existing Python travel API's text, weather, currency, and A2UI parts inside the
assistant's message.

Files in `ui/` are from the official `base-rhea` registry. Registry aliases
were resolved to local files and the registry's Lucide icon choices were used.
`shadcn-utilities.css` is from the same upstream revision as ChatDemo.
[Upstream MIT license](LICENSE-shadcn.md)
