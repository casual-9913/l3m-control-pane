const statusEl = document.querySelector('#status');
const chatEl = document.querySelector('#chat');
const messageEl = document.querySelector('#message');
const sendBtn = document.querySelector('#sendBtn');
const indexBtn = document.querySelector('#indexBtn');
const healthBtn = document.querySelector('#healthBtn');
const useRagEl = document.querySelector('#useRag');
const useToolsEl = document.querySelector('#useTools');
const topKEl = document.querySelector('#topK');

function setStatus(value) {
  statusEl.textContent = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}

function addMessage(role, text, meta = '') {
  const wrapper = document.createElement('article');
  wrapper.className = `message ${role}`;
  wrapper.textContent = text;
  if (meta) {
    const metaEl = document.createElement('div');
    metaEl.className = 'meta';
    metaEl.textContent = meta;
    wrapper.appendChild(metaEl);
  }
  chatEl.appendChild(wrapper);
  wrapper.scrollIntoView({ behavior: 'smooth', block: 'end' });
}

async function postJson(url, body = {}) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail || JSON.stringify(payload));
  }
  return payload;
}

sendBtn.addEventListener('click', async () => {
  const message = messageEl.value.trim();
  if (!message) return;
  addMessage('user', message);
  messageEl.value = '';
  sendBtn.disabled = true;
  setStatus('Thinking...');

  try {
    const payload = await postJson('/api/chat', {
      message,
      use_rag: useRagEl.checked,
      use_tools: useToolsEl.checked,
      top_k: Number(topKEl.value || 5),
    });

    const sources = payload.sources.map(s => `- ${s.source}#${s.chunk_index} distance=${s.distance}`).join('\n');
    const tools = payload.tool_events.map(t => `- ${t.name} ${JSON.stringify(t.arguments)}`).join('\n');
    const meta = [
      sources ? `Sources:\n${sources}` : '',
      tools ? `Tool calls:\n${tools}` : '',
    ].filter(Boolean).join('\n\n');

    addMessage('assistant', payload.answer || '(empty response)', meta);
    setStatus('Ready.');
  } catch (err) {
    setStatus(`Error: ${err.message}`);
  } finally {
    sendBtn.disabled = false;
  }
});

messageEl.addEventListener('keydown', event => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
    sendBtn.click();
  }
});

indexBtn.addEventListener('click', async () => {
  indexBtn.disabled = true;
  setStatus('Rebuilding RAG index...');
  try {
    const payload = await postJson('/api/index');
    setStatus(payload);
  } catch (err) {
    setStatus(`Index error: ${err.message}`);
  } finally {
    indexBtn.disabled = false;
  }
});

healthBtn.addEventListener('click', async () => {
  try {
    const response = await fetch('/api/health');
    setStatus(await response.json());
  } catch (err) {
    setStatus(`Health error: ${err.message}`);
  }
});
