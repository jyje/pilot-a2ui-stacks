import '@a2ui/lit';
import { MessageProcessor } from '@a2ui/web_core';
import { basicCatalog } from '@a2ui/web_core/catalogs/basic/v1';
import './style.css';

document.querySelector('#app').innerHTML = `
  <header class="top">
    <a class="brand" href="/"><span aria-hidden="true">a</span>A2UI Studio</a>
    <div class="top-actions"><a href="/travel.html">여행 채팅</a><button id="reset" type="button" hidden>New chat</button></div>
  </header>
  <main class="chat">
    <section class="intro" id="intro">
      <h1>A2UI chat</h1>
      <p>Choose a request to see the interface returned by the local server.</p>
    </section>
    <section id="conversation" aria-label="Conversation"></section>
  </main>
  <nav class="composer" aria-label="Available requests">
    <div class="composer-inner">
      <button type="button" data-scene="welcome">Welcome message</button>
      <button type="button" data-scene="status">Project status</button>
      <button type="button" data-scene="budget">Budget dashboard</button>
      <button type="button" data-scene="generated" class="primary">Generate with an LLM <span aria-hidden="true">↗</span></button>
    </div>
  </nav>`;

const chat = document.querySelector('.chat');
const conversation = document.querySelector('#conversation');
const intro = document.querySelector('#intro');
const reset = document.querySelector('#reset');
const requests = document.querySelectorAll('[data-scene]');

async function readMessages(url, body) {
  const response = await fetch(url, body === undefined ? undefined : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-A2UI-Generate': '1' },
    body: body === null ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.error || `Server returned ${response.status}`);
  }
  return response.json();
}

async function addTurn(name, label) {
  intro.hidden = true;
  reset.hidden = false;
  const turn = document.createElement('article');
  turn.className = 'turn';
  turn.innerHTML = `
    <div class="request"><span class="speaker">You</span><p></p></div>
    <div class="reply">
      <span class="speaker">A2UI Studio</span>
      <div class="surface"></div>
      <p class="status" role="status">Loading…</p>
      <details class="wire" hidden><summary>View the message</summary><pre></pre></details>
    </div>`;
  turn.querySelector('.request p').textContent = label;
  conversation.append(turn);
  chat.scrollTop = chat.scrollHeight;

  const status = turn.querySelector('.status');
  const wire = turn.querySelector('.wire');
  const payload = wire.querySelector('pre');
  const showPayload = (messages) => {
    payload.textContent = JSON.stringify(messages, null, 2);
    wire.hidden = false;
  };
  let actionPending = false;
  let budget;
  async function sendAction(action) {
    if (!action.action || actionPending || !turn.isConnected) return;
    actionPending = true;
    status.textContent = budget ? 'Updating budget…' : 'Generating new text…';
    try {
      const messages = await readMessages('/api/actions', action);
      if (!turn.isConnected) return;
      if (budget) budget.update(messages);
      else await processor.processMessages(messages);
      showPayload(messages);
      status.textContent = budget ? 'Dashboard updated.' : 'Welcome message updated.';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      actionPending = false;
    }
  }
  const processor = new MessageProcessor([basicCatalog], undefined, {
    unifiedOutbound: true,
    outboundListener: sendAction,
  });
  turn.dispose = () => {
    budget?.dispose();
    processor.dispose();
  };
  processor.onSurfaceCreated((surface) => {
    const element = document.createElement('a2ui-surface');
    element.surface = surface;
    turn.querySelector('.surface').replaceChildren(element);
  });

  try {
    const messages = name === 'generated'
      ? await readMessages('/api/generate', null)
      : await readMessages(`/api/scenarios/${encodeURIComponent(name)}`);
    if (!turn.isConnected) return;
    const follow = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 24;
    if (name === 'budget') {
      const { mountBudget } = await import('./budget-renderer.js');
      if (!turn.isConnected) return;
      budget = mountBudget(turn.querySelector('.surface'), messages, sendAction);
    } else {
      await processor.processMessages(messages);
    }
    showPayload(messages);
    status.textContent = '';
    if (follow) chat.scrollTop = chat.scrollHeight;
  } catch (error) {
    status.textContent = name === 'generated'
      ? error.message
      : `The example could not be loaded. Start the local API and try again. ${error.message}`;
  }
}

requests.forEach((button) => button.addEventListener('click', () => {
  addTurn(button.dataset.scene, button.firstChild.textContent.trim());
}));
reset.addEventListener('click', () => {
  for (const turn of conversation.children) turn.dispose();
  conversation.replaceChildren();
  intro.hidden = false;
  reset.hidden = true;
  requests[0].focus();
});
