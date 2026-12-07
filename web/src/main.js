import '@a2ui/lit';
import { MessageProcessor } from '@a2ui/web_core';
import { basicCatalog } from '@a2ui/web_core/catalogs/basic/v1';
import './style.css';

const app = document.querySelector('#app');
app.innerHTML = `
  <header class="top"><a class="brand" href="/" aria-label="A2UI Studio home"><span class="brand-mark">a</span><span>A2UI <b>Studio</b></span></a><span class="badge">LOCAL DEMO <i></i></span></header>
  <main class="layout">
    <section class="intro"><p class="eyebrow"><span></span> AGENT TO USER INTERFACE</p><h1>Interfaces that<br><em>take shape.</em></h1><p class="lede">Explore how a structured message becomes an interface. Choose a scene to see the result, then inspect what arrived.</p>
      <div class="scenes" role="group" aria-label="Choose a scene"><p class="label">CHOOSE A SCENE</p><button type="button" data-scene="welcome" class="scene selected" aria-pressed="true"><span class="scene-icon">✳</span><span><strong>Welcome message</strong><small>A first interaction</small></span><span class="arrow">↗</span></button><button type="button" data-scene="status" class="scene" aria-pressed="false"><span class="scene-icon alt">◉</span><span><strong>Project status</strong><small>A new data model</small></span><span class="arrow">↗</span></button></div>
      <div class="footnote"><span>↳</span><p><b>What you are seeing</b><br>Example data is served locally. No model or API key is needed.</p></div>
    </section>
    <section class="workspace" aria-label="A2UI preview"><div class="workspace-head"><div><p class="label">LIVE PREVIEW</p><h2>A surface, in motion</h2></div><span class="live" id="connection"><i></i> CONNECTING</span></div><div class="preview"><div class="preview-top"><span class="dots"><i></i><i></i><i></i></span><span>Preview / <span id="scene-name">Welcome message</span></span><span class="preview-mode">● &nbsp;Interactive</span></div><div class="canvas"><div class="surface-intro"><div class="symbol">✳</div><span>AN INTERFACE FOR YOU</span></div><div id="surface" aria-live="polite">Loading example…</div></div><div class="preview-bottom"><span>✦ &nbsp; Powered by structured messages</span><span>A2UI 1.0</span></div></div><details class="wire"><summary><span><b>View the message</b><small>Inspect the JSON behind this interface</small></span><span class="plus">+</span></summary><pre id="wire-content"></pre></details><p id="status" class="status" role="status"></p></section>
  </main><footer><span>A2UI STUDIO <span> / </span> AN INTERACTIVE PILOT</span><span>Built to explore, not to guess. &nbsp; ✳</span></footer>`;

const target = document.querySelector('#surface');
const status = document.querySelector('#status');
let requestId = 0;
async function showScenario(name) {
  const current = ++requestId;
  status.textContent = '';
  try {
    const response = await fetch(`/api/scenarios/${encodeURIComponent(name)}`);
    if (!response.ok) throw new Error(`Server returned ${response.status}`);
    const messages = await response.json();
    if (current !== requestId) return;
    const processor = new MessageProcessor([basicCatalog]);
    processor.onSurfaceCreated((surface) => {
      const element = document.createElement('a2ui-surface');
      element.surface = surface;
      target.replaceChildren(element);
    });
    await processor.processMessages(messages);
    document.querySelector('#connection').innerHTML = '<i></i> READY';
    document.querySelector('#wire-content').textContent = JSON.stringify(messages, null, 2);
    document.querySelector('#scene-name').textContent = name === 'welcome' ? 'Welcome message' : 'Project status';
    document.querySelectorAll('.scene').forEach((button) => {
      const selected = button.dataset.scene === name;
      button.classList.toggle('selected', selected);
      button.setAttribute('aria-pressed', String(selected));
    });
  } catch (error) {
    if (current !== requestId) return;
    document.querySelector('#connection').textContent = 'UNAVAILABLE';
    target.textContent = 'The example could not be loaded.';
    status.textContent = `Start the local API and try again. ${error.message}`;
  }
}
document.querySelectorAll('.scene').forEach((button) => button.addEventListener('click', () => showScenario(button.dataset.scene)));
showScenario('welcome');
