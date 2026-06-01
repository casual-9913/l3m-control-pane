function initChatApp() {
  const statusEl = document.querySelector('#status');
  const chatEl = document.querySelector('#chat');
  const messageEl = document.querySelector('#message');
  const sendBtn = document.querySelector('#sendBtn');
  const renderToggle = document.querySelector('#renderToggle');
  // const topKEl = document.querySelector('#topK');

  const requiredElements = {
    status: statusEl,
    chat: chatEl,
    message: messageEl,
    sendButton: sendBtn,
    renderToggle,
  };

  const missingElements = Object.entries(requiredElements)
    .filter(([, element]) => !element)
    .map(([name]) => name);

  if (missingElements.length > 0) {
    console.error(`Missing required DOM element(s): ${missingElements.join(', ')}`);
    return;
  }

  function showElement(element) {
    element.hidden = false;
    element.classList.remove('is-hidden');
    element.style.removeProperty('display');
  }

  function hideElement(element) {
    element.classList.add('is-hidden');
    element.hidden = true;
  }

  function showError(value) {
    statusEl.textContent = typeof value === 'string'
      ? value
      : JSON.stringify(value, null, 2);

    showElement(statusEl);
  }

  function hideStatus() {
    statusEl.textContent = '';
    hideElement(statusEl);
  }

  function showChat() {
    showElement(chatEl);
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#039;');
  }

  function tryFormatJson(text) {
    try {
      return JSON.stringify(JSON.parse(text), null, 2);
    } catch {
      return null;
    }
  }

  function looksLikeYaml(text) {
    const trimmed = text.trim();

    if (!trimmed) return false;

    return (
      /^[a-zA-Z0-9_-]+:\s*.+/m.test(trimmed) ||
      /^-\s+.+/m.test(trimmed) ||
      /^[a-zA-Z0-9_-]+:\s*$/m.test(trimmed)
    );
  }

  function renderAssistantText(rawText) {
    const text = String(rawText ?? '').trim();
    const formattedJson = tryFormatJson(text);

    if (formattedJson !== null) {
      return `<pre><code class="language-json">${escapeHtml(formattedJson)}</code></pre>`;
    }

    if (looksLikeYaml(text) && !text.includes('```')) {
      return `<pre><code class="language-yaml">${escapeHtml(text)}</code></pre>`;
    }

    if (window.marked && window.DOMPurify) {
      const html = marked.parse(String(rawText ?? ''), {
        gfm: true,
        breaks: true,
      });

      return DOMPurify.sanitize(html);
    }

    return escapeHtml(String(rawText ?? ''));
  }

  function updateMessageRendering(wrapper) {
    const role = wrapper.dataset.role;
    const rawText = wrapper.dataset.rawText || '';
    const shouldRender = role === 'assistant' && renderToggle.checked;

    wrapper.classList.toggle('rendered', shouldRender);

    if (shouldRender) {
      wrapper.innerHTML = renderAssistantText(rawText);
    } else {
      wrapper.textContent = rawText;
    }
  }

  function rerenderAssistantMessages() {
    document.querySelectorAll('.message.assistant').forEach(updateMessageRendering);
  }

  function addMessage(role, text, meta = '') {
    showChat();

    const wrapper = document.createElement('article');

    wrapper.className = `message ${role}`;
    wrapper.dataset.role = role;
    wrapper.dataset.rawText = String(text ?? '');

    updateMessageRendering(wrapper);

    if (meta) {
      const metaEl = document.createElement('div');
      metaEl.className = 'meta';
      metaEl.textContent = meta;
      wrapper.appendChild(metaEl);
    }

    chatEl.appendChild(wrapper);
    wrapper.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }

  async function readJsonOrText(response) {
    const responseText = await response.text();

    if (!responseText) return {};

    try {
      return JSON.parse(responseText);
    } catch {
      return responseText;
    }
  }

  async function postJson(url, body = {}) {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });

    const payload = await readJsonOrText(response);

    if (!response.ok) {
      const detail = typeof payload === 'object'
        ? payload.detail || payload.error || JSON.stringify(payload, null, 2)
        : payload;

      throw new Error(detail || `Request failed with HTTP ${response.status}`);
    }

    if (typeof payload !== 'object' || payload === null) {
      throw new Error(`Expected JSON from ${url}, but received: ${payload}`);
    }

    return payload;
  }

  function extractAssistantAnswer(payload) {
    const answer = payload.answer ?? payload.content ?? payload.message ?? '';

    if (typeof answer === 'string') return answer;

    return JSON.stringify(answer, null, 2);
  }

  renderToggle.addEventListener('change', rerenderAssistantMessages);

  sendBtn.addEventListener('click', async () => {
    const message = messageEl.value.trim();

    if (!message) return;

    hideStatus();
    addMessage('user', message);
    messageEl.value = '';
    sendBtn.disabled = true;

    try {
      const payload = await postJson('/api/chat', {
        message,
        // top_k: Number(topKEl.value || 5),
      });

      const answer = extractAssistantAnswer(payload);

      if (!answer.trim()) {
        throw new Error(`The server returned an empty answer. Payload: ${JSON.stringify(payload, null, 2)}`);
      }

      addMessage('assistant', answer);
    } catch (err) {
      showError(`Error:\n${err.message}`);
      console.error(err);
    } finally {
      sendBtn.disabled = false;
      messageEl.focus();
    }
  });

  messageEl.addEventListener('keydown', event => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      sendBtn.click();
    }
  });

  hideStatus();
  hideElement(chatEl);
}

document.addEventListener('DOMContentLoaded', initChatApp);