function initChatApp() {
  const statusEl = document.querySelector('#status');
  const chatEl = document.querySelector('#chat');
  const messageEl = document.querySelector('#message');
  const sendBtn = document.querySelector('#sendBtn');
  const renderToggle = document.querySelector('#renderToggle');
  const modelSelect = document.querySelector('#modelSelect');
  const reloadModelsBtn = document.querySelector('#reloadModelsBtn');
  const modelInfo = document.querySelector('#modelInfo');

  const requiredElements = {
    status: statusEl,
    chat: chatEl,
    message: messageEl,
    sendButton: sendBtn,
    renderToggle,
    modelSelect,
    reloadModelsButton: reloadModelsBtn,
    modelInfo,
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

  async function requestJson(url, options = {}) {
    const response = await fetch(url, options);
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

  async function getJson(url) {
    return requestJson(url, { method: 'GET' });
  }

  async function postJson(url, body = {}) {
    return requestJson(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  }

  function extractAssistantAnswer(payload) {
    const answer = payload.answer ?? payload.content ?? payload.message ?? '';

    if (typeof answer === 'string') return answer;

    return JSON.stringify(answer, null, 2);
  }

  function getSelectedModel() {
    return modelSelect.value.trim();
  }

  function setModelInfo(text) {
    modelInfo.textContent = text;
  }

  function setModelOptions(models, defaultModel) {
    const rememberedModel = localStorage.getItem('controlPane.selectedModel') || '';
    const currentModel = getSelectedModel();
    const preferredModel = rememberedModel || currentModel || defaultModel || '';

    modelSelect.innerHTML = '';

    if (!Array.isArray(models) || models.length === 0) {
      const option = document.createElement('option');
      option.value = defaultModel || '';
      option.textContent = defaultModel
        ? `${defaultModel} (configured fallback)`
        : 'No models found';
      modelSelect.appendChild(option);
      modelSelect.disabled = !defaultModel;
      return;
    }

    models.forEach(modelId => {
      const option = document.createElement('option');
      option.value = modelId;
      option.textContent = modelId;
      modelSelect.appendChild(option);
    });

    if (preferredModel && models.includes(preferredModel)) {
      modelSelect.value = preferredModel;
    } else if (defaultModel && models.includes(defaultModel)) {
      modelSelect.value = defaultModel;
    } else {
      modelSelect.value = models[0];
    }

    modelSelect.disabled = false;
    localStorage.setItem('controlPane.selectedModel', modelSelect.value);
  }

  async function loadModels() {
    reloadModelsBtn.disabled = true;
    modelSelect.disabled = true;
    setModelInfo('Loading models from /api/models...');

    try {
      const payload = await getJson('/api/models');
      const models = payload.models || [];
      const defaultModel = payload.default_model || '';

      setModelOptions(models, defaultModel);
      setModelInfo(`Loaded ${models.length} model(s). Selected: ${getSelectedModel() || 'none'}`);
      hideStatus();
    } catch (err) {
      setModelInfo('Model discovery failed. Check that the llama.cpp/OpenAI-compatible server is reachable.');
      showError(`Error loading models:\n${err.message}`);
      console.error(err);
    } finally {
      reloadModelsBtn.disabled = false;
    }
  }

  renderToggle.addEventListener('change', rerenderAssistantMessages);

  modelSelect.addEventListener('change', () => {
    const selectedModel = getSelectedModel();
    localStorage.setItem('controlPane.selectedModel', selectedModel);
    setModelInfo(`Selected: ${selectedModel || 'none'}`);
  });

  reloadModelsBtn.addEventListener('click', loadModels);

  sendBtn.addEventListener('click', async () => {
    const message = messageEl.value.trim();
    const model = getSelectedModel();

    if (!message) return;

    if (!model) {
      showError('Select a model before sending a message.');
      return;
    }

    hideStatus();
    addMessage('user', message, `model: ${model}`);
    messageEl.value = '';
    sendBtn.disabled = true;

    try {
      const payload = await postJson('/api/chat', {
        message,
        model,
      });

      const answer = extractAssistantAnswer(payload);
      const responseModel = payload.model || model;

      if (!answer.trim()) {
        throw new Error(`The server returned an empty answer. Payload: ${JSON.stringify(payload, null, 2)}`);
      }

      addMessage('assistant', answer, `model: ${responseModel}`);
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
  loadModels();
}

document.addEventListener('DOMContentLoaded', initChatApp);
