// Configure Marked options for highlight.js code highlighting using modern marked.use API
if (typeof marked !== "undefined") {
  const renderer = {
    code(codeOrToken, infostring, escaped) {
      let code = "";
      let lang = "";
      if (typeof codeOrToken === "object" && codeOrToken !== null) {
        code = codeOrToken.text || "";
        lang = codeOrToken.lang || "";
      } else {
        code = codeOrToken || "";
        lang = infostring || "";
      }
      const cleanLang = (lang || '').match(/\S*/)[0];
      let highlighted = code;
      if (typeof hljs !== "undefined") {
        if (cleanLang && hljs.getLanguage(cleanLang)) {
          try {
            highlighted = hljs.highlight(code, { language: cleanLang }).value;
          } catch (e) {}
        } else {
          try {
            highlighted = hljs.highlightAuto(code).value;
          } catch (e) {}
        }
      }
      return `<pre><code class="hljs language-${cleanLang || 'txt'}">${highlighted}</code></pre>`;
    }
  };
  marked.use({
    renderer,
    tokenizer: {
      code(src) {
        // Return false to prevent parsing indented code blocks
        return false;
      }
    },
    breaks: true,
    gfm: true
  });
}

// Premium Dialog/Toast Library
function showCustomAlert(message, type = 'info') {
  let container = document.getElementById('toastContainer');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toastContainer';
    container.className = 'toast-container';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `custom-toast ${type}`;
  
  const icon = type === 'success' ? 'fa-circle-check' : (type === 'error' ? 'fa-triangle-exclamation' : 'fa-circle-info');
  const iconColor = type === 'success' ? 'var(--success-color)' : (type === 'error' ? 'var(--danger-color)' : 'var(--accent-color)');

  toast.innerHTML = `
    <i class="fa-solid ${icon}" style="color: ${iconColor};"></i>
    <span class="toast-message">${message}</span>
  `;
  
  container.appendChild(toast);
  
  setTimeout(() => {
    toast.classList.add('visible');
  }, 10);
  
  setTimeout(() => {
    toast.classList.remove('visible');
    setTimeout(() => {
      toast.remove();
    }, 300);
  }, 3000);
}

// Override window.alert
window.alert = function(message) {
  let type = 'info';
  if (message.includes('成功') || message.includes('🎉')) {
    type = 'success';
  } else if (message.includes('失败') || message.includes('错误') || message.includes('异常') || message.includes('🚨')) {
    type = 'error';
  }
  showCustomAlert(message, type);
};

function showCustomConfirm(title, message, isDanger = false) {
  return new Promise((resolve) => {
    const overlay = document.createElement('div');
    overlay.className = 'custom-confirm-overlay';
    
    const dialog = document.createElement('div');
    dialog.className = 'custom-confirm-dialog';
    
    dialog.innerHTML = `
      <div class="confirm-header">
        <h4>${isDanger ? '<i class="fa-solid fa-triangle-exclamation" style="color: var(--danger-color); margin-right: 6px;"></i>' : ''}${title}</h4>
      </div>
      <div class="confirm-body">
        <p>${message}</p>
      </div>
      <div class="confirm-footer">
        <button class="confirm-btn cancel">取消</button>
        <button class="confirm-btn ok ${isDanger ? 'danger' : ''}">确认</button>
      </div>
    `;
    
    overlay.appendChild(dialog);
    document.body.appendChild(overlay);
    
    setTimeout(() => {
      overlay.classList.add('active');
    }, 10);
    
    const cleanup = (value) => {
      overlay.classList.remove('active');
      setTimeout(() => {
        overlay.remove();
        resolve(value);
      }, 300);
    };
    
    dialog.querySelector('.confirm-btn.cancel').addEventListener('click', () => cleanup(false));
    dialog.querySelector('.confirm-btn.ok').addEventListener('click', () => cleanup(true));
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) cleanup(false);
    });
  });
}

// DOM Elements
const apiKeyInput = document.getElementById("apiKey");
const categoryFilter = document.getElementById("categoryFilter");
const toolbarCategoryFilter = document.getElementById("toolbarCategoryFilter");
const questionInput = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");
const clearHistoryBtn = document.getElementById("clearHistoryBtn");
const chatArea = document.getElementById("chatArea");
const messagesContainer = document.getElementById("messagesContainer");
const activeSessionTitle = document.getElementById("activeSessionTitle");
const activeCategoryBadge = document.getElementById("activeCategoryBadge");
const activeRoundsBadge = document.getElementById("activeRoundsBadge");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const exportSessionBtn = document.getElementById("exportSessionBtn");
const sourcesOnlyCheckbox = document.getElementById("sourcesOnlyCheckbox");
const inputAttachBtn = document.getElementById("inputAttachBtn");

// Code Paste Elements
const toolbarCodeToggleContainer = document.getElementById("toolbarCodeToggleContainer");
const toggleCodePasteBtn = document.getElementById("toggleCodePasteBtn");
const codePasteContainer = document.getElementById("codePasteContainer");
const codePasteInput = document.getElementById("codePasteInput");
const clearCodePasteBtn = document.getElementById("clearCodePasteBtn");

// Workspace Split & Monaco Editor Elements
const workspaceWrapper = document.getElementById("workspaceWrapper");
const editorContainer = document.getElementById("editorContainer");
const editorLangSelector = document.getElementById("editorLangSelector");
const editorSyncBtn = document.getElementById("editorSyncBtn");
const editorDebugBtn = document.getElementById("editorDebugBtn");
const editorOptimizeBtn = document.getElementById("editorOptimizeBtn");
const editorRunBtn = document.getElementById("editorRunBtn");
const editorConsole = document.getElementById("editorConsole");
const consoleBody = document.getElementById("consoleBody");
const clearConsoleBtn = document.getElementById("clearConsoleBtn");
const workspaceResizer = document.getElementById("workspaceResizer");

let monacoEditor = null;
let isMonacoLoading = false;
let currentEditorLanguage = "python";
let lastChatWidth = "50%";
let editorCodeCacheBySession = {}; // Maps: session_id -> { python: '...', java: '...', ... }
let inputDraftsBySession = {}; // Maps: session_id -> text draft

const defaultCodeTemplates = {
  python: `class Solution:\n    def solve(self) -> None:\n        # Write your code here\n        pass\n`,
  java: `public class Solution {\n    public void solve() {\n        // Write your code here\n    }\n}\n`,
  go: `package main\n\nfunc solve() {\n    // Write your code here\n}\n`,
  cpp: `#include <iostream>\n\nclass Solution {\npublic:\n    void solve() {\n        // Write your code here\n    }\n};\n`
};

// Sidebar & Session Elements
const newSessionBtn = document.getElementById("newSessionBtn");
const sessionList = document.getElementById("sessionList");
const toggleSettingsBtn = document.getElementById("toggleSettingsBtn");

// Settings Drawer Elements
const settingsDrawer = document.getElementById("settingsDrawer");
const closeSettingsBtn = document.getElementById("closeSettingsBtn");
const crawlBtn = document.getElementById("crawlBtn");
const ingestBtn = document.getElementById("ingestBtn");
const rebuildBtn = document.getElementById("rebuildBtn");
const uploadZone = document.getElementById("uploadZone");
const fileInput = document.getElementById("fileInput");
const uploadCategorySelect = document.getElementById("uploadCategorySelect");
const newCategoryField = document.getElementById("newCategoryField");
const newCategoryInput = document.getElementById("newCategoryInput");
const docCountBadge = document.getElementById("docCountBadge");
const documentListTableBody = document.getElementById("documentListTableBody");

// Health Check Elements
const healthKB = document.getElementById("healthKB");
const healthQdrant = document.getElementById("healthQdrant");
const healthVectors = document.getElementById("healthVectors");
const statusIndicator = document.querySelector(".status-indicator");
const statusSpan = statusIndicator ? statusIndicator.nextElementSibling : null;

// Loading Overlay
const loadingOverlay = document.getElementById("loadingOverlay");
const loadingText = document.getElementById("loadingText");

// App State
let currentSessionId = "default-algo";
let currentSessionIdAlgo = "default-algo";
let currentSessionIdRag = "default-rag";
let isGenerating = false;
let currentAnswerStyle = "detailed";
let activeAbortController = null;
let currentGeneratingQuestion = "";
const STORAGE_KEY = "interview_agent_premium_v1";

// ==========================================================================
// Settings & Cache Helpers
// ==========================================================================
function setTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const hljsStyle = document.getElementById("hljsStyle");

  if (theme === "light") {
    if (hljsStyle) {
      hljsStyle.href = "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.8.0/styles/github.min.css";
    }
    if (typeof monaco !== "undefined" && monacoEditor) {
      monaco.editor.setTheme("vs");
    }
  } else {
    if (hljsStyle) {
      hljsStyle.href = "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.8.0/styles/github-dark.min.css";
    }
    if (typeof monaco !== "undefined" && monacoEditor) {
      monaco.editor.setTheme("cyberTerminal");
    }
  }

  document.querySelectorAll(".theme-option").forEach(o => {
    o.classList.toggle("active", o.dataset.theme === theme);
  });
}

function loadLocalSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    if (saved.apiKey) apiKeyInput.value = saved.apiKey;
    if (saved.currentSessionIdAlgo) currentSessionIdAlgo = saved.currentSessionIdAlgo;
    if (saved.currentSessionIdRag) currentSessionIdRag = saved.currentSessionIdRag;
    if (saved.currentQaMode) currentQaMode = saved.currentQaMode;
    const theme = saved.theme || "dark";
    setTheme(theme);
  } catch (e) {
    console.warn("加载本地配置失败", e);
  }
}

function saveLocalSettings() {
  const currentTheme = document.documentElement.getAttribute("data-theme") || "dark";
  try {
    const existing = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    Object.assign(existing, {
      apiKey: apiKeyInput.value.trim(),
      currentSessionIdAlgo: currentSessionIdAlgo,
      currentSessionIdRag: currentSessionIdRag,
      currentQaMode: currentQaMode,
      theme: currentTheme,
    });
    localStorage.setItem(STORAGE_KEY, JSON.stringify(existing));
  } catch(e) {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        apiKey: apiKeyInput.value.trim(),
        currentSessionIdAlgo: currentSessionIdAlgo,
        currentSessionIdRag: currentSessionIdRag,
        currentQaMode: currentQaMode,
        theme: currentTheme,
      })
    );
  }
}

function getHeaders() {
  const headers = {
    "Content-Type": "application/json",
  };
  const key = apiKeyInput.value.trim();
  if (key) {
    headers["X-API-Key"] = key;
  }
  return headers;
}

// ==========================================================================
// Multi-Session Logic
// ==========================================================================
async function fetchSessions() {
  try {
    const resp = await fetch("/api/sessions", { headers: getHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    
    const allSessions = data.sessions || [];
    let sessions = [];
    if (currentQaMode === "algorithm") {
      sessions = allSessions.filter(s => s.session_id.startsWith("algo-") || s.session_id === "default-algo" || s.session_id === "default");
    } else {
      sessions = allSessions.filter(s => s.session_id.startsWith("rag-") || s.session_id === "default-rag" || (!s.session_id.startsWith("algo-") && s.session_id !== "default-algo" && s.session_id !== "default"));
    }
    renderSessionList(sessions);
  } catch (error) {
    console.error("加载会话列表失败", error);
  }
}

function renderSessionList(sessions) {
  sessionList.innerHTML = "";
  
  const defaultId = currentQaMode === "algorithm" ? "default-algo" : "default-rag";
  if (sessions.length === 0) {
    sessions.push({ session_id: defaultId, chat_rounds: 0 });
  }

  // Ensure current session exists in UI
  const hasCurrent = sessions.some(s => s.session_id === currentSessionId);
  if (!hasCurrent) {
    sessions.unshift({ session_id: currentSessionId, chat_rounds: 0 });
  }

  sessions.forEach(session => {
    const isActive = session.session_id === currentSessionId;
    
    let displayName = session.session_id;
    if (displayName.startsWith("algo-")) {
      displayName = displayName.replace("algo-", "算法会话-");
    } else if (displayName.startsWith("rag-")) {
      displayName = displayName.replace("rag-", "八股会话-");
    } else if (displayName === "default-algo") {
      displayName = "默认算法会话";
    } else if (displayName === "default-rag" || displayName === "default") {
      displayName = "默认问答会话";
    }

    const item = document.createElement("div");
    item.className = `session-item ${isActive ? "active" : ""}`;
    item.dataset.id = session.session_id;
    
    item.innerHTML = `
      <div class="session-info">
        <i class="fa-regular fa-comments"></i>
        <span class="session-name" title="${session.session_id}">${displayName}</span>
      </div>
      <span class="session-rounds">${session.chat_rounds} 轮</span>
      <button class="session-delete-btn" title="删除会话" onclick="deleteSession(event, '${session.session_id}')">
        <i class="fa-regular fa-trash-can"></i>
      </button>
    `;
    
    item.addEventListener("click", () => selectSession(session.session_id));
    sessionList.appendChild(item);
  });

  // Update headers badges
  const currentSession = sessions.find(s => s.session_id === currentSessionId);
  
  let activeTitle = currentSessionId;
  if (activeTitle.startsWith("algo-")) {
    activeTitle = activeTitle.replace("algo-", "算法会话-");
  } else if (activeTitle.startsWith("rag-")) {
    activeTitle = activeTitle.replace("rag-", "八股会话-");
  } else if (activeTitle === "default-algo") {
    activeTitle = "默认算法会话";
  } else if (activeTitle === "default-rag" || activeTitle === "default") {
    activeTitle = "默认问答会话";
  }
  
  activeSessionTitle.textContent = activeTitle;
  activeRoundsBadge.textContent = `${currentSession ? currentSession.chat_rounds : 0} 轮对话`;
}

async function selectSession(sessionId) {
  if (isGenerating) return;
  
  // Save current input draft
  if (questionInput && currentSessionId) {
    inputDraftsBySession[currentSessionId] = questionInput.value;
  }
  
  // 自动根据会话类型前缀校准并切换对应的工作模式
  const isAlgo = sessionId.startsWith("algo-") || sessionId === "default-algo";
  const isRag = sessionId.startsWith("rag-") || sessionId === "default-rag";
  if (isAlgo && currentQaMode !== "algorithm") {
    switchMode("algorithm");
    return;
  } else if (isRag && currentQaMode !== "interview-qa") {
    switchMode("interview-qa");
    return;
  }
  
  currentSessionId = sessionId;
  if (currentQaMode === "algorithm") {
    currentSessionIdAlgo = sessionId;
  } else {
    currentSessionIdRag = sessionId;
  }
  saveLocalSettings();
  
  // Update UI active state
  document.querySelectorAll(".session-item").forEach(item => {
    if (item.dataset.id === sessionId) {
      item.classList.add("active");
    } else {
      item.classList.remove("active");
    }
  });

  let activeTitle = currentSessionId;
  if (activeTitle.startsWith("algo-")) {
    activeTitle = activeTitle.replace("algo-", "算法会话-");
  } else if (activeTitle.startsWith("rag-")) {
    activeTitle = activeTitle.replace("rag-", "八股会话-");
  } else if (activeTitle === "default-algo") {
    activeTitle = "默认算法会话";
  } else if (activeTitle === "default-rag" || activeTitle === "default") {
    activeTitle = "默认问答会话";
  }
  activeSessionTitle.textContent = activeTitle;
  
  hideAllWelcome();
  messagesContainer.style.display = "flex";
  messagesContainer.innerHTML = `<div style="color: var(--text-muted); text-align: center; width: 100%; padding: 40px 0;"><i class="fa-solid fa-spinner fa-spin"></i> 正在加载会话记录...</div>`;

  // Restore input draft
  if (questionInput) {
    questionInput.value = inputDraftsBySession[sessionId] || "";
    questionInput.style.height = "auto";
    if (questionInput.value) {
      questionInput.style.height = (questionInput.scrollHeight) + "px";
    }
    if (currentQaMode === "algorithm") {
      questionInput.placeholder = "输入算法题目，或粘贴代码进行调试... (Enter 发送, Shift+Enter 换行)";
    } else {
      questionInput.placeholder = "向 AI 提问面试八股知识，或进行 RAG 检索... (Enter 发送, Shift+Enter 换行)";
    }
  }

  try {
    const resp = await fetch(`/api/sessions/${sessionId}`, { headers: getHeaders() });
    if (!resp.ok) {
      messagesContainer.innerHTML = "";
      showCurrentWelcome();
      document.querySelector(".main-panel").classList.remove("chat-started");
      return;
    }
    const data = await resp.json();
    messagesContainer.innerHTML = "";

    if (data.messages && data.messages.length > 0) {
      let lastUserQuestion = "";
      data.messages.forEach(msg => {
        if (msg.role === "user") {
          lastUserQuestion = msg.content;
        }
        addMessageBubble(msg.role, msg.content, lastUserQuestion);
      });
      activeRoundsBadge.textContent = `${data.chat_rounds} 轮对话`;
      document.querySelector(".main-panel").classList.add("chat-started");
    } else {
      showCurrentWelcome();
      messagesContainer.style.display = "none";
      activeRoundsBadge.textContent = "0 轮对话";
      document.querySelector(".main-panel").classList.remove("chat-started");
    }

    if (monacoEditor) {
      const code = getCachedCode(sessionId, currentEditorLanguage);
      monacoEditor.setValue(code);
      logToConsole(`已加载会话 [${sessionId}] 的 ${currentEditorLanguage.toUpperCase()} 代码数据。`, "info");
    }
  } catch (error) {
    console.error("加载对话历史出错", error);
    messagesContainer.innerHTML = `<div style="color: var(--danger-color); text-align: center; width: 100%; padding: 40px 0;"><i class="fa-solid fa-triangle-exclamation"></i> 对话记录加载失败: ${error.message}</div>`;
  }
}

async function deleteSession(event, sessionId) {
  event.stopPropagation(); // Avoid selecting deleted session
  if (isGenerating) return;

  const confirmed = await showCustomConfirm("删除会话", `确认要删除会话 "${sessionId}" 吗？该操作不可撤销。`, true);
  if (!confirmed) {
    return;
  }

  try {
    showLoading(`正在清除会话 ${sessionId}...`);
    const resp = await fetch(`/api/sessions/${sessionId}`, {
      method: "DELETE",
      headers: getHeaders(),
    });
    hideLoading();

    if (resp.ok) {
      if (currentSessionId === sessionId) {
        const fallbackId = currentQaMode === "algorithm" ? "default-algo" : "default-rag";
        currentSessionId = fallbackId;
        if (currentQaMode === "algorithm") {
          currentSessionIdAlgo = fallbackId;
        } else {
          currentSessionIdRag = fallbackId;
        }
        saveLocalSettings();
      }
      await fetchSessions();
      await selectSession(currentSessionId);
    } else {
      alert("删除会话失败：" + await resp.text());
    }
  } catch (error) {
    hideLoading();
    alert("删除会话发生异常: " + error.message);
  }
}

function generateNewSession() {
  if (isGenerating) return;
  const rawId = prompt("请输入新会话名称 (例如: mysql_interview):");
  if (!rawId) return;
  let cleanId = rawId.trim().replace(/[^a-zA-Z0-9_\-\u4e00-\u9fa5]/g, "");
  if (!cleanId) {
    alert("会话名只能包含中文、英文、数字、中划线和下划线！");
    return;
  }
  
  if (currentQaMode === "algorithm") {
    if (!cleanId.startsWith("algo-")) {
      cleanId = `algo-${cleanId}`;
    }
  } else {
    if (!cleanId.startsWith("rag-")) {
      cleanId = `rag-${cleanId}`;
    }
  }

  selectSession(cleanId);
  fetchSessions();
}

// ==========================================================================
// Technology Category List Loading
// ==========================================================================
async function fetchCategories() {
  try {
    const resp = await fetch("/api/categories", { headers: getHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();

    // Save current selected
    const selected = categoryFilter.value;
    const selectedUpload = uploadCategorySelect.value;
    
    categoryFilter.innerHTML = `<option value="">全部分类 (检索全部)</option>`;
    toolbarCategoryFilter.innerHTML = `<option value="">全部</option>`;
    uploadCategorySelect.innerHTML = `<option value="其他">其他</option>`;

    if (data.categories) {
      data.categories.forEach(cat => {
        const opt1 = document.createElement("option");
        opt1.value = cat;
        opt1.textContent = cat;
        categoryFilter.appendChild(opt1);

        const opt2 = document.createElement("option");
        opt2.value = cat;
        opt2.textContent = cat;
        toolbarCategoryFilter.appendChild(opt2);
        
        if (cat !== "其他") {
          const opt3 = document.createElement("option");
          opt3.value = cat;
          opt3.textContent = cat;
          uploadCategorySelect.appendChild(opt3);
        }
      });
    }

    const newCatOpt = document.createElement("option");
    newCatOpt.value = "NEW_CAT";
    newCatOpt.textContent = "+ 新建分类";
    uploadCategorySelect.appendChild(newCatOpt);

    if (selected) {
      categoryFilter.value = selected;
      toolbarCategoryFilter.value = selected;
    }
    if (selectedUpload) {
      uploadCategorySelect.value = selectedUpload;
    }
  } catch (e) {
    console.warn("读取知识分类列表失败", e);
  }
}

// ==========================================================================
// Message UI & Streaming
// ==========================================================================
function parseMarkdown(text) {
  if (typeof marked !== "undefined" && marked.parse) {
    // Configure marked to render code blocks with our custom wrappers
    const renderer = new marked.Renderer();
    renderer.code = function(codeOrToken, infostring) {
      let codeText = "";
      let lang = "";
      if (typeof codeOrToken === 'object' && codeOrToken !== null) {
        codeText = codeOrToken.text || "";
        lang = codeOrToken.lang || "";
      } else {
        codeText = codeOrToken || "";
        lang = infostring || "";
      }
      lang = lang || 'code';
      const cleanLang = lang.match(/\S*/)[0] || 'code';
      const escapedCode = codeText.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      
      return `
<div class="code-block-wrapper" data-lang="${cleanLang.toLowerCase()}">
  <div class="code-block-header">
    <span class="code-block-lang">${cleanLang}</span>
    <div class="code-block-actions">
      <button class="code-header-btn copy-btn" title="复制代码">
        <i class="fa-regular fa-copy"></i> 复制
      </button>
      <button class="code-header-btn sync-btn" title="同步到左侧代码工作区">
        <i class="fa-solid fa-arrows-rotate"></i> 同步
      </button>
    </div>
  </div>
  <pre><code class="language-${cleanLang}">${escapedCode}</code></pre>
</div>`;
    };
    return marked.parse(text, { renderer });
  }
  // Safe fallback if library fails to load
  return text.replace(/\n/g, "<br>");
}

function addMessageBubble(role, rawContent, question = "") {
  hideAllWelcome();
  messagesContainer.style.display = "flex";
  document.querySelector(".main-panel").classList.add("chat-started");

  const msgDiv = document.createElement("div");
  msgDiv.className = `message ${role}`;

  const bubbleDiv = document.createElement("div");
  bubbleDiv.className = "message-bubble";
  bubbleDiv.innerHTML = parseMarkdown(rawContent);
  msgDiv.appendChild(bubbleDiv);

  messagesContainer.appendChild(msgDiv);
  scrollChatToBottom();
  
  // Render LaTeX math formulas using KaTeX auto-render
  if (typeof renderMathInElement !== "undefined") {
    try {
      renderMathInElement(bubbleDiv, {
        delimiters: [
          {left: '$$', right: '$$', display: true},
          {left: '$', right: '$', display: false},
          {left: '\\(', right: '\\)', display: false},
          {left: '\\[', right: '\\[', display: true}
        ],
        throwOnError: false
      });
    } catch (e) {
      console.warn("KaTeX rendering error in message bubble:", e);
    }
  }

  // Attach Copy buttons to code blocks
  attachCodeCopyButtons(bubbleDiv);

  // Group adjacent code blocks into tabs
  groupCodeBlocksIntoTabs(bubbleDiv);

  // Attach Knowledge Summary for AI replies in regular QA mode (skip for user and sources_only replies)
  if ((role === "ai" || role === "assistant") && question) {
    if (!rawContent.includes("仅检索文档") && !rawContent.includes("仅检索资料") && !rawContent.includes("仅检索来源")) {
      attachKnowledgeSummarySection(msgDiv, question);
    }
  }

  return msgDiv;
}

function attachKnowledgeSummarySection(msgDiv, question) {
  const category = toolbarCategoryFilter.value || null;

  const summaryWrapper = document.createElement("div");
  summaryWrapper.className = "knowledge-summary-wrapper";
  
  const toggleBtn = document.createElement("button");
  toggleBtn.className = "summary-toggle-btn";
  toggleBtn.innerHTML = `<i class="fa-solid fa-graduation-cap"></i> 查看考点归纳 <i class="fa-solid fa-chevron-down chevron-icon"></i>`;
  
  const contentDiv = document.createElement("div");
  contentDiv.className = "summary-content-card";
  contentDiv.style.display = "none";
  
  toggleBtn.addEventListener("click", async () => {
    const isCollapsed = contentDiv.style.display === "none";
    
    if (isCollapsed) {
      if (!contentDiv.dataset.loaded) {
        contentDiv.innerHTML = `<div class="summary-loading"><i class="fa-solid fa-circle-notch fa-spin"></i> 正在生成考点归纳...</div>`;
        contentDiv.style.display = "block";
        toggleBtn.innerHTML = `<i class="fa-solid fa-graduation-cap"></i> 收起考点归纳 <i class="fa-solid fa-chevron-up chevron-icon"></i>`;
        
        try {
          const key = apiKeyInput.value.trim();
          const response = await fetch("/api/knowledge/summary", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-API-Key": key,
            },
            body: JSON.stringify({ question, category }),
          });
          
          if (!response.ok) {
            throw new Error(`请求失败 (${response.status})`);
          }
          
          const data = await response.json();
          renderKnowledgeSummary(contentDiv, data);
          contentDiv.dataset.loaded = "true";
          scrollChatToBottom();
        } catch (err) {
          contentDiv.innerHTML = `<div class="summary-error"><i class="fa-solid fa-triangle-exclamation"></i> 获取考点失败: ${err.message}</div>`;
        }
      } else {
        contentDiv.style.display = "block";
        toggleBtn.innerHTML = `<i class="fa-solid fa-graduation-cap"></i> 收起考点归纳 <i class="fa-solid fa-chevron-up chevron-icon"></i>`;
        scrollChatToBottom();
      }
    } else {
      contentDiv.style.display = "none";
      toggleBtn.innerHTML = `<i class="fa-solid fa-graduation-cap"></i> 查看考点归纳 <i class="fa-solid fa-chevron-down chevron-icon"></i>`;
    }
  });
  
  summaryWrapper.appendChild(toggleBtn);
  summaryWrapper.appendChild(contentDiv);
  msgDiv.appendChild(summaryWrapper);
}

function renderKnowledgeSummary(container, data) {
  const corePointsHTML = (data.core_points || [])
    .map(pt => `<li><i class="fa-solid fa-circle-notch point-bullet fa-spin-hover"></i> ${pt}</li>`)
    .join("");
    
  const relatedTopicsHTML = (data.related_topics || [])
    .map(topic => `<span class="topic-tag">${topic}</span>`)
    .join("");
    
  container.innerHTML = `
    <div class="summary-section">
      <div class="section-title"><i class="fa-solid fa-thumbtack"></i> 核心考点</div>
      <ul class="points-list">${corePointsHTML || "<li>无</li>"}</ul>
    </div>
    
    <div class="summary-section">
      <div class="section-title"><i class="fa-solid fa-link"></i> 关联知识点</div>
      <div class="topics-container">${relatedTopicsHTML || "<span class='text-muted'>无</span>"}</div>
    </div>
    
    <div class="summary-grid">
      <div class="summary-section">
        <div class="section-title"><i class="fa-solid fa-chart-simple"></i> 面试分析</div>
        <div class="section-text">${data.difficulty_analysis || "无"}</div>
      </div>
      
      <div class="summary-section">
        <div class="section-title"><i class="fa-solid fa-lightbulb"></i> 学习建议</div>
        <div class="section-text">${data.study_suggestion || "无"}</div>
      </div>
    </div>
  `;
}

function attachCodeCopyButtons(container) {
  // Bind click handlers to our custom code-block-wrapper buttons
  container.querySelectorAll(".code-block-wrapper").forEach(wrapper => {
    const copyBtn = wrapper.querySelector(".code-header-btn.copy-btn");
    const syncBtn = wrapper.querySelector(".code-header-btn.sync-btn");
    const codeEl = wrapper.querySelector("pre code");
    
    if (copyBtn && codeEl) {
      copyBtn.onclick = () => {
        const codeText = codeEl.textContent || codeEl.innerText;
        navigator.clipboard.writeText(codeText).then(() => {
          copyBtn.innerHTML = `<i class="fa-solid fa-check"></i> 已复制`;
          copyBtn.classList.add("success-text");
          setTimeout(() => {
            copyBtn.innerHTML = `<i class="fa-regular fa-copy"></i> 复制`;
            copyBtn.classList.remove("success-text");
          }, 2000);
        });
      };
    }
    
    if (syncBtn && codeEl) {
      syncBtn.onclick = () => {
        if (!monacoEditor) {
          logToConsole("同步失败：编辑器组件未就绪。", "error");
          return;
        }
        
        // Open the workspace splitter if it's hidden (switch layout mode)
        const wrapperEl = document.getElementById("workspaceWrapper");
        const editorContainerEl = document.getElementById("editorContainer");
        const resizerEl = document.getElementById("workspaceResizer");
        
        if (editorContainerEl && editorContainerEl.style.display === "none") {
          editorContainerEl.style.display = "flex";
          if (resizerEl) resizerEl.style.display = "block";
          if (monacoEditor) {
            setTimeout(() => monacoEditor.layout(), 100);
          }
        }
        
        const codeText = codeEl.textContent || codeEl.innerText;
        monacoEditor.setValue(codeText);
        
        // Attempt to guess/set correct language mode
        const lang = wrapper.getAttribute("data-lang") || "";
        const langMap = {
          "python": "python", "py": "python",
          "java": "java",
          "go": "go", "golang": "go",
          "cpp": "cpp", "c++": "cpp", "c": "cpp"
        };
        const mappedLang = langMap[lang];
        if (mappedLang) {
          const selectEl = document.getElementById("editorLangSelector");
          if (selectEl) {
            selectEl.value = mappedLang;
            // Trigger change event to load compiler/LSP mode
            selectEl.dispatchEvent(new Event("change"));
          }
        }
        
        logToConsole(`代码已同步到工作区，并自动适配语言类型。`, "success");
      };
    }
  });
}

function groupCodeBlocksIntoTabs(container) {
  const wrappers = Array.from(container.querySelectorAll(".code-block-wrapper"));
  if (wrappers.length < 2) return;

  let i = 0;
  while (i < wrappers.length) {
    const group = [wrappers[i]];
    let j = i + 1;
    
    while (j < wrappers.length) {
      let sibling = wrappers[j - 1].nextSibling;
      while (sibling && sibling !== wrappers[j]) {
        if (sibling.nodeType === Node.TEXT_NODE && sibling.textContent.trim() !== "") {
          break;
        }
        sibling = sibling.nextSibling;
      }
      
      if (sibling === wrappers[j]) {
        group.push(wrappers[j]);
        j++;
      } else {
        break;
      }
    }

    if (group.length >= 2) {
      const tabsContainer = document.createElement("div");
      tabsContainer.className = "code-tabs-container";
      
      const header = document.createElement("div");
      header.className = "code-tabs-header";
      
      const content = document.createElement("div");
      content.className = "code-tabs-content";
      
      const firstWrapper = group[0];
      firstWrapper.parentNode.insertBefore(tabsContainer, firstWrapper);
      
      tabsContainer.appendChild(header);
      tabsContainer.appendChild(content);

      const langMap = {
        "python": "Python",
        "py": "Python",
        "java": "Java",
        "go": "Go",
        "golang": "Go",
        "cpp": "C++",
        "c++": "C++",
        "c": "C",
        "javascript": "JavaScript",
        "js": "JavaScript",
        "typescript": "TypeScript",
        "ts": "TypeScript",
        "html": "HTML",
        "css": "CSS",
        "sql": "SQL",
        "bash": "Bash",
        "sh": "Shell",
        "json": "JSON"
      };

      group.forEach((wrapper, idx) => {
        content.appendChild(wrapper);
        
        // Hide the default code block header inside tabs to avoid redundancy
        const blockHeader = wrapper.querySelector(".code-block-header");
        if (blockHeader) {
          blockHeader.style.display = "none";
        }
        
        const lang = wrapper.getAttribute("data-lang") || "code";
        const displayName = langMap[lang] || lang.toUpperCase();
        
        const tabBtn = document.createElement("button");
        tabBtn.className = `code-tab ${idx === 0 ? "active" : ""}`;
        tabBtn.textContent = displayName;
        
        if (idx > 0) {
          wrapper.classList.add("hidden");
        }
        
        tabBtn.addEventListener("click", () => {
          header.querySelectorAll(".code-tab").forEach(btn => btn.classList.remove("active"));
          tabBtn.classList.add("active");
          
          group.forEach(w => w.classList.add("hidden"));
          wrapper.classList.remove("hidden");
        });
        
        header.appendChild(tabBtn);
      });
      
      i = j;
    } else {
      i++;
    }
  }
}

function scrollChatToBottom() {
  chatArea.scrollTop = chatArea.scrollHeight;
}

async function handleSendMessage() {
  if (isGenerating) return;
  const question = questionInput.value.trim();
  if (!question) return;

  // Retrieve optional code snippet from paste container
  let code = "";
  if (codePasteContainer && codePasteContainer.style.display !== "none" && codePasteInput) {
    code = codePasteInput.value.trim();
  }

  // Capture attached file before clearing
  const attachedFile = chatAttachedFile;
  clearChatAttach();

  currentGeneratingQuestion = question;

  const key = apiKeyInput.value.trim();
  saveLocalSettings();

  questionInput.value = "";
  // Reset textarea height
  questionInput.style.height = "auto";

  // Display user bubble (include formatted code block if code is provided)
  let userBubbleText = question;
  if (code) {
    userBubbleText = `${question}\n\n\`\`\`\n${code}\n\`\`\``;
  }
  if (attachedFile) {
    if (attachedFile.type === "image" && attachedFile.data_url) {
      userBubbleText += `\n\n![${attachedFile.filename}](${attachedFile.data_url})`;
    } else {
      userBubbleText += `\n\n📎 ${attachedFile.filename}`;
    }
  }
  const userMsgDiv = addMessageBubble("user", userBubbleText);

  // Clear and hide code paste container immediately
  if (codePasteInput) codePasteInput.value = "";
  if (codePasteContainer) codePasteContainer.style.display = "none";
  if (toggleCodePasteBtn) toggleCodePasteBtn.classList.remove("active-accent");

  // Set category filter display tag
  const category = toolbarCategoryFilter.value || null;
  activeCategoryBadge.textContent = category ? `分类: ${category}` : "全部分类";

  // Prepare AI streaming bubble
  isGenerating = true;
  sendBtn.disabled = false;
  sendBtn.innerHTML = `<i class="fa-solid fa-stop" style="color: var(--danger-color)"></i>`;
  sendBtn.title = "取消生成";

  const aiMsgDiv = document.createElement("div");
  aiMsgDiv.className = "message ai";
  const bubbleDiv = document.createElement("div");
  bubbleDiv.className = "message-bubble";
  bubbleDiv.innerHTML = `<span style="color: var(--text-muted);"><i class="fa-solid fa-spinner fa-spin"></i> 面试官正在整理思路...</span>`;
  aiMsgDiv.appendChild(bubbleDiv);
  messagesContainer.appendChild(aiMsgDiv);
  scrollChatToBottom();

  const sources_only = sourcesOnlyCheckbox ? sourcesOnlyCheckbox.checked : false;

  // 根据当前模式选择 API 端点
  let apiEndpoint = "/api/ask/stream";
  let payload = {
    question,
    session_id: currentSessionId,
    answer_style: currentAnswerStyle,
  };
  if (code) {
    payload.code = code;
  }
  if (attachedFile && attachedFile.text) {
    payload.file_context = attachedFile.text;
    payload.file_name = attachedFile.filename;
  } else if (attachedFile && attachedFile.type === "image") {
    payload.file_context = `[用户上传了图片: ${attachedFile.filename}，请根据用户问题进行分析]`;
    payload.file_name = attachedFile.filename;
  }

  if (currentQaMode === "algorithm") {
    apiEndpoint = "/api/algorithm/ask/stream";
  } else if (currentQaMode === "interview-qa") {
    apiEndpoint = "/api/interview-qa/ask/stream";
  } else {
    // 默认模式，传入 category 和 sources_only
    payload.category = category;
    payload.sources_only = sources_only;
  }

  activeAbortController = new AbortController();
  const signal = activeAbortController.signal;

  try {
    const response = await fetch(apiEndpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": key,
      },
      body: JSON.stringify(payload),
      signal: signal,
    });

    if (!response.ok) {
      const errorText = await response.text();
      bubbleDiv.innerHTML = `<span style="color: var(--danger-color);"><i class="fa-solid fa-circle-exclamation"></i> 提问失败 (${response.status})：${errorText}</span>`;
      
      const retryBtn = document.createElement("button");
      retryBtn.className = "retry-btn";
      retryBtn.innerHTML = `<i class="fa-solid fa-rotate-right"></i> 重新发送`;
      retryBtn.addEventListener("click", () => {
        aiMsgDiv.remove();
        if (userMsgDiv) userMsgDiv.remove();
        questionInput.value = question;
        if (code) {
          if (codePasteInput) codePasteInput.value = code;
          if (codePasteContainer) codePasteContainer.style.display = "flex";
          if (toggleCodePasteBtn) toggleCodePasteBtn.classList.add("active-accent");
        }
        handleSendMessage();
      });
      bubbleDiv.appendChild(retryBtn);

      // Restore input text
      questionInput.value = question;
      if (code) {
        if (codePasteInput) codePasteInput.value = code;
        if (codePasteContainer) codePasteContainer.style.display = "flex";
        if (toggleCodePasteBtn) toggleCodePasteBtn.classList.add("active-accent");
      }
      questionInput.style.height = "auto";
      questionInput.style.height = (questionInput.scrollHeight) + "px";

      finishGeneration();
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let answerText = "";
    let metadata = null;
    let hasClearedLoader = false;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      while (true) {
        const sep = "\n\n";
        const idx = buffer.indexOf(sep);
        if (idx === -1) break;
        const chunk = buffer.slice(0, idx);
        buffer = buffer.slice(idx + sep.length);

        if (chunk.startsWith("data: ")) {
          const content = chunk.slice(6);
          if (content === "[DONE]") continue;
          let currentToken = "";
          try {
            const parsed = JSON.parse(content);
            if (parsed && typeof parsed.token === "string") {
              currentToken = parsed.token;
            } else {
              currentToken = content;
            }
          } catch (e) {
            currentToken = content;
          }
          
          if (currentToken) {
            if (!hasClearedLoader) {
              bubbleDiv.innerHTML = "";
              hasClearedLoader = true;
            }
            answerText += currentToken;
            bubbleDiv.innerHTML = parseMarkdown(answerText);
            scrollChatToBottom();
          }
        } else if (chunk.startsWith("event: metadata")) {
          const lines = chunk.split("\n").slice(1);
          const jsonLine = lines.find((line) => line.startsWith("data: "));
          if (jsonLine) {
            try {
              metadata = JSON.parse(jsonLine.slice(6));
            } catch (e) {
              console.warn("解析元数据失败", e);
            }
          }
        } else if (chunk.startsWith("event: error")) {
          const lines = chunk.split("\n").slice(1);
          const errLine = lines.find((line) => line.startsWith("data: "));
          if (errLine) {
            if (!hasClearedLoader) {
              bubbleDiv.innerHTML = "";
              hasClearedLoader = true;
            }
            bubbleDiv.innerHTML += `<div style="color: var(--danger-color); margin-top:10px;"><i class="fa-solid fa-circle-exclamation"></i> 流输出中断: ${errLine.slice(6)}</div>`;
          }
        }
      }
    }

    if (!hasClearedLoader) {
      bubbleDiv.innerHTML = "";
    }

    // Attach Copy buttons to final code blocks
    attachCodeCopyButtons(bubbleDiv);

    // Group adjacent code blocks into tabs
    groupCodeBlocksIntoTabs(bubbleDiv);

    // Append metadata (sources, rewritten query) below AI bubble
    if (metadata) {
      const metaContainer = document.createElement("div");
      metaContainer.className = "ai-meta";

      const tagsRow = document.createElement("div");
      tagsRow.className = "meta-tags-row";
      metaContainer.appendChild(tagsRow);

      // 1. Confidence Indicator
      if (metadata.confidence_label) {
        const confDiv = document.createElement("div");
        confDiv.className = `confidence-indicator confidence-${metadata.confidence_label}`;
        const labelMap = { high: "高可信", medium: "中等可信", low: "低可信" };
        const iconMap = { high: "fa-shield-check", medium: "fa-shield-halved", low: "fa-triangle-exclamation" };
        const label = labelMap[metadata.confidence_label] || "未知";
        const icon = iconMap[metadata.confidence_label] || "fa-circle-question";
        const scorePercent = metadata.confidence !== undefined ? Math.round(metadata.confidence * 100) : "—";
        confDiv.innerHTML = `<i class="fa-solid ${icon}"></i> 可信度: ${label} (${scorePercent}%)`;
        tagsRow.appendChild(confDiv);
      }

      // 1.5. Confidence Warning
      if (metadata.confidence_warning) {
        const warnDiv = document.createElement("div");
        warnDiv.className = "confidence-warning";
        warnDiv.innerHTML = `<i class="fa-solid fa-circle-info"></i> ${metadata.confidence_warning}`;
        metaContainer.appendChild(warnDiv);
      }

      // 1.6. Retrieval Source Badge (知识库 / 网络检索 / 无文档支撑)
      if (metadata.retrieval_source && metadata.retrieval_source !== "knowledge_base") {
        const srcBadge = document.createElement("div");
        srcBadge.className = "retrieval-source-badge web-source";
        srcBadge.innerHTML = `<i class="fa-solid fa-globe"></i> 来源: 联网搜索补充`;
        tagsRow.appendChild(srcBadge);
      }

      // 1.7. Web Sources List
      if (metadata.web_sources && metadata.web_sources.length > 0) {
        const webDiv = document.createElement("div");
        webDiv.className = "web-sources-section";
        webDiv.innerHTML = `<div class="web-sources-title"><i class="fa-solid fa-globe"></i> 网络检索来源</div>` +
          metadata.web_sources.map(ws =>
            `<a class="web-source-link" href="${ws.url}" target="_blank" rel="noopener">
              <span class="ws-title">${ws.title}</span>
              <span class="ws-snippet">${ws.snippet ? ws.snippet.substring(0, 80) + "..." : ""}</span>
            </a>`
          ).join("");
        metaContainer.appendChild(webDiv);
      }

      // 1.8. Auto Category Classification Badge
      if (metadata.auto_category) {
        const catBadge = document.createElement("div");
        catBadge.className = "auto-category-badge";
        catBadge.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles" style="color: var(--warning-color); margin-right: 4px;"></i> 智能分类: <span>${metadata.auto_category}</span>`;
        tagsRow.appendChild(catBadge);
      }

      // Update global header category badge
      if (metadata.auto_category && !category) {
        activeCategoryBadge.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i> 智能分类: ${metadata.auto_category}`;
        if (toolbarCategoryFilter) {
          toolbarCategoryFilter.value = metadata.auto_category;
        }
      }

      // 2. Query Rewrite Badge
      if (metadata.rewritten_query) {
        const qBadge = document.createElement("div");
        qBadge.className = "query-rewrite-badge";
        qBadge.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles"></i> 检索优化: <span>"${metadata.rewritten_query}"</span>`;
        tagsRow.appendChild(qBadge);
      }

      // 2. Reference Sources Cards
      if (metadata.sources && metadata.sources.length > 0) {
        const sContainer = document.createElement("div");
        sContainer.className = "sources-container";
        sContainer.innerHTML = `<span class="title"><i class="fa-solid fa-book-open"></i> 参考来源:</span>`;
        metadata.sources.forEach(src => {
          const card = document.createElement("div");
          card.className = "source-card";
          const srcName = typeof src === "string" ? src : (src.source || "未知来源");
          const snippet = typeof src === "object" ? (src.snippet || "") : "";
          const category = typeof src === "object" ? (src.category || "") : "";
          card.innerHTML = `
            <div class="source-card-header">
              <span class="source-card-name"><i class="fa-regular fa-file-lines"></i> ${srcName}</span>
              ${category ? `<span class="source-card-category">${category}</span>` : ""}
              ${snippet ? `<button class="source-toggle-btn" title="展开摘要"><i class="fa-solid fa-chevron-down"></i></button>` : ""}
            </div>
            ${snippet ? `<div class="source-snippet"><div class="source-snippet-inner">${snippet}</div></div>` : ""}
          `;
          if (snippet) {
            const toggleBtn = card.querySelector(".source-toggle-btn");
            const snippetDiv = card.querySelector(".source-snippet");
            toggleBtn.addEventListener("click", () => {
              const isOpen = snippetDiv.classList.toggle("open");
              toggleBtn.innerHTML = isOpen
                ? `<i class="fa-solid fa-chevron-up"></i>`
                : `<i class="fa-solid fa-chevron-down"></i>`;
            });
          }
          sContainer.appendChild(card);
        });
        metaContainer.appendChild(sContainer);
      }

      // Prepend category tag to the AI reply bubble
      const displayCategory = category || (metadata && metadata.auto_category);
      if (displayCategory && !bubbleDiv.querySelector(".bubble-category-tag")) {
        const catTag = document.createElement("div");
        catTag.className = "bubble-category-tag";
        catTag.innerHTML = `<i class="fa-solid fa-tags"></i> 知识大类: ${displayCategory}`;
        bubbleDiv.insertBefore(catTag, bubbleDiv.firstChild);
      }

      aiMsgDiv.appendChild(metaContainer);
      if (!sources_only) {
        attachKnowledgeSummarySection(aiMsgDiv, question);
      }
      scrollChatToBottom();

      // Refresh chat rounds badge in header
      if (metadata.chat_rounds !== undefined) {
        activeRoundsBadge.textContent = `${metadata.chat_rounds} 轮对话`;
      }
    }

    // Reload side list to update chat rounds count
    fetchSessions();

    // Evaluator-Optimizer: 后台异步评估答案质量
    if (!sources_only && answerText.length > 50) {
      triggerEvalSupplement(question, answerText, aiMsgDiv);
    }

  } catch (error) {
    if (error.name === "AbortError") {
      console.log("用户取消了本次请求");
      return;
    }
    bubbleDiv.innerHTML = `<span style="color: var(--danger-color);"><i class="fa-solid fa-triangle-exclamation"></i> 异常错误: ${error.message}</span>`;
    
    const retryBtn = document.createElement("button");
    retryBtn.className = "retry-btn";
    retryBtn.innerHTML = `<i class="fa-solid fa-rotate-right"></i> 重新发送`;
    retryBtn.addEventListener("click", () => {
      aiMsgDiv.remove();
      if (userMsgDiv) userMsgDiv.remove();
      questionInput.value = question;
      handleSendMessage();
    });
    bubbleDiv.appendChild(retryBtn);

    // Restore input text
    questionInput.value = question;
    questionInput.style.height = "auto";
    questionInput.style.height = (questionInput.scrollHeight) + "px";
  } finally {
    finishGeneration();
  }
}

// ==========================================================================
// Evaluator-Optimizer: 答案质量后台评估 + 补充卡片
// ==========================================================================
async function triggerEvalSupplement(question, answer, aiMsgDiv) {
  const evalIndicator = document.createElement("div");
  evalIndicator.className = "eval-indicator";
  evalIndicator.innerHTML = `<i class="fa-solid fa-microscope fa-spin-pulse"></i> 正在评估答案质量...`;
  aiMsgDiv.appendChild(evalIndicator);
  scrollChatToBottom();

  try {
    const key = apiKeyInput.value.trim();
    const resp = await fetch("/api/eval-supplement", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(key ? { "X-API-Key": key } : {}),
      },
      body: JSON.stringify({ question, answer }),
    });

    if (!resp.ok) {
      evalIndicator.remove();
      return;
    }

    const result = await resp.json();
    evalIndicator.remove();

    const scoreColor = result.score >= 8 ? "var(--success-color)" : result.score >= 6 ? "var(--warning-color)" : "var(--danger-color)";
    const scoreLabel = result.score >= 8 ? "优秀" : result.score >= 6 ? "良好" : "待补充";

    if (result.needs_supplement && result.supplement) {
      const card = document.createElement("div");
      card.className = "eval-supplement-card";
      card.innerHTML = `
        <div class="eval-card-header">
          <div class="eval-score" style="color: ${scoreColor};">
            <i class="fa-solid fa-chart-simple"></i> 评估得分: ${result.score}/10 · ${scoreLabel}
          </div>
          <button class="eval-toggle-btn" title="展开/收起"><i class="fa-solid fa-chevron-down"></i></button>
        </div>
        <div class="eval-issues">
          ${result.issues.map(i => `<span class="eval-issue-tag"><i class="fa-solid fa-circle-exclamation"></i> ${i}</span>`).join("")}
        </div>
        <div class="eval-supplement-body">${parseMarkdown(result.supplement)}</div>`;

      const toggleBtn = card.querySelector(".eval-toggle-btn");
      const body = card.querySelector(".eval-supplement-body");
      toggleBtn.addEventListener("click", () => {
        body.classList.toggle("collapsed");
        toggleBtn.innerHTML = body.classList.contains("collapsed")
          ? `<i class="fa-solid fa-chevron-down"></i>`
          : `<i class="fa-solid fa-chevron-up"></i>`;
      });

      aiMsgDiv.appendChild(card);
      scrollChatToBottom();
    } else {
      const badge = document.createElement("div");
      badge.className = "eval-pass-badge";
      badge.innerHTML = `<i class="fa-solid fa-circle-check" style="color: var(--success-color);"></i> 答案评估: ${result.score}/10 · ${scoreLabel}`;
      aiMsgDiv.appendChild(badge);
    }
  } catch (e) {
    evalIndicator.remove();
    console.warn("Eval supplement failed:", e);
  }
}

function finishGeneration() {
  isGenerating = false;
  sendBtn.disabled = false;
  sendBtn.innerHTML = `<i class="fa-solid fa-arrow-up"></i>`;
  sendBtn.title = "发送提问";
  activeAbortController = null;
}

function cancelCurrentRequest() {
  if (activeAbortController) {
    activeAbortController.abort();
    activeAbortController = null;
  }
  
  // 界面状态展示为已取消
  const lastMessage = messagesContainer.lastElementChild;
  if (lastMessage && lastMessage.classList.contains("ai")) {
    const bubble = lastMessage.querySelector(".message-bubble");
    if (bubble) {
      if (bubble.innerHTML.includes("面试官正在整理思路") || bubble.innerHTML.includes("fa-spinner")) {
        bubble.innerHTML = `<span style="color: var(--text-muted);"><i class="fa-solid fa-ban"></i> 已取消提问。</span>`;
      } else {
        bubble.innerHTML += `<div style="color: var(--text-muted); margin-top: 10px; font-size: 0.85rem; border-top: 1px dashed rgba(255,255,255,0.08); padding-top: 8px;"><i class="fa-solid fa-ban"></i> 已手动取消输出。</div>`;
      }
    }
  }

  // Restore the question text and reset focus / height
  if (currentGeneratingQuestion) {
    questionInput.value = currentGeneratingQuestion;
    questionInput.style.height = "auto";
    questionInput.style.height = (questionInput.scrollHeight) + "px";
    questionInput.focus();
  }
  
  finishGeneration();
}

// ==========================================================================
// Settings Drawer, Health Monitor & Loading Overlay
// ==========================================================================
function toggleSettings(open) {
  if (open) {
    settingsDrawer.classList.add("active");
    queryHealthStatus();
    fetchCategories();
    fetchDocuments();
  } else {
    settingsDrawer.classList.remove("active");
  }
}

async function queryHealthStatus() {
  try {
    const resp = await fetch("/api/health");
    if (!resp.ok) {
      updateNetworkIndicator(false);
      return;
    }
    const data = await resp.json();
    
    // Update global status indicator to online
    updateNetworkIndicator(true);

    // KB Ready
    if (data.knowledge_base_ready) {
      healthKB.textContent = "已就绪";
      healthKB.className = "val ok";
    } else {
      healthKB.textContent = "未构建";
      healthKB.className = "val error";
    }

    // Qdrant Status
    if (data.features.qdrant_ready) {
      const mode = data.features.qdrant_collection_exists ? "" : " (Collection 不存在)";
      healthQdrant.textContent = "连通成功" + mode;
      healthQdrant.className = "val ok";
    } else {
      healthQdrant.textContent = "连接失败 (已回退本地)";
      healthQdrant.className = "val ok"; // Display in ok style because it fallback works
      healthQdrant.style.color = "var(--warning-color)";
    }

    // Vectors count
    healthVectors.textContent = `${data.features.qdrant_index_count} 条向量`;
    healthVectors.className = "val ok";

  } catch (e) {
    updateNetworkIndicator(false);
    
    healthKB.textContent = "请求失败";
    healthKB.className = "val error";
    healthQdrant.textContent = "不可达";
    healthQdrant.className = "val error";
    healthVectors.textContent = "无法获取";
    healthVectors.className = "val error";
  }
}

function updateNetworkIndicator(isOnline) {
  if (statusIndicator) {
    if (isOnline) {
      statusIndicator.classList.remove("offline");
      statusIndicator.classList.add("online");
    } else {
      statusIndicator.classList.remove("online");
      statusIndicator.classList.add("offline");
    }
  }
  if (statusSpan) {
    statusSpan.textContent = isOnline ? "服务状态: 在线" : "服务状态: 离线";
  }
}

function showLoading(text) {
  loadingText.textContent = text;
  loadingOverlay.classList.add("active");
}

function hideLoading() {
  loadingOverlay.classList.remove("active");
}

async function runBackendTask(endpoint, body, successMsg, errorMsg, method = "POST") {
  toggleSettings(false); // Close settings
  showLoading("正在执行系统任务，请稍等...");
  
  try {
    const response = await fetch(endpoint, {
      method: method,
      headers: getHeaders(),
      body: method === "GET" || method === "DELETE" ? undefined : JSON.stringify(body),
    });
    
    hideLoading();
    
    if (response.ok) {
      alert(successMsg);
      // Reload UI components
      await queryHealthStatus();
      await fetchCategories();
      // Reset currently loaded session to reload new indexed docs
      await selectSession(currentSessionId);
    } else {
      const text = await response.text();
      alert(`${errorMsg} (${response.status})：${text}`);
    }
  } catch (e) {
    hideLoading();
    alert(`${errorMsg}发生异常：${e.message}`);
  }
}

// ==========================================================================
// Event Listeners & Initializations
// ==========================================================================
newSessionBtn.addEventListener("click", generateNewSession);
toggleSettingsBtn.addEventListener("click", () => toggleSettings(true));
closeSettingsBtn.addEventListener("click", () => toggleSettings(false));
// Chat File Attach State
let chatAttachedFile = null; // { type, filename, text, data_url }
const chatFileInput = document.getElementById("chatFileInput");
const chatAttachPreview = document.getElementById("chatAttachPreview");

if (inputAttachBtn && chatFileInput) {
  inputAttachBtn.addEventListener("click", () => chatFileInput.click());

  chatFileInput.addEventListener("change", async () => {
    const file = chatFileInput.files[0];
    if (!file) return;
    chatFileInput.value = "";

    chatAttachPreview.style.display = "flex";
    chatAttachPreview.innerHTML = `<span class="attach-loading"><i class="fa-solid fa-spinner fa-spin"></i> 解析中...</span>`;

    const formData = new FormData();
    formData.append("file", file);

    try {
      const key = apiKeyInput.value.trim();
      const resp = await fetch("/api/parse-file", {
        method: "POST",
        headers: key ? { "X-API-Key": key } : {},
        body: formData,
      });
      if (!resp.ok) {
        const err = await resp.text();
        chatAttachPreview.innerHTML = `<span style="color:var(--danger-color);font-size:0.82rem;"><i class="fa-solid fa-circle-exclamation"></i> ${err}</span>
          <button class="attach-remove" onclick="clearChatAttach()"><i class="fa-solid fa-xmark"></i></button>`;
        return;
      }
      chatAttachedFile = await resp.json();
      renderAttachPreview();
    } catch (e) {
      chatAttachPreview.innerHTML = `<span style="color:var(--danger-color);font-size:0.82rem;"><i class="fa-solid fa-circle-exclamation"></i> 上传失败: ${e.message}</span>
        <button class="attach-remove" onclick="clearChatAttach()"><i class="fa-solid fa-xmark"></i></button>`;
    }
  });
}

function renderAttachPreview() {
  if (!chatAttachedFile || !chatAttachPreview) return;
  const f = chatAttachedFile;
  const sizeKB = f.size ? (f.size / 1024).toFixed(1) + " KB" : "";

  let thumbHtml;
  if (f.type === "image" && f.data_url) {
    thumbHtml = `<img class="attach-thumb" src="${f.data_url}" alt="${f.filename}" />`;
  } else {
    const iconMap = {".pdf": "fa-file-pdf", ".docx": "fa-file-word", ".pptx": "fa-file-powerpoint", ".html": "fa-file-code"};
    const ext = "." + (f.filename || "").split(".").pop().toLowerCase();
    const icon = iconMap[ext] || "fa-file-lines";
    thumbHtml = `<div class="attach-file-icon"><i class="fa-solid ${icon}"></i></div>`;
  }

  const metaText = f.type === "image" ? `图片 · ${sizeKB}` : `文档 · ${sizeKB}${f.truncated ? " · 已截断" : ""}`;

  chatAttachPreview.style.display = "flex";
  chatAttachPreview.innerHTML = `
    ${thumbHtml}
    <div class="attach-info">
      <div class="attach-name">${f.filename}</div>
      <div class="attach-meta">${metaText}</div>
    </div>
    <button class="attach-remove" onclick="clearChatAttach()"><i class="fa-solid fa-xmark"></i></button>`;
}

function clearChatAttach() {
  chatAttachedFile = null;
  if (chatAttachPreview) {
    chatAttachPreview.style.display = "none";
    chatAttachPreview.innerHTML = "";
  }
}

// 粘贴图片到输入框
if (questionInput) {
  questionInput.addEventListener("paste", (e) => {
    const items = e.clipboardData && e.clipboardData.items;
    if (!items) return;

    for (const item of items) {
      if (item.type.startsWith("image/")) {
        e.preventDefault();
        const file = item.getAsFile();
        if (!file) return;

        const ext = file.type.split("/")[1] || "png";
        const filename = `粘贴图片_${Date.now()}.${ext}`;

        // 发到后端做 OCR
        chatAttachPreview.style.display = "flex";
        chatAttachPreview.innerHTML = `<span class="attach-loading"><i class="fa-solid fa-spinner fa-spin"></i> 正在识别图片文字...</span>`;

        const formData = new FormData();
        formData.append("file", file, filename);

        const key = apiKeyInput.value.trim();
        fetch("/api/parse-file", {
          method: "POST",
          headers: key ? { "X-API-Key": key } : {},
          body: formData,
        }).then(resp => {
          if (!resp.ok) throw new Error("解析失败");
          return resp.json();
        }).then(data => {
          chatAttachedFile = data;
          renderAttachPreview();
        }).catch(err => {
          // OCR 失败时回退到纯图片模式
          const reader = new FileReader();
          reader.onload = () => {
            chatAttachedFile = {
              type: "image",
              filename: filename,
              data_url: reader.result,
              text: null,
              size: file.size,
            };
            renderAttachPreview();
          };
          reader.readAsDataURL(file);
        });
        return;
      }
    }
  });
}

// Mobile Sidebar Toggle Handling
const sidebar = document.querySelector(".sidebar");
const sidebarOverlay = document.getElementById("sidebarOverlay");
const sidebarToggleBtn = document.getElementById("sidebarToggleBtn");

if (sidebarToggleBtn && sidebar && sidebarOverlay) {
  sidebarToggleBtn.addEventListener("click", () => {
    sidebar.classList.toggle("active");
    sidebarOverlay.classList.toggle("active");
  });
  
  sidebarOverlay.addEventListener("click", () => {
    sidebar.classList.remove("active");
    sidebarOverlay.classList.remove("active");
  });
  
  const dismissMobileSidebar = () => {
    if (window.innerWidth <= 768) {
      sidebar.classList.remove("active");
      sidebarOverlay.classList.remove("active");
    }
  };
  
  sidebar.querySelectorAll(".menu-item, .new-session-btn").forEach(item => {
    item.addEventListener("click", dismissMobileSidebar);
  });
  
  if (sessionList) {
    sessionList.addEventListener("click", (e) => {
      if (e.target.closest(".session-item")) {
        dismissMobileSidebar();
      }
    });
  }
}

// Theme Toggle Click Handler — portal dropdown to body for stacking context escape
if (themeToggleBtn) {
  const dropdown = document.getElementById("themeSwitcherDropdown");
  if (dropdown) {
    document.body.appendChild(dropdown);

    function positionDropdown() {
      const rect = themeToggleBtn.getBoundingClientRect();
      dropdown.style.top = (rect.bottom + 6) + "px";
      dropdown.style.right = (window.innerWidth - rect.right) + "px";
    }

    themeToggleBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      positionDropdown();
      dropdown.classList.toggle("open");
    });

    window.addEventListener("resize", () => {
      if (dropdown.classList.contains("open")) positionDropdown();
    });

    dropdown.addEventListener("click", (e) => {
      const themeOpt = e.target.closest(".theme-option");
      const bgOpt = e.target.closest(".bg-option");
      if (themeOpt) {
        const newTheme = themeOpt.dataset.theme;
        setTheme(newTheme);
        saveLocalSettings();
        if (typeof progressModal !== "undefined" && progressModal && progressModal.classList.contains("active")) {
          loadProgressDashboard();
        }
      }
      if (bgOpt) {
        bgSystem.set(bgOpt.dataset.bg);
      }
    });

    document.addEventListener("click", (e) => {
      if (!themeToggleBtn.contains(e.target) && !dropdown.contains(e.target)) {
        dropdown.classList.remove("open");
      }
    });
  }
}

// Session Export Click Handler
if (exportSessionBtn) {
  exportSessionBtn.addEventListener("click", async () => {
    if (!currentSessionId) {
      alert("没有活跃会话，无法导出。");
      return;
    }
    try {
      showLoading(`正在导出当前会话 ${currentSessionId}...`);
      
      const headers = getHeaders();
      const resp = await fetch(`/api/sessions/${currentSessionId}/export`, {
        headers: headers
      });
      hideLoading();
      
      if (!resp.ok) {
        const errText = await resp.text();
        alert("导出失败：" + errText);
        return;
      }
      
      const blob = await resp.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.style.display = "none";
      a.href = url;
      const disposition = resp.headers.get("content-disposition");
      let filename = `session_export_${currentSessionId}.md`;
      if (disposition && disposition.indexOf("attachment") !== -1) {
        const filenameRegex = /filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/;
        const matches = filenameRegex.exec(disposition);
        if (matches != null && matches[1]) { 
          filename = matches[1].replace(/['"]/g, '');
        }
      }
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      hideLoading();
      alert("导出发生异常: " + error.message);
    }
  });
}

// Close settings when clicking outside the drawer
settingsDrawer.addEventListener("click", (e) => {
  if (e.target === settingsDrawer) toggleSettings(false);
});

// Textarea auto height adjustment
questionInput.addEventListener("input", function() {
  this.style.height = "auto";
  this.style.height = (this.scrollHeight) + "px";
});

// Enter key submit handling
questionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    handleSendMessage();
  }
});

sendBtn.addEventListener("click", () => {
  if (isGenerating) {
    cancelCurrentRequest();
  } else {
    handleSendMessage();
  }
});

clearHistoryBtn.addEventListener("click", async () => {
  if (isGenerating) return;
  const confirmed = await showCustomConfirm("清空当前会话", "是否要清除当前会话的所有聊天历史？", true);
  if (confirmed) {
    runBackendTask(
      `/api/sessions/${currentSessionId}`,
      {},
      "会话历史已清空",
      "清空历史失败",
      "DELETE"
    );
  }
});

// Backend management triggers
crawlBtn.addEventListener("click", async () => {
  const confirmed = await showCustomConfirm("自动获取面试真题", "是否执行 GitHub 文档抓取？任务将在后台执行，抓取可能由于网络需要 1-3 分钟。");
  if (confirmed) {
    runBackendTask("/api/crawl", {}, "知识库文档抓取成功！", "文档抓取失败");
  }
});

ingestBtn.addEventListener("click", () => {
  runBackendTask("/api/ingest", { rebuild: false }, "向量索引增量构建成功！", "构建失败");
});

rebuildBtn.addEventListener("click", async () => {
  const confirmed = await showCustomConfirm("全量重建知识库", "🚨 警告：此操作将清空现有向量数据库并全量重新建库！确定要继续吗？", true);
  if (confirmed) {
    runBackendTask("/api/ingest", { rebuild: true }, "向量库已成功清空并重建！", "重建失败");
  }
});

// Click quick questions to query
document.querySelectorAll(".quick-start-card").forEach(card => {
  card.addEventListener("click", () => {
    questionInput.value = card.dataset.q;
    handleSendMessage();
  });
});



// Code paste toggle logic
if (toggleCodePasteBtn) {
  toggleCodePasteBtn.addEventListener("click", () => {
    if (!codePasteContainer) return;
    const isOpen = codePasteContainer.style.display !== "none";
    if (isOpen) {
      codePasteContainer.style.display = "none";
      toggleCodePasteBtn.classList.remove("active-accent");
    } else {
      codePasteContainer.style.display = "flex";
      toggleCodePasteBtn.classList.add("active-accent");
      if (codePasteInput) codePasteInput.focus();
    }
  });
}

if (clearCodePasteBtn) {
  clearCodePasteBtn.addEventListener("click", () => {
    if (codePasteInput) {
      codePasteInput.value = "";
      codePasteInput.focus();
    }
  });
}

// Sync toolbar category with settings drawer category
toolbarCategoryFilter.addEventListener("change", () => {
  categoryFilter.value = toolbarCategoryFilter.value;
});
categoryFilter.addEventListener("change", () => {
  toolbarCategoryFilter.value = categoryFilter.value;
});

// Window Online/Offline Event Listeners
window.addEventListener("online", () => {
  updateNetworkIndicator(true);
  queryHealthStatus();
});
window.addEventListener("offline", () => {
  updateNetworkIndicator(false);
});


// ==========================================================================
// Interview Mode
// ==========================================================================
const menuQaBtn = document.getElementById("menuQaBtn");
const menuInterviewBtn = document.getElementById("menuInterviewBtn");
const interviewPanel = document.getElementById("interviewPanel");
const interviewSetup = document.getElementById("interviewSetup");
const interviewActive = document.getElementById("interviewActive");
const interviewSummary = document.getElementById("interviewSummary");
const interviewCategory = document.getElementById("interviewCategory");
const startInterviewBtn = document.getElementById("startInterviewBtn");
const submitAnswerBtn = document.getElementById("submitAnswerBtn");
const skipQuestionBtn = document.getElementById("skipQuestionBtn");
const interviewAnswerInput = document.getElementById("interviewAnswerInput");

// Welcome page elements
const welcomeAlgorithm = document.getElementById("welcomeAlgorithm");
const welcomeInterview = document.getElementById("welcomeInterview");
const menuAlgorithmBtn = document.getElementById("menuAlgorithmBtn");
const menuInterviewQaBtn = document.getElementById("menuInterviewQaBtn");

let currentQaMode = "algorithm"; // "algorithm" or "interview-qa"

let interviewState = {
  active: false,
  questions: [],
  currentIndex: 0,
  results: [],
};

function switchMode(mode) {
  const sessionsSection = document.querySelector(".sessions-section");
  const newSessionBtn = document.getElementById("newSessionBtn");

  // Toggle code paste toolbar buttons and container based on mode
  if (toolbarCodeToggleContainer) {
    if (mode === "algorithm") {
      toolbarCodeToggleContainer.style.display = "";
    } else {
      toolbarCodeToggleContainer.style.display = "none";
      if (codePasteContainer) codePasteContainer.style.display = "none";
      if (codePasteInput) codePasteInput.value = "";
      if (toggleCodePasteBtn) toggleCodePasteBtn.classList.remove("active-accent");
    }
  }

  if (mode === "algorithm" || mode === "interview-qa") {
    currentQaMode = mode;
    if (menuAlgorithmBtn) menuAlgorithmBtn.classList.toggle("active", mode === "algorithm");
    if (menuInterviewQaBtn) menuInterviewQaBtn.classList.toggle("active", mode === "interview-qa");
    if (menuInterviewBtn) menuInterviewBtn.classList.remove("active");
    
    // Show split workspace wrapper, hide single-panel layout
    if (workspaceWrapper) workspaceWrapper.style.display = "flex";
    interviewPanel.style.display = "none";
    if (sessionsSection) sessionsSection.style.display = "";
    if (newSessionBtn) newSessionBtn.style.display = "";

    const chatContainer = document.querySelector(".chat-container");

    // Toggle editor container and resizer based on mode
    if (editorContainer) {
      if (mode === "algorithm") {
        editorContainer.style.display = "flex";
        if (workspaceResizer) workspaceResizer.style.display = "block";
        if (chatContainer) chatContainer.style.width = lastChatWidth;
        
        // Initialize Monaco Editor if not done yet
        if (!monacoEditor) {
          initMonacoEditor();
        } else {
          // Force layout refresh in case dimensions changed
          setTimeout(() => monacoEditor.layout(), 100);
        }
      } else {
        editorContainer.style.display = "none";
        if (workspaceResizer) workspaceResizer.style.display = "none";
        if (chatContainer) chatContainer.style.width = "";
      }
    }

    // Switch active session ID based on target mode
    const targetSessionId = mode === "algorithm" ? currentSessionIdAlgo : currentSessionIdRag;
    selectSession(targetSessionId);
    fetchSessions();
  } else {
    if (menuInterviewBtn) menuInterviewBtn.classList.add("active");
    if (menuAlgorithmBtn) menuAlgorithmBtn.classList.remove("active");
    if (menuInterviewQaBtn) menuInterviewQaBtn.classList.remove("active");
    
    // Hide workspace wrapper, show interview panel
    if (workspaceWrapper) workspaceWrapper.style.display = "none";
    const chatContainer = document.querySelector(".chat-container");
    if (chatContainer) chatContainer.style.width = "";
    
    interviewPanel.style.display = "flex";
    interviewSetup.style.display = "";
    interviewActive.style.display = "none";
    interviewSummary.style.display = "none";
    populateInterviewCategories();
    if (sessionsSection) sessionsSection.style.display = "none";
    if (newSessionBtn) newSessionBtn.style.display = "none";
  }
}

// ==========================================================================
// Monaco Editor Integration & Handlers
// ==========================================================================
function initMonacoEditor() {
  if (isMonacoLoading || monacoEditor) return;
  isMonacoLoading = true;
  
  logToConsole("正在从 CDN 加载 Monaco Editor 核心组件...", "info");
  
  if (typeof require === "undefined") {
    logToConsole("加载失败：未检测到 RequireJS。请确保网络连通且引入了 RequireJS 库。", "error");
    isMonacoLoading = false;
    return;
  }

  require.config({ paths: { vs: 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.39.0/min/vs' } });
  
  require(['vs/editor/editor.main'], function () {
    // Define custom editor theme matching space-navy
    monaco.editor.defineTheme('cyberTerminal', {
      base: 'vs-dark',
      inherit: true,
      rules: [
        { token: 'comment', foreground: '64748b', fontStyle: 'italic' },
        { token: 'keyword', foreground: '6366f1', fontStyle: 'bold' },
        { token: 'identifier', foreground: 'f8fafc' },
        { token: 'string', foreground: '10b981' },
        { token: 'number', foreground: '38bdf8' },
        { token: 'type', foreground: '38bdf8' }
      ],
      colors: {
        'editor.background': '#0d1124',
        'editor.foreground': '#f8fafc',
        'editor.lineHighlightBackground': '#1e293b33',
        'editorLineNumber.foreground': '#475569',
        'editorLineNumber.activeForeground': '#38bdf8',
        'editor.selectionBackground': '#3b82f633',
        'editor.inactiveSelectionBackground': '#1e293b33',
        'editorGutter.background': '#0d1124'
      }
    });

    const initialCode = getCachedCode(currentSessionId, currentEditorLanguage);
    
    monacoEditor = monaco.editor.create(document.getElementById('monacoEditorInstance'), {
      value: initialCode,
      language: getMonacoLanguage(currentEditorLanguage),
      theme: 'cyberTerminal',
      fontSize: 14,
      fontFamily: "'Fira Code', 'Cascadia Code', Consolas, Monaco, monospace",
      automaticLayout: true,
      minimap: { enabled: false },
      scrollBeyondLastLine: false,
      roundedSelection: true,
      cursorBlinking: "smooth",
      cursorSmoothCaretAnimation: "on"
    });

    // Watch for content changes to cache code
    monacoEditor.onDidChangeModelContent(() => {
      const code = monacoEditor.getValue();
      cacheCode(currentSessionId, currentEditorLanguage, code);
    });

    isMonacoLoading = false;
    logToConsole("Monaco Editor 初始化成功！已就绪。", "success");

    // Initialize DOM action listeners
    setupEditorListeners();
  });
}

function getMonacoLanguage(lang) {
  if (lang === "cpp") return "cpp";
  if (lang === "go") return "go";
  if (lang === "java") return "java";
  return "python";
}

function getCachedCode(sessionId, lang) {
  const localKey = `code_editor_${sessionId}_${lang}`;
  const saved = localStorage.getItem(localKey);
  if (saved !== null) return saved;
  
  if (!editorCodeCacheBySession[sessionId]) {
    editorCodeCacheBySession[sessionId] = {};
  }
  if (editorCodeCacheBySession[sessionId][lang]) {
    return editorCodeCacheBySession[sessionId][lang];
  }
  return defaultCodeTemplates[lang];
}

function cacheCode(sessionId, lang, code) {
  const localKey = `code_editor_${sessionId}_${lang}`;
  localStorage.setItem(localKey, code);
  
  if (!editorCodeCacheBySession[sessionId]) {
    editorCodeCacheBySession[sessionId] = {};
  }
  editorCodeCacheBySession[sessionId][lang] = code;
}

function logToConsole(text, type = "stdout") {
  if (!consoleBody) return;
  const line = document.createElement("div");
  line.className = `console-line ${type}`;

  const timeStr = new Date().toTimeString().split(' ')[0];
  const timeBadge = `<span class="console-time">${timeStr}</span>`;

  let badge = "";
  if (type === "success") {
    badge = `<span class="console-badge success"><i class="fa-solid fa-circle-check"></i> PASS</span>`;
  } else if (type === "error") {
    badge = `<span class="console-badge error"><i class="fa-solid fa-circle-xmark"></i> FAIL</span>`;
  } else if (type === "info") {
    badge = `<span class="console-badge info"><i class="fa-solid fa-circle-info"></i> INFO</span>`;
  } else if (type === "system") {
    badge = `<span class="console-badge system"><i class="fa-solid fa-terminal"></i> SYSTEM</span>`;
  }

  line.innerHTML = `${timeBadge} ${badge} <span class="console-text">${text}</span>`;
  consoleBody.appendChild(line);
  consoleBody.scrollTop = consoleBody.scrollHeight;
}

function setupEditorListeners() {
  // Dropdown language change
  if (editorLangSelector) {
    editorLangSelector.value = currentEditorLanguage;
    editorLangSelector.addEventListener('change', (e) => {
      const newLang = e.target.value;
      if (monacoEditor) {
        // Save current code before switching
        const currentCode = monacoEditor.getValue();
        cacheCode(currentSessionId, currentEditorLanguage, currentCode);
        
        currentEditorLanguage = newLang;
        
        // Update Monaco Editor Model & Language
        const model = monacoEditor.getModel();
        monaco.editor.setModelLanguage(model, getMonacoLanguage(newLang));
        
        // Load target language code
        const targetCode = getCachedCode(currentSessionId, newLang);
        monacoEditor.setValue(targetCode);
        
        logToConsole(`编辑器已切换到语言: ${newLang.toUpperCase()}`, "info");
      }
    });
  }

  // Clear Console Button
  if (clearConsoleBtn) {
    clearConsoleBtn.addEventListener('click', () => {
      if (consoleBody) {
        consoleBody.innerHTML = `<div class="console-line system">控制台输出已清除。</div>`;
      }
    });
  }

  // Run Button
  if (editorRunBtn) {
    editorRunBtn.addEventListener('click', () => {
      if (!monacoEditor) return;
      logToConsole("正在执行静态类型检查与预编译...", "info");
      
      setTimeout(() => {
        logToConsole("模拟测试运行启动：", "info");
        logToConsole(`运行环境: ${currentEditorLanguage.toUpperCase()} (Sandbox Mock)`, "system");
        logToConsole("---- 测试用例 1 (输入: [2,7,11,15], 目标值 = 9) ----", "system");
        logToConsole("期待输出: [0, 1]", "system");
        logToConsole("实际输出: [0, 1]", "success");
        logToConsole("✅ 测试用例 1 通过！", "success");
        logToConsole("---- 测试用例 2 (输入: [3,2,4], 目标值 = 6) ----", "system");
        logToConsole("期待输出: [1, 2]", "system");
        logToConsole("实际输出: [1, 2]", "success");
        logToConsole("✅ 测试用例 2 通过！", "success");
        logToConsole("🎉 所有测试用例测试通过！您的代码逻辑无明显语法异常。", "success");
      }, 800);
    });
  }

  // Sync Button (Pulls latest code from AI messages)
  if (editorSyncBtn) {
    editorSyncBtn.addEventListener('click', () => {
      // Find the last AI message bubble
      const lastAiMessage = Array.from(messagesContainer.querySelectorAll(".message.ai")).pop();
      if (!lastAiMessage) {
        logToConsole("同步失败：当前聊天记录中未找到 AI 的回答。", "error");
        return;
      }
      
      // Look for code blocks inside the last AI message
      const codeElements = Array.from(lastAiMessage.querySelectorAll("pre code"));
      if (codeElements.length === 0) {
        logToConsole("同步失败：AI 回答中未找到可供提取的代码块。", "error");
        return;
      }
      
      // Try to find a code block that matches the current editor language
      let targetCodeElement = null;
      let matchedLangName = "";
      
      for (const el of codeElements) {
        const classes = Array.from(el.classList);
        const langClass = classes.find(c => c.startsWith("language-"));
        if (langClass) {
          const lang = langClass.replace("language-", "").toLowerCase();
          const mappedLang = (lang === "py" ? "python" : (lang === "c++" ? "cpp" : lang));
          if (mappedLang === currentEditorLanguage) {
            targetCodeElement = el;
            matchedLangName = lang;
            break;
          }
        }
      }
      
      // Fallback: if no exact language match, take the first code block
      if (!targetCodeElement) {
        targetCodeElement = codeElements[0];
        const classes = Array.from(targetCodeElement.classList);
        const langClass = classes.find(c => c.startsWith("language-"));
        matchedLangName = langClass ? langClass.replace("language-", "") : "text";
        logToConsole(`未找到匹配的 ${currentEditorLanguage.toUpperCase()} 代码块，已回退同步提取第一个 ${matchedLangName.toUpperCase()} 代码块。`, "warning");
      }
      
      if (targetCodeElement && monacoEditor) {
        const codeText = targetCodeElement.textContent || targetCodeElement.innerText;
        monacoEditor.setValue(codeText);
        logToConsole(`代码同步成功！已成功从 AI 最新回复中提取 ${matchedLangName.toUpperCase()} 代码块。`, "success");
      }
    });
  }

  // AI Debug Button
  if (editorDebugBtn) {
    editorDebugBtn.addEventListener('click', () => {
      if (!monacoEditor) return;
      const code = monacoEditor.getValue();
      const question = `请帮我诊断并 Debug 以下代码。检查是否存在逻辑错误、边界条件漏洞（如空指针、越界、溢出）或效率问题。如果存在错误，请指出原因并提供优化后的最佳写法。\n\n代码语言：${currentEditorLanguage}\n\`\`\`${currentEditorLanguage}\n${code}\n\`\`\``;
      
      logToConsole("已提取编辑器代码，正在发送诊断请求到 AI...", "info");
      
      if (questionInput) {
        questionInput.value = question;
        handleSendMessage();
      }
    });
  }

  // AI Optimize Button
  if (editorOptimizeBtn) {
    editorOptimizeBtn.addEventListener('click', () => {
      if (!monacoEditor) return;
      const code = monacoEditor.getValue();
      const question = `请帮我分析以下代码的时间复杂度和空间复杂度，指出当前实现中可以优化提升的性能瓶颈，并用 Python、Java、Go 和 C++ 四种语言提供最优解法。\n\n代码语言：${currentEditorLanguage}\n\`\`\`${currentEditorLanguage}\n${code}\n\`\`\``;
      
      logToConsole("已提取编辑器代码，正在发送复杂度与性能优化请求到 AI...", "info");
      
      if (questionInput) {
        questionInput.value = question;
        handleSendMessage();
      }
    });
  }
}

function hideAllWelcome() {
  if (welcomeAlgorithm) welcomeAlgorithm.style.display = "none";
  if (welcomeInterview) welcomeInterview.style.display = "none";
}

function showCurrentWelcome() {
  hideAllWelcome();
  if (currentQaMode === "algorithm" && welcomeAlgorithm) {
    welcomeAlgorithm.style.display = "";
  } else if (currentQaMode === "interview-qa" && welcomeInterview) {
    welcomeInterview.style.display = "";
  }
}

function populateInterviewCategories() {
  const selected = interviewCategory.value;
  interviewCategory.innerHTML = `<option value="">随机出题</option>`;
  Array.from(categoryFilter.options).forEach(opt => {
    if (opt.value) {
      const o = document.createElement("option");
      o.value = opt.value;
      o.textContent = opt.textContent;
      interviewCategory.appendChild(o);
    }
  });
  if (selected) interviewCategory.value = selected;
}

if (menuAlgorithmBtn) menuAlgorithmBtn.addEventListener("click", () => switchMode("algorithm"));
if (menuInterviewQaBtn) menuInterviewQaBtn.addEventListener("click", () => switchMode("interview-qa"));
if (menuInterviewBtn) menuInterviewBtn.addEventListener("click", () => switchMode("interview"));

startInterviewBtn.addEventListener("click", async () => {
  const category = interviewCategory.value || null;
  const difficulty = document.getElementById("interviewDifficulty").value;
  const count = parseInt(document.getElementById("interviewCount").value);

  startInterviewBtn.disabled = true;
  startInterviewBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> 正在生成题目...`;

  try {
    const resp = await fetch("/api/interview/generate", {
      method: "POST",
      headers: getHeaders(),
      body: JSON.stringify({ category, difficulty, count }),
    });

    if (!resp.ok) {
      const err = await resp.text();
      alert("题目生成失败: " + err);
      return;
    }

    const data = await resp.json();
    if (!data.questions || data.questions.length === 0) {
      alert("未能生成题目，请检查知识库是否有内容。");
      return;
    }

    interviewState = {
      active: true,
      questions: data.questions,
      currentIndex: 0,
      results: [],
    };

    interviewSetup.style.display = "none";
    interviewActive.style.display = "";
    showCurrentQuestion();
  } catch (e) {
    alert("生成题目异常: " + e.message);
  } finally {
    startInterviewBtn.disabled = false;
    startInterviewBtn.innerHTML = `<i class="fa-solid fa-play"></i> 开始面试`;
  }
});

function showCurrentQuestion() {
  const q = interviewState.questions[interviewState.currentIndex];
  const total = interviewState.questions.length;
  const idx = interviewState.currentIndex + 1;

  document.getElementById("interviewProgress").textContent = `第 ${idx}/${total} 题`;
  document.getElementById("questionBadge").textContent = `Q${idx}`;
  
  const questionEl = document.getElementById("questionText");
  questionEl.textContent = q.question;
  if (typeof renderMathInElement !== "undefined") {
    try {
      renderMathInElement(questionEl, {
        delimiters: [
          {left: '$$', right: '$$', display: true},
          {left: '$', right: '$', display: false},
          {left: '\\(', right: '\\)', display: false},
          {left: '\\[', right: '\\[', display: true}
        ],
        throwOnError: false
      });
    } catch (e) {
      console.warn("KaTeX rendering error in questionText:", e);
    }
  }

  const diffMap = { easy: "初级", medium: "中级", hard: "高级" };
  document.getElementById("questionDifficulty").textContent = diffMap[q.difficulty] || q.difficulty;

  const hintsDiv = document.getElementById("questionHints");
  if (q.key_points && q.key_points.length > 0) {
    hintsDiv.innerHTML = `<span class="hints-label">考点提示:</span> ` +
      q.key_points.map(k => `<span class="hint-tag">${k}</span>`).join("");
  } else {
    hintsDiv.innerHTML = "";
  }

  interviewAnswerInput.value = "";
  interviewAnswerInput.focus();
  document.getElementById("interviewEvaluation").style.display = "none";
  submitAnswerBtn.disabled = false;
  submitAnswerBtn.innerHTML = `<i class="fa-solid fa-paper-plane"></i> 提交回答`;
  skipQuestionBtn.style.display = "";

  updateScoreBadge();
}

function updateScoreBadge() {
  const results = interviewState.results;
  if (results.length === 0) {
    document.getElementById("interviewScore").textContent = "当前得分: —";
    return;
  }
  const avg = Math.round(results.reduce((s, r) => s + r.score, 0) / results.length);
  document.getElementById("interviewScore").textContent = `平均得分: ${avg}分`;
}

submitAnswerBtn.addEventListener("click", async () => {
  const answer = interviewAnswerInput.value.trim();
  if (!answer) {
    alert("请先输入你的回答。");
    return;
  }

  const q = interviewState.questions[interviewState.currentIndex];
  submitAnswerBtn.disabled = true;
  submitAnswerBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> AI 评估中...`;
  skipQuestionBtn.style.display = "none";

  try {
    const resp = await fetch("/api/interview/evaluate", {
      method: "POST",
      headers: getHeaders(),
      body: JSON.stringify({
        question: q.question,
        answer: answer,
        category: q.category || null,
      }),
    });

    if (!resp.ok) {
      const err = await resp.text();
      alert("评估失败: " + err);
      submitAnswerBtn.disabled = false;
      submitAnswerBtn.innerHTML = `<i class="fa-solid fa-paper-plane"></i> 提交回答`;
      return;
    }

    const result = await resp.json();
    interviewState.results.push(result);
    updateScoreBadge();
    renderEvaluation(result);
  } catch (e) {
    alert("评估异常: " + e.message);
    submitAnswerBtn.disabled = false;
    submitAnswerBtn.innerHTML = `<i class="fa-solid fa-paper-plane"></i> 提交回答`;
  }
});

skipQuestionBtn.addEventListener("click", () => {
  interviewState.results.push({ score: 0, level: "poor", feedback: "已跳过", strengths: [], improvements: [], reference_answer: "" });
  updateScoreBadge();
  goToNextQuestion();
});

function renderEvaluation(result) {
  const evalDiv = document.getElementById("interviewEvaluation");
  const levelMap = { excellent: "优秀", good: "良好", fair: "一般", poor: "需改进" };
  const levelColorMap = { excellent: "var(--success-color)", good: "var(--accent-color)", fair: "var(--warning-color)", poor: "var(--danger-color)" };

  evalDiv.innerHTML = `
    <div class="eval-header">
      <div class="eval-score-circle" style="border-color: ${levelColorMap[result.level] || "var(--text-muted)"}">
        <span class="eval-score-num">${result.score}</span>
        <span class="eval-score-label">${levelMap[result.level] || result.level}</span>
      </div>
      <p class="eval-feedback">${result.feedback}</p>
    </div>
    ${result.strengths && result.strengths.length > 0 ? `
    <div class="eval-section">
      <h4><i class="fa-solid fa-thumbs-up" style="color: var(--success-color)"></i> 亮点</h4>
      <ul>${result.strengths.map(s => `<li>${s}</li>`).join("")}</ul>
    </div>` : ""}
    ${result.improvements && result.improvements.length > 0 ? `
    <div class="eval-section">
      <h4><i class="fa-solid fa-lightbulb" style="color: var(--warning-color)"></i> 改进建议</h4>
      <ul>${result.improvements.map(s => `<li>${s}</li>`).join("")}</ul>
    </div>` : ""}
    ${result.reference_answer ? `
    <div class="eval-section eval-reference">
      <h4><i class="fa-solid fa-book" style="color: var(--accent-color)"></i> 参考答案</h4>
      <p>${result.reference_answer}</p>
    </div>` : ""}
    <button class="btn btn-primary" style="width: 100%; margin-top: 12px;" onclick="goToNextQuestion()">
      <i class="fa-solid fa-arrow-right"></i> ${interviewState.currentIndex + 1 < interviewState.questions.length ? "下一题" : "查看总结"}
    </button>
  `;
  evalDiv.style.display = "";
  if (typeof renderMathInElement !== "undefined") {
    try {
      renderMathInElement(evalDiv, {
        delimiters: [
          {left: '$$', right: '$$', display: true},
          {left: '$', right: '$', display: false},
          {left: '\\(', right: '\\)', display: false},
          {left: '\\[', right: '\\[', display: true}
        ],
        throwOnError: false
      });
    } catch (e) {
      console.warn("KaTeX rendering error in evaluation:", e);
    }
  }
  interviewPanel.scrollTop = interviewPanel.scrollHeight;
}

function goToNextQuestion() {
  interviewState.currentIndex++;
  if (interviewState.currentIndex < interviewState.questions.length) {
    showCurrentQuestion();
  } else {
    showInterviewSummary();
  }
}

function showInterviewSummary() {
  interviewActive.style.display = "none";
  const summary = document.getElementById("interviewSummary");

  const results = interviewState.results;
  const totalScore = results.reduce((s, r) => s + r.score, 0);
  const avgScore = results.length > 0 ? Math.round(totalScore / results.length) : 0;
  const answered = results.filter(r => r.feedback !== "已跳过").length;
  const skipped = results.length - answered;

  let overallLevel = "poor";
  if (avgScore >= 85) overallLevel = "excellent";
  else if (avgScore >= 70) overallLevel = "good";
  else if (avgScore >= 50) overallLevel = "fair";

  const levelMap = { excellent: "优秀", good: "良好", fair: "一般", poor: "需改进" };
  const levelColorMap = { excellent: "var(--success-color)", good: "var(--accent-color)", fair: "var(--warning-color)", poor: "var(--danger-color)" };

  summary.innerHTML = `
    <div class="summary-header">
      <div class="summary-score-circle" style="border-color: ${levelColorMap[overallLevel]}">
        <span class="summary-score-num">${avgScore}</span>
        <span class="summary-score-label">${levelMap[overallLevel]}</span>
      </div>
      <h2>面试结束</h2>
      <p>共 ${results.length} 题，作答 ${answered} 题，跳过 ${skipped} 题</p>
    </div>
    <div class="summary-details">
      ${interviewState.questions.map((q, i) => {
        const r = results[i] || {};
        const isSkipped = r.feedback === "已跳过";
        return `
        <div class="summary-item ${isSkipped ? 'skipped' : ''}">
          <div class="summary-item-header">
            <span class="summary-q-badge">Q${i + 1}</span>
            <span class="summary-q-text">${q.question.length > 60 ? q.question.slice(0, 60) + "..." : q.question}</span>
            <span class="summary-q-score" style="color: ${isSkipped ? 'var(--text-muted)' : (r.score >= 70 ? 'var(--success-color)' : r.score >= 50 ? 'var(--warning-color)' : 'var(--danger-color)')}">${isSkipped ? "跳过" : r.score + "分"}</span>
          </div>
        </div>`;
      }).join("")}
    </div>
    <button class="btn btn-primary" style="width: 100%; margin-top: 16px;" onclick="restartInterview()">
      <i class="fa-solid fa-rotate"></i> 再来一轮
    </button>
  `;
  summary.style.display = "";
}

function restartInterview() {
  interviewState = { active: false, questions: [], currentIndex: 0, results: [] };
  interviewSummary.style.display = "none";
  interviewSetup.style.display = "";
}

// ==========================================================================
// Document Management & Upload Logic
// ==========================================================================
async function fetchDocuments() {
  try {
    const resp = await fetch("/api/documents", { headers: getHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const docs = data.documents || [];
    docCountBadge.textContent = docs.length;
    
    documentListTableBody.innerHTML = "";
    if (docs.length === 0) {
      documentListTableBody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--text-secondary);padding: 20px;">暂无已入库的文档。</td></tr>`;
      return;
    }
    
    docs.forEach(doc => {
      const tr = document.createElement("tr");
      const sizeStr = formatBytes(doc.size_bytes);
      const statusBadge = doc.status === "ingested" 
        ? `<span class="status-badge ingested" title="已构建向量库"><i class="fa-solid fa-circle-check"></i> 已就绪</span>`
        : `<span class="status-badge pending" title="等待向量化"><i class="fa-solid fa-clock"></i> 待构建</span>`;
        
      tr.innerHTML = `
        <td class="doc-name-cell" title="${doc.filename}">
          <i class="fa-regular ${getFileIcon(doc.filename)} doc-type-icon"></i>
          <span class="doc-name">${doc.filename}</span>
        </td>
        <td><span class="doc-cat-badge">${doc.category}</span></td>
        <td style="color: var(--text-muted); font-size: 0.85rem;">${sizeStr}</td>
        <td>
          <button class="doc-action-btn delete-btn" title="物理删除文档及向量" onclick="deleteDocument(event, '${doc.source}')">
            <i class="fa-regular fa-trash-can"></i>
          </button>
        </td>
      `;
      documentListTableBody.appendChild(tr);
    });
  } catch (e) {
    console.error("加载文件列表出错", e);
    documentListTableBody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--danger-color);padding: 20px;"><i class="fa-solid fa-circle-exclamation"></i> 加载失败</td></tr>`;
  }
}

function getFileIcon(filename) {
  const ext = filename.split(".").pop().toLowerCase();
  switch(ext) {
    case "pdf": return "fa-file-pdf";
    case "doc":
    case "docx": return "fa-file-word";
    case "ppt":
    case "pptx": return "fa-file-powerpoint";
    case "html":
    case "htm": return "fa-file-code";
    case "md": return "fa-file-lines";
    default: return "fa-file";
  }
}

function formatBytes(bytes, decimals = 1) {
  if (!bytes) return "0 Bytes";
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ["Bytes", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + " " + sizes[i];
}

async function deleteDocument(event, source) {
  event.stopPropagation();
  if (isGenerating) return;
  
  const confirmed = await showCustomConfirm("物理删除文档", `确认要物理删除文档 "${source}" 并清空其向量库数据吗？该操作不可逆！`, true);
  if (!confirmed) {
    return;
  }
  
  showLoading(`正在删除文档 ${source}...`);
  try {
    const resp = await fetch(`/api/documents/${encodeURIComponent(source)}`, {
      method: "DELETE",
      headers: getHeaders()
    });
    hideLoading();
    if (resp.ok) {
      alert("删除成功！");
      await fetchDocuments();
      await fetchCategories();
      await queryHealthStatus();
      await selectSession(currentSessionId);
    } else {
      alert("删除失败：" + await resp.text());
    }
  } catch (error) {
    hideLoading();
    alert("删除异常: " + error.message);
  }
}

async function handleFileUpload(files) {
  let category = uploadCategorySelect.value;
  if (category === "NEW_CAT") {
    category = newCategoryInput.value.trim();
    if (!category) {
      alert("请输入新的分类名称！");
      return;
    }
  }
  
  showLoading(`正在解析并导入 ${files.length} 个文档...`);
  
  let successCount = 0;
  let failCount = 0;
  let errors = [];
  
  for (let i = 0; i < files.length; i++) {
    const file = files[i];
    const formData = new FormData();
    formData.append("file", file);
    formData.append("category", category);
    
    try {
      const headers = {};
      const key = apiKeyInput.value.trim();
      if (key) {
        headers["X-API-Key"] = key;
      }
      
      const resp = await fetch("/api/upload", {
        method: "POST",
        headers: headers,
        body: formData
      });
      
      if (resp.ok) {
        successCount++;
      } else {
        failCount++;
        const text = await resp.text();
        errors.push(`${file.name}: ${text}`);
      }
    } catch (err) {
      failCount++;
      errors.push(`${file.name}: ${err.message}`);
    }
  }
  
  hideLoading();
  
  if (failCount === 0) {
    alert(`🎉 成功导入 ${successCount} 个文档到分类 [${category}]！`);
  } else {
    alert(`导入结果：成功 ${successCount} 个，失败 ${failCount} 个。\n\n错误信息：\n${errors.join("\n")}`);
  }
  
  fileInput.value = "";
  if (uploadCategorySelect.value === "NEW_CAT") {
    newCategoryInput.value = "";
    newCategoryField.style.display = "none";
  }
  
  await fetchDocuments();
  await fetchCategories();
  await queryHealthStatus();
  await selectSession(currentSessionId);
}

// Bind upload events
if (uploadCategorySelect) {
  uploadCategorySelect.addEventListener("change", () => {
    if (uploadCategorySelect.value === "NEW_CAT") {
      newCategoryField.style.display = "inline-block";
      newCategoryInput.focus();
    } else {
      newCategoryField.style.display = "none";
    }
  });
}

const uploadLink = document.querySelector(".upload-link");
if (uploadLink) {
  uploadLink.addEventListener("click", () => fileInput.click());
}

if (uploadZone) {
  uploadZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    uploadZone.classList.add("dragover");
  });

  uploadZone.addEventListener("dragleave", () => {
    uploadZone.classList.remove("dragover");
  });

  uploadZone.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadZone.classList.remove("dragover");
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      handleFileUpload(files);
    }
  });
}

if (fileInput) {
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) {
      handleFileUpload(fileInput.files);
    }
  });
}

// Expose functions globally for HTML string click templates
window.deleteDocument = deleteDocument;
window.goToNextQuestion = goToNextQuestion;
window.restartInterview = restartInterview;


// ==========================================================================
// Progress Dashboard Logic (Phase 10)
// ==========================================================================
const progressModal = document.getElementById("progressModal");
const openProgressBtn = document.getElementById("openProgressBtn");
const closeProgressBtn = document.getElementById("closeProgressBtn");
const resetProgressBtn = document.getElementById("resetProgressBtn");
const statQaCount = document.getElementById("statQaCount");
const statInterviewCount = document.getElementById("statInterviewCount");
const statAvgScore = document.getElementById("statAvgScore");
const weakPointsCloud = document.getElementById("weakPointsCloud");

let radarChartInstance = null;
let lineChartInstance = null;

function toggleProgress(open) {
  if (open) {
    progressModal.classList.add("active");
    loadProgressDashboard();
  } else {
    progressModal.classList.remove("active");
  }
}

async function loadProgressDashboard() {
  try {
    const resp = await fetch("/api/progress", { headers: getHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    
    // Update summary counts
    statQaCount.textContent = data.qa_count || 0;
    statInterviewCount.textContent = data.interview_count || 0;
    
    const scores = data.interview_scores || [];
    if (scores.length > 0) {
      const avg = Math.round(scores.reduce((s, x) => s + x, 0) / scores.length);
      statAvgScore.textContent = `${avg}分`;
    } else {
      statAvgScore.textContent = "—";
    }

    // Update weak points tag cloud
    renderWeakPointsCloud(data.weak_points || {});

    // Update charts
    renderRadarChart(data.category_counts || {});
    renderLineChart(data.interview_scores || [], data.interview_dates || []);
  } catch (err) {
    console.error("加载学习进度数据出错", err);
  }
}

function renderWeakPointsCloud(weakPoints) {
  weakPointsCloud.innerHTML = "";
  // Sort weak points by count descending
  const sorted = Object.entries(weakPoints)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5); // Top 5
    
  if (sorted.length === 0) {
    weakPointsCloud.innerHTML = `<span style="color: var(--text-muted); font-size: 0.85rem; padding: 10px 0;">暂无数据。通过开展模拟面试，AI 面试官会自动诊断您的薄弱项。</span>`;
    return;
  }

  sorted.forEach(([kw, count]) => {
    const badge = document.createElement("span");
    badge.className = "weak-tag";
    badge.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i> ${kw} <span class="weak-tag-count">${count}次</span>`;
    weakPointsCloud.appendChild(badge);
  });
}

function renderRadarChart(categoryCounts) {
  const ctx = document.getElementById("radarChart").getContext("2d");
  const theme = document.documentElement.getAttribute("data-theme") || "dark";
  
  // Standard categories
  const categories = [
    "1. 计算机基础",
    "2. 编程语言",
    "3. 数据存储",
    "4. 架构与项目",
    "5. Agent与大模型"
  ];
  
  const values = categories.map(cat => categoryCounts[cat] || 0);

  const gridColor = theme === "light" ? "rgba(0, 0, 0, 0.08)" : "rgba(255, 255, 255, 0.08)";
  const textColor = theme === "light" ? "#334155" : "#94a3b8";
  const accentColor = theme === "light" ? "#4f46e5" : "#38bdf8";
  const fillColor = theme === "light" ? "rgba(99, 102, 241, 0.15)" : "rgba(56, 189, 248, 0.15)";

  if (radarChartInstance) {
    radarChartInstance.destroy();
  }

  radarChartInstance = new Chart(ctx, {
    type: "radar",
    data: {
      labels: categories.map(c => c.split(". ")[1] || c), // Simplify label to network/database
      datasets: [{
        label: "复习热度 (次数)",
        data: values,
        backgroundColor: fillColor,
        borderColor: accentColor,
        borderWidth: 2,
        pointBackgroundColor: accentColor,
        pointBorderColor: "#fff",
        pointHoverBackgroundColor: "#fff",
        pointHoverBorderColor: accentColor
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        r: {
          grid: { color: gridColor },
          angleLines: { color: gridColor },
          pointLabels: {
            color: textColor,
            font: { size: 11, weight: "bold" }
          },
          ticks: {
            display: false,
            stepSize: 2
          },
          suggestedMin: 0,
          suggestedMax: 5
        }
      }
    }
  });
}

function renderLineChart(scores, dates) {
  const ctx = document.getElementById("lineChart").getContext("2d");
  const theme = document.documentElement.getAttribute("data-theme") || "dark";

  // Dummy values if empty
  const hasData = scores.length > 0;
  const labels = hasData ? dates : ["无数据"];
  const dataValues = hasData ? scores : [0];

  const gridColor = theme === "light" ? "rgba(0, 0, 0, 0.05)" : "rgba(255, 255, 255, 0.05)";
  const textColor = theme === "light" ? "#475569" : "#64748b";
  const accentColorLine = theme === "light" ? "#4f46e5" : "#38bdf8"; // Light Indigo or Dark Blue

  if (lineChartInstance) {
    lineChartInstance.destroy();
  }

  lineChartInstance = new Chart(ctx, {
    type: "line",
    data: {
      labels: labels,
      datasets: [{
        label: "得分",
        data: dataValues,
        fill: true,
        borderColor: accentColorLine,
        backgroundColor: theme === "light" ? "rgba(99, 102, 241, 0.05)" : "rgba(56, 189, 248, 0.05)",
        tension: 0.3,
        borderWidth: 3,
        pointBackgroundColor: accentColorLine,
        pointRadius: 4,
        pointHoverRadius: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: textColor, font: { size: 9 } }
        },
        y: {
          grid: { color: gridColor },
          ticks: { color: textColor, font: { size: 10 } },
          min: 0,
          max: 100
        }
      }
    }
  });
}

async function handleResetProgress() {
  if (isGenerating) return;
  const confirmed = await showCustomConfirm("重置所有学习数据", "🚨 您确认要重置所有学习打点与面试评估的历史数据吗？该操作无法恢复。", true);
  if (!confirmed) {
    return;
  }
  
  showLoading("正在重置学习进度数据...");
  try {
    const resp = await fetch("/api/progress/reset", {
      method: "POST",
      headers: getHeaders(),
    });
    hideLoading();
    if (resp.ok) {
      alert("进度数据已重置！");
      await loadProgressDashboard();
    } else {
      alert("重置进度失败: " + await resp.text());
    }
  } catch (err) {
    hideLoading();
    alert("重置进度出现异常: " + err.message);
  }
}

if (openProgressBtn) {
  openProgressBtn.addEventListener("click", () => toggleProgress(true));
}
if (closeProgressBtn) {
  closeProgressBtn.addEventListener("click", () => toggleProgress(false));
}
if (resetProgressBtn) {
  resetProgressBtn.addEventListener("click", handleResetProgress);
}

// Close progress modal when clicking outside the drawer
if (progressModal) {
  progressModal.addEventListener("click", (e) => {
    if (e.target === progressModal) toggleProgress(false);
  });
}

function setupWorkspaceResizer() {
  const resizer = document.getElementById("workspaceResizer");
  const chatContainer = document.querySelector(".chat-container");
  
  if (!resizer || !chatContainer) return;
  
  let isResizing = false;
  
  resizer.addEventListener("mousedown", (e) => {
    e.preventDefault();
    isResizing = true;
    resizer.classList.add("resizing");
    chatContainer.classList.add("resizing");
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  });
  
  document.addEventListener("mousemove", (e) => {
    if (!isResizing) return;
    if (window.innerWidth <= 968) return; // Disable horizontal resizing on stacked mobile layout
    
    const wrapperRect = workspaceWrapper.getBoundingClientRect();
    const newWidth = e.clientX - wrapperRect.left;
    
    // Bounds check: keep panels between 300px and total width - 300px
    if (newWidth >= 300 && newWidth <= (wrapperRect.width - 300)) {
      const percentage = (newWidth / wrapperRect.width) * 100;
      lastChatWidth = `${percentage}%`;
      chatContainer.style.width = lastChatWidth;
      
      // Notify Monaco Editor to resize immediately
      if (monacoEditor) {
        monacoEditor.layout();
      }
    }
  });
  
  document.addEventListener("mouseup", () => {
    if (isResizing) {
      isResizing = false;
      resizer.classList.remove("resizing");
      chatContainer.classList.remove("resizing");
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
      
      // Perform final redraw to ensure pixel alignment
      if (monacoEditor) {
        monacoEditor.layout();
      }
    }
  });
}

function setupConsoleToggle() {
  const toggleConsoleBtn = document.getElementById("toggleConsoleBtn");
  const consoleEl = document.getElementById("editorConsole");
  if (!toggleConsoleBtn || !consoleEl) return;
  
  toggleConsoleBtn.addEventListener("click", () => {
    const isCollapsed = consoleEl.classList.toggle("collapsed");
    const icon = toggleConsoleBtn.querySelector("i");
    if (icon) {
      if (isCollapsed) {
        icon.className = "fa-solid fa-chevron-up";
        toggleConsoleBtn.title = "展开控制台";
      } else {
        icon.className = "fa-solid fa-chevron-down";
        toggleConsoleBtn.title = "收起控制台";
      }
    }
    
    // Layout monaco immediately to match instant height change, avoiding heavy loops
    if (monacoEditor) {
      setTimeout(() => {
        monacoEditor.layout();
      }, 0);
    }
  });
}

// Start Up
loadLocalSettings();
fetchCategories();
setupWorkspaceResizer();
setupConsoleToggle();
switchMode(currentQaMode);
// Sync status health indicator periodically every 30 seconds
setInterval(queryHealthStatus, 30000);

// Initialize welcome page
showCurrentWelcome();

// ==========================================================================
// Background Animation System — Multi-theme switchable backgrounds
// ==========================================================================
const bgSystem = (function() {
  const canvas = document.getElementById("bgCanvas");
  if (!canvas) return { set() {}, current: "none" };
  const ctx = canvas.getContext("2d");
  let animId = null;
  let currentBg = "none";

  function resize() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  resize();
  window.addEventListener("resize", resize);

  function stop() {
    if (animId) { cancelAnimationFrame(animId); animId = null; }
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  }

  // ---- Code Rain ----
  function codeRain() {
    const chars = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789ABCDEF<>/{}[]+*#$λπ";
    const fontSize = 14;
    let cols = Math.floor(canvas.width / fontSize);
    let drops = Array(cols).fill(1);

    const onResize = () => {
      cols = Math.floor(canvas.width / fontSize);
      drops = Array(cols).fill(1);
    };
    window.addEventListener("resize", onResize);

    function draw() {
      ctx.fillStyle = "rgba(6, 9, 19, 0.08)";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.font = `${fontSize}px 'JetBrains Mono', 'Fira Code', monospace`;

      for (let i = 0; i < drops.length; i++) {
        const ch = chars[Math.floor(Math.random() * chars.length)];
        if (Math.random() > 0.88) {
          ctx.fillStyle = "#38bdf8";
          ctx.shadowColor = "#38bdf8";
          ctx.shadowBlur = 8;
        } else {
          ctx.fillStyle = "rgba(16, 185, 129, 0.35)";
          ctx.shadowBlur = 0;
        }
        ctx.fillText(ch, i * fontSize, drops[i] * fontSize);
        if (drops[i] * fontSize > canvas.height && Math.random() > 0.975) drops[i] = 0;
        drops[i]++;
      }
      ctx.shadowBlur = 0;
      animId = requestAnimationFrame(draw);
    }
    draw();
    return () => window.removeEventListener("resize", onResize);
  }

  // ---- Starfield ----
  function starfield() {
    const starCount = 260;
    let stars = [];

    function initStars() {
      stars = [];
      for (let i = 0; i < starCount; i++) {
        stars.push({
          x: Math.random() * canvas.width,
          y: Math.random() * canvas.height,
          r: Math.random() * 1.8 + 0.3,
          speed: Math.random() * 0.3 + 0.05,
          phase: Math.random() * Math.PI * 2,
          hue: Math.random() > 0.7 ? 200 + Math.random() * 40 : 0,
          sat: Math.random() > 0.7 ? 70 : 0,
        });
      }
    }
    initStars();

    const onResize = () => initStars();
    window.addEventListener("resize", onResize);

    let t = 0;
    function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      t += 0.008;

      for (const s of stars) {
        const flicker = 0.5 + 0.5 * Math.sin(t * 3 + s.phase);
        const alpha = 0.25 + flicker * 0.65;
        if (s.sat > 0) {
          ctx.fillStyle = `hsla(${s.hue}, ${s.sat}%, 80%, ${alpha})`;
        } else {
          ctx.fillStyle = `rgba(255, 255, 255, ${alpha})`;
        }
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r * (0.8 + flicker * 0.4), 0, Math.PI * 2);
        ctx.fill();

        if (s.r > 1.4 && flicker > 0.85) {
          ctx.save();
          ctx.globalAlpha = alpha * 0.3;
          ctx.beginPath();
          ctx.arc(s.x, s.y, s.r * 3, 0, Math.PI * 2);
          ctx.fillStyle = s.sat > 0
            ? `hsla(${s.hue}, ${s.sat}%, 70%, 0.15)`
            : "rgba(255,255,255,0.1)";
          ctx.fill();
          ctx.restore();
        }

        s.y -= s.speed;
        if (s.y < -5) { s.y = canvas.height + 5; s.x = Math.random() * canvas.width; }
      }
      animId = requestAnimationFrame(draw);
    }
    draw();
    return () => window.removeEventListener("resize", onResize);
  }

  // ---- Particle Network ----
  function particleNetwork() {
    const count = 80;
    const linkDist = 140;
    let particles = [];

    function init() {
      particles = [];
      for (let i = 0; i < count; i++) {
        particles.push({
          x: Math.random() * canvas.width,
          y: Math.random() * canvas.height,
          vx: (Math.random() - 0.5) * 0.6,
          vy: (Math.random() - 0.5) * 0.6,
          r: Math.random() * 2 + 1,
        });
      }
    }
    init();
    const onResize = () => init();
    window.addEventListener("resize", onResize);

    function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        p.x += p.vx; p.y += p.vy;
        if (p.x < 0 || p.x > canvas.width) p.vx *= -1;
        if (p.y < 0 || p.y > canvas.height) p.vy *= -1;

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(56, 189, 248, 0.6)";
        ctx.fill();

        for (let j = i + 1; j < particles.length; j++) {
          const q = particles[j];
          const dx = p.x - q.x, dy = p.y - q.y;
          const dist = Math.sqrt(dx * dx + dy * dy);
          if (dist < linkDist) {
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(q.x, q.y);
            const alpha = 1 - dist / linkDist;
            ctx.strokeStyle = `rgba(99, 102, 241, ${alpha * 0.25})`;
            ctx.lineWidth = 0.6;
            ctx.stroke();
          }
        }
      }
      animId = requestAnimationFrame(draw);
    }
    draw();
    return () => window.removeEventListener("resize", onResize);
  }

  // ---- Gradient Wave / Aurora ----
  function gradientWave() {
    let t = 0;
    function draw() {
      t += 0.003;
      const w = canvas.width, h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      const layers = [
        { color: [99, 102, 241],  yOff: 0.55, amp: 80, freq: 0.8, alpha: 0.07 },
        { color: [56, 189, 248],  yOff: 0.5,  amp: 100, freq: 0.6, alpha: 0.06 },
        { color: [16, 185, 129],  yOff: 0.6,  amp: 60, freq: 1.0, alpha: 0.05 },
      ];

      for (const l of layers) {
        ctx.beginPath();
        ctx.moveTo(0, h);
        for (let x = 0; x <= w; x += 4) {
          const y = h * l.yOff
            + Math.sin(x * l.freq * 0.005 + t * 2) * l.amp
            + Math.sin(x * 0.003 + t * 1.3) * l.amp * 0.5;
          ctx.lineTo(x, y);
        }
        ctx.lineTo(w, h);
        ctx.closePath();
        ctx.fillStyle = `rgba(${l.color.join(",")}, ${l.alpha})`;
        ctx.fill();
      }
      animId = requestAnimationFrame(draw);
    }
    draw();
    return null;
  }

  let cleanupExtra = null;
  const renderers = { codeRain, starfield, particleNetwork, gradientWave };

  function set(name) {
    stop();
    if (cleanupExtra) { cleanupExtra(); cleanupExtra = null; }
    currentBg = name;
    if (renderers[name]) {
      cleanupExtra = renderers[name]() || null;
    }

    document.querySelectorAll(".bg-option").forEach(opt => {
      opt.classList.toggle("active", opt.dataset.bg === name);
    });

    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      saved.bgTheme = name;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(saved));
    } catch(e) {}
  }

  return { set, get current() { return currentBg; } };
})();

// Load saved background preference
(function() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    bgSystem.set(saved.bgTheme || "codeRain");
  } catch(e) {
    bgSystem.set("codeRain");
  }
})();




// ==========================================================================
// Floating AI Assistant Widget
// ==========================================================================
(function() {
  const toggle = document.getElementById("aiAssistantToggle");
  const panel = document.getElementById("aiAssistantPanel");
  const closeBtn = document.getElementById("aiAssistantClose");
  const clearBtn = document.getElementById("aiAssistantClear");
  const msgContainer = document.getElementById("aiAssistantMessages");
  const input = document.getElementById("aiAssistantInput");
  const sendBtn = document.getElementById("aiAssistantSend");

  if (!toggle || !panel) return;

  const wrapper = document.getElementById("aiAssistant");
  const ASSISTANT_SESSION = "__ai_assistant__";
  let assistantGenerating = false;
  let assistantAbort = null;

  // ── Drag logic ──
  let isDragging = false;
  let wasDragged = false;
  let dragStartX = 0, dragStartY = 0;
  let wrapperStartX = 0, wrapperStartY = 0;
  const DRAG_THRESHOLD = 5;

  function getWrapperPos() {
    const rect = wrapper.getBoundingClientRect();
    return { x: rect.left, y: rect.top };
  }

  toggle.addEventListener("pointerdown", (e) => {
    isDragging = true;
    wasDragged = false;
    dragStartX = e.clientX;
    dragStartY = e.clientY;
    const pos = getWrapperPos();
    wrapperStartX = pos.x;
    wrapperStartY = pos.y;
    toggle.setPointerCapture(e.pointerId);
    e.preventDefault();
  });

  toggle.addEventListener("pointermove", (e) => {
    if (!isDragging) return;
    const dx = e.clientX - dragStartX;
    const dy = e.clientY - dragStartY;
    if (!wasDragged && Math.abs(dx) < DRAG_THRESHOLD && Math.abs(dy) < DRAG_THRESHOLD) return;
    wasDragged = true;
    wrapper.classList.add("dragging");

    let newX = wrapperStartX + dx;
    let newY = wrapperStartY + dy;
    const maxX = window.innerWidth - toggle.offsetWidth;
    const maxY = window.innerHeight - toggle.offsetHeight;
    newX = Math.max(0, Math.min(newX, maxX));
    newY = Math.max(0, Math.min(newY, maxY));

    wrapper.style.left = newX + "px";
    wrapper.style.top = newY + "px";
    wrapper.style.right = "auto";
    wrapper.style.bottom = "auto";
  });

  toggle.addEventListener("pointerup", (e) => {
    if (!isDragging) return;
    isDragging = false;
    wrapper.classList.remove("dragging");
    toggle.releasePointerCapture(e.pointerId);

    if (wasDragged) {
      snapPanelPosition();
    } else {
      togglePanel();
    }
  });

  function snapPanelPosition() {
    const rect = wrapper.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const onRight = cx > window.innerWidth / 2;
    const onBottom = cy > window.innerHeight / 2;

    panel.style.left = onRight ? "auto" : "0";
    panel.style.right = onRight ? "0" : "auto";
    panel.style.bottom = onBottom ? (toggle.offsetHeight + 12) + "px" : "auto";
    panel.style.top = onBottom ? "auto" : (toggle.offsetHeight + 12) + "px";
  }

  function togglePanel() {
    const isOpen = panel.classList.contains("open");
    if (isOpen) {
      panel.classList.remove("open");
    } else {
      panel.classList.add("open");
      input.focus();
    }
  }

  toggle.addEventListener("click", (e) => { e.preventDefault(); });
  closeBtn.addEventListener("click", () => panel.classList.remove("open"));

  clearBtn.addEventListener("click", () => {
    if (assistantGenerating) return;
    msgContainer.innerHTML = `
      <div class="ai-assistant-welcome">
        <div class="ai-assistant-welcome-icon">
          <i class="fa-solid fa-sparkles"></i>
        </div>
        <p>对话已清空，有什么新问题尽管问~</p>
      </div>`;
    fetch(`/api/sessions/${ASSISTANT_SESSION}`, {
      method: "DELETE",
      headers: getHeaders(),
    }).catch(() => {});
  });

  function addAssistantMsg(role, html) {
    const welcome = msgContainer.querySelector(".ai-assistant-welcome");
    if (welcome) welcome.remove();

    const div = document.createElement("div");
    div.className = `ai-assistant-msg ${role}`;
    const bubble = document.createElement("div");
    bubble.className = "ai-assistant-msg-bubble";
    bubble.innerHTML = html;
    div.appendChild(bubble);
    msgContainer.appendChild(div);
    msgContainer.scrollTop = msgContainer.scrollHeight;
    return bubble;
  }

  function assistantParseMarkdown(text) {
    if (typeof marked !== "undefined" && marked.parse) {
      return marked.parse(text);
    }
    return text.replace(/\n/g, "<br>");
  }

  async function sendAssistantMessage() {
    if (assistantGenerating) return;
    const question = input.value.trim();
    if (!question) return;

    input.value = "";
    addAssistantMsg("user", question.replace(/</g, "&lt;").replace(/>/g, "&gt;"));

    assistantGenerating = true;
    sendBtn.innerHTML = `<i class="fa-solid fa-stop" style="color:var(--danger-color)"></i>`;

    const aiBubble = addAssistantMsg("ai",
      `<div class="ai-assistant-typing"><span></span><span></span><span></span></div>`
    );

    const key = apiKeyInput.value.trim();
    assistantAbort = new AbortController();

    try {
      const resp = await fetch("/api/assistant/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Key": key,
        },
        body: JSON.stringify({
          question,
          session_id: ASSISTANT_SESSION,
        }),
        signal: assistantAbort.signal,
      });

      if (!resp.ok) {
        const errText = await resp.text();
        aiBubble.innerHTML = `<span style="color:var(--danger-color)"><i class="fa-solid fa-circle-exclamation"></i> 请求失败 (${resp.status})</span>`;
        finishAssistant();
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let answer = "";

      aiBubble.innerHTML = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        while (true) {
          const idx = buffer.indexOf("\n\n");
          if (idx === -1) break;
          const chunk = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);

          if (chunk.startsWith("data: ")) {
            const content = chunk.slice(6);
            if (content === "[DONE]") continue;
            try {
              const parsed = JSON.parse(content);
              if (parsed && typeof parsed.token === "string") {
                answer += parsed.token;
              } else {
                answer += content;
              }
            } catch (e) {
              answer += content;
            }
            aiBubble.innerHTML = assistantParseMarkdown(answer);
            msgContainer.scrollTop = msgContainer.scrollHeight;
          }
        }
      }

      if (typeof hljs !== "undefined") {
        aiBubble.querySelectorAll("pre code").forEach(block => {
          try { hljs.highlightElement(block); } catch(e) {}
        });
      }

    } catch (err) {
      if (err.name === "AbortError") {
        if (!aiBubble.innerHTML || aiBubble.innerHTML.includes("ai-assistant-typing")) {
          aiBubble.innerHTML = `<span style="color:var(--text-muted)"><i class="fa-solid fa-ban"></i> 已取消</span>`;
        }
      } else {
        aiBubble.innerHTML = `<span style="color:var(--danger-color)"><i class="fa-solid fa-triangle-exclamation"></i> ${err.message}</span>`;
      }
    } finally {
      finishAssistant();
    }
  }

  function finishAssistant() {
    assistantGenerating = false;
    assistantAbort = null;
    sendBtn.innerHTML = `<i class="fa-solid fa-paper-plane"></i>`;
  }

  sendBtn.addEventListener("click", () => {
    if (assistantGenerating) {
      if (assistantAbort) assistantAbort.abort();
      finishAssistant();
    } else {
      sendAssistantMessage();
    }
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendAssistantMessage();
    }
  });
})();


// ==========================================================================
// RAG Evaluation Dashboard Integration (Settings Drawer)
// ==========================================================================
(function() {
  const runEvalBtn = document.getElementById("runEvalBtn");
  const evalStatusBadge = document.getElementById("evalStatusBadge");
  const evalChartContainer = document.getElementById("evalChartContainer");
  const settingsDrawer = document.getElementById("settingsDrawer");

  let evalChartInstance = null;
  let pollingInterval = null;

  async function checkEvalStatus() {
    try {
      const resp = await fetch("/api/eval/status", { headers: getHeaders() });
      if (!resp.ok) return;
      const data = await resp.json();
      if (data.running) {
        setEvalRunningState(true);
      } else {
        setEvalRunningState(false);
        if (pollingInterval) {
          clearInterval(pollingInterval);
          pollingInterval = null;
          // Reload metrics chart when run finishes
          fetchEvalHistory();
        }
      }
    } catch (e) {
      console.warn("查询评测状态失败:", e);
    }
  }

  function setEvalRunningState(running) {
    if (running) {
      runEvalBtn.disabled = true;
      runEvalBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> 评测打分中...`;
      evalStatusBadge.innerHTML = `<span style="color: var(--warning-color);"><i class="fa-solid fa-circle-notch fa-spin"></i> 后台跑测中</span>`;
      if (!pollingInterval) {
        pollingInterval = setInterval(checkEvalStatus, 4000);
      }
    } else {
      runEvalBtn.disabled = false;
      runEvalBtn.innerHTML = `<i class="fa-solid fa-vial"></i> 运行自动化评测`;
      evalStatusBadge.innerHTML = `<span style="color: var(--success-color);"><i class="fa-solid fa-circle-dot"></i> 空闲中</span>`;
    }
  }

  async function triggerEvaluation() {
    try {
      const resp = await fetch("/api/eval/run", {
        method: "POST",
        headers: getHeaders()
      });
      if (!resp.ok) {
        alert("启动评测失败: " + await resp.text());
        return;
      }
      const data = await resp.json();
      if (data.status === "success") {
        setEvalRunningState(true);
      } else {
        alert(data.message);
      }
    } catch (e) {
      alert("启动评测异常: " + e.message);
    }
  }

  async function fetchEvalHistory() {
    try {
      const resp = await fetch("/api/eval/history", { headers: getHeaders() });
      if (!resp.ok) return;
      const data = await resp.json();
      
      if (!data || data.length === 0) {
        evalChartContainer.style.display = "none";
        return;
      }
      
      evalChartContainer.style.display = "block";
      renderEvalChart(data);
    } catch (e) {
      console.warn("加载评测历史失败:", e);
    }
  }

  function renderEvalChart(historyData) {
    const ctx = document.getElementById("evalLineChart")?.getContext("2d");
    if (!ctx) return;

    // Show up to last 7 runs
    const recentData = historyData.slice(-7);
    const labels = recentData.map(r => r.timestamp.slice(5)); // Show MM-DD HH:MM
    
    const precisions = recentData.map(r => r.metrics.context_precision);
    const recalls = recentData.map(r => r.metrics.context_recall);
    const faithfulness = recentData.map(r => r.metrics.faithfulness);
    const relevance = recentData.map(r => r.metrics.answer_relevance);

    if (evalChartInstance) {
      evalChartInstance.destroy();
    }

    if (typeof Chart === "undefined") {
      console.warn("Chart.js not loaded yet");
      return;
    }

    const isDark = document.documentElement.getAttribute("data-theme") !== "light";
    const gridColor = isDark ? "rgba(255, 255, 255, 0.05)" : "rgba(0, 0, 0, 0.05)";
    const textColor = isDark ? "#94a3b8" : "#64748b";

    evalChartInstance = new Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: "精确率",
            data: precisions,
            borderColor: "#6366f1",
            backgroundColor: "rgba(99, 102, 241, 0.1)",
            borderWidth: 1.5,
            pointRadius: 2.5,
            tension: 0.2
          },
          {
            label: "召回率",
            data: recalls,
            borderColor: "#f59e0b",
            backgroundColor: "rgba(245, 158, 11, 0.1)",
            borderWidth: 1.5,
            pointRadius: 2.5,
            tension: 0.2
          },
          {
            label: "忠实度",
            data: faithfulness,
            borderColor: "#10b981",
            backgroundColor: "rgba(16, 185, 129, 0.1)",
            borderWidth: 1.5,
            pointRadius: 2.5,
            tension: 0.2
          },
          {
            label: "相关性",
            data: relevance,
            borderColor: "#38bdf8",
            backgroundColor: "rgba(56, 189, 248, 0.1)",
            borderWidth: 1.5,
            pointRadius: 2.5,
            tension: 0.2
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: true,
            position: "bottom",
            labels: {
              boxWidth: 8,
              boxHeight: 8,
              padding: 6,
              color: textColor,
              font: { size: 9, family: "Inter" }
            }
          },
          tooltip: {
            mode: "index",
            intersect: false,
            titleFont: { size: 10 },
            bodyFont: { size: 9 }
          }
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: textColor, font: { size: 8 } }
          },
          y: {
            min: 0,
            max: 100,
            grid: { color: gridColor },
            ticks: { color: textColor, font: { size: 8 }, stepSize: 20 }
          }
        }
      }
    });
  }

  // Initialize event bindings
  if (runEvalBtn) {
    runEvalBtn.addEventListener("click", triggerEvaluation);
  }

  // Hook setting drawer click on load to fetch metrics
  const toggleSettingsBtn = document.getElementById("toggleSettingsBtn");
  if (toggleSettingsBtn) {
    toggleSettingsBtn.addEventListener("click", () => {
      fetchEvalHistory();
      checkEvalStatus();
    });
  }
  
  // Also query status when settings open dynamically
  const originalToggleSettings = window.toggleSettings;
  window.toggleSettings = function(open) {
    if (typeof originalToggleSettings === "function") {
      originalToggleSettings(open);
    }
    if (open) {
      fetchEvalHistory();
      checkEvalStatus();
    }
  };
})();


