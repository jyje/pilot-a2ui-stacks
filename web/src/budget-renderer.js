import { createElement as h } from 'react';
import { createRoot } from 'react-dom/client';
import { defineCatalog } from '@json-render/core';
import { ActionProvider, defineRegistry, Renderer, StateProvider, VisibilityProvider } from '@json-render/react';
import { schema } from '@json-render/react/schema';
import { shadcnComponentDefinitions } from '@json-render/shadcn/catalog';
import { shadcnComponents } from '@json-render/shadcn';
import './budget-renderer.css';

const catalog = defineCatalog(schema, { components: shadcnComponentDefinitions, actions: {} });
const { registry } = defineRegistry(catalog, { components: {
  Card: shadcnComponents.Card,
  Stack: shadcnComponents.Stack,
  Text: shadcnComponents.Text,
  Button: shadcnComponents.Button,
} });

export function mountBudget(container, messages, sendAction) {
  const surfaceId = messages.find((message) => message.createSurface).createSurface.surfaceId;
  const definitions = messages.find((message) => message.updateComponents).updateComponents.components;
  const components = new Map(definitions.map((component) => [component.id, component]));
  const handlers = {};
  const root = createRoot(container);
  let data;

  for (const component of definitions) {
    if (component.component !== 'Button') continue;
    const event = component.action.event;
    handlers[event.name] = () => sendAction({
      version: '1.0',
      action: {
        name: event.name,
        surfaceId,
        sourceComponentId: component.id,
        timestamp: new Date().toISOString(),
        context: Object.fromEntries(Object.entries(event.context).map(([key, binding]) => [
          key, data[binding['@path'].slice(1)],
        ])),
      },
    });
  }

  function update(updates) {
    const patch = updates.find((message) => message.updateDataModel?.surfaceId === surfaceId);
    if (!patch) return;
    data = patch.updateDataModel.value;
    const elements = {};
    for (const component of definitions) {
      const { id, component: type, children, child, text } = component;
      if (type === 'Card') {
        const body = components.get(child);
        elements[id] = {
          type: 'Card',
          props: { title: components.get(body.children[0]).text },
          children: body.children.slice(1),
        };
      } else if (type === 'Column') {
        const horizontal = id.endsWith('_controls') || id === 'scenario_body';
        elements[id] = {
          type: 'Stack',
          props: { direction: horizontal ? 'horizontal' : 'vertical', align: 'stretch' },
          children,
        };
      } else if (type === 'Text') {
        const value = typeof text === 'string' ? text : data[text['@path'].slice(1)];
        elements[id] = { type: 'Text', props: { text: value ?? '' }, children: [] };
      } else if (type === 'Button') {
        elements[id] = {
          type: 'Button',
          props: { label: components.get(child).text, variant: 'secondary' },
          on: { press: { action: component.action.event.name } },
          children: [],
        };
      }
    }

    root.render(h(StateProvider, null,
      h(VisibilityProvider, null,
        h(ActionProvider, { handlers },
          h(Renderer, { spec: { root: 'root', elements }, registry }),
        ),
      ),
    ));
  }

  update(messages);
  return { update, dispose: () => root.unmount() };
}
