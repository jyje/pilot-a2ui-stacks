import React, { useEffect, useReducer, useRef, useState } from 'react';
import { MessageProcessor } from '@a2ui/web_core';
import { basicCatalog } from '@a2ui/web_core/catalogs/basic/v1';
import { BracesIcon } from 'lucide-react';
import { travelCatalog } from './travel-catalog';
import { TravelSurfaceNode } from './shadcn-chat/travel-surface';
import {
  CodeBlock, CodeBlockActions, CodeBlockContent, CodeBlockCopyButton, CodeBlockHeader, CodeBlockTitle,
} from './shadcn-chat/ui/code-block';
import {
  Trace, TraceCollapsible, TraceCollapsibleContent, TraceCollapsibleTrigger, TraceIcon, TraceLine, TraceTitle,
} from './shadcn-chat/ui/trace';

// Summarize what the user chose, so the submission reads like a chat message.
function describeSubmission(surface, messages) {
  const components = messages.find((message) => message.updateComponents)?.updateComponents.components ?? [];
  const answers = components.flatMap((component) => {
    const path = component.value?.['@path'];
    if (!path) return [];
    const value = surface.dataModel.get(path);
    const text = component.component === 'ChoicePicker'
      ? component.options.filter((option) => value?.includes(option.value)).map((option) => option.label).join(', ')
      : String(value ?? '').trim();
    return text ? [`${component.label}: ${text}`] : [];
  });
  return answers.join('\n');
}

export function TravelA2UI({ messages, onSubmit, locked = false, closed = false }) {
  const [surface, setSurface] = useState(null);
  const [, refresh] = useReducer((revision) => revision + 1, 0);
  const [status, setStatus] = useState('');
  const [wire, setWire] = useState(messages);
  const submitRef = useRef(onSubmit);
  submitRef.current = onSubmit;

  useEffect(() => {
    const controller = new AbortController();
    let pending = false;
    const processor = new MessageProcessor([basicCatalog, travelCatalog], undefined, {
      unifiedOutbound: true,
      outboundListener: async (message) => {
        if (!message.action || pending || controller.signal.aborted) return;
        const { name, context, surfaceId } = message.action;
        // Form submissions become the next chat turn; other actions patch this surface in place.
        if (name.startsWith('submit_')) {
          const surface = processor.model.getSurface(surfaceId);
          const text = describeSubmission(surface, messages) || '새 조건으로 다시 만들기';
          setWire([message]);
          submitRef.current?.(text, { name, context });
          return;
        }
        pending = true;
        setStatus('갱신하는 중입니다.');
        try {
          const response = await fetch('/api/actions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-A2UI-Generate': '1' },
            body: JSON.stringify(message),
            signal: controller.signal,
          });
          if (!response.ok) throw new Error(`서버 응답 ${response.status}`);
          const updates = await response.json();
          if (controller.signal.aborted) return;
          await processor.processMessages(updates);
          refresh();
          setWire(updates);
          setStatus('');
        } catch (error) {
          if (!controller.signal.aborted) setStatus(`갱신하지 못했습니다. ${error.message}`);
        } finally {
          pending = false;
        }
      },
    });
    processor.onSurfaceCreated(setSurface);
    try {
      processor.processMessages(messages);
    } catch (error) {
      setStatus(`화면을 표시하지 못했습니다. ${error.message}`);
    }
    return () => {
      controller.abort();
      processor.dispose();
    };
  }, [messages]);

  const json = JSON.stringify(wire, null, 2);
  return (
    <div className="min-w-0" aria-label="조합된 여행 정보" role="region">
      {surface && (
        <div inert={locked && !closed} className={locked && !closed ? 'opacity-60' : undefined}>
          <TravelSurfaceNode
            surface={surface}
            id={surface.rootId}
            onDataChange={refresh}
            readOnly={closed}
            onError={(error) => setStatus(`동작을 실행하지 못했습니다. ${error.message}`)}
          />
        </div>
      )}
      {status && !closed && <p className="text-sm text-muted-foreground" role="status">{status}</p>}
      {!closed && <Trace className="mt-2">
        <TraceCollapsible>
          <TraceCollapsibleTrigger>
            <TraceLine>
              <TraceIcon><BracesIcon /></TraceIcon>
              <TraceTitle>A2UI 메시지 보기</TraceTitle>
            </TraceLine>
          </TraceCollapsibleTrigger>
          <TraceCollapsibleContent>
            <CodeBlock size="sm">
              <CodeBlockHeader>
                <CodeBlockTitle>A2UI JSON</CodeBlockTitle>
                <CodeBlockActions><CodeBlockCopyButton value={json} /></CodeBlockActions>
              </CodeBlockHeader>
              <CodeBlockContent wrap className="max-h-64">{json}</CodeBlockContent>
            </CodeBlock>
          </TraceCollapsibleContent>
        </TraceCollapsible>
      </Trace>}
    </div>
  );
}
