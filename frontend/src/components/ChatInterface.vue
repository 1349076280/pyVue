<template>
  <div class="chat-container">
    <div class="chat-header">
      <h1>🤖 多智能体对话系统</h1>
      <p class="subtitle">支持多个AI智能体协作回答您的问题</p>
    </div>

    <div class="agents-panel">
      <div class="panel-block">
        <div class="panel-header">
          <span>智能体</span>
          <div class="panel-nav">
            <button class="nav-btn" @click="scrollPanel(agentsListRef, -1)">
              ‹
            </button>
            <button class="nav-btn" @click="scrollPanel(agentsListRef, 1)">
              ›
            </button>
          </div>
        </div>
        <div class="chips-row" ref="agentsListRef">
          <div
            class="agent-card"
            v-for="agent in baseAgents"
            :key="agent.id"
            :title="getAgentDesc(agent.id)"
            :class="{
              active: activeAgents.includes(agent.id),
              processing: currentAgent === agent.id,
            }">
            <span class="agent-icon">{{ agent.icon }}</span>
            <span class="agent-name">{{ agent.name }}</span>
            <span
              v-if="currentAgent === agent.id"
              class="processing-dot"></span>
          </div>
        </div>
      </div>

      <div class="panel-block">
        <div class="panel-header">
          <span>技能</span>
          <div class="panel-nav">
            <button class="nav-btn" @click="scrollPanel(skillsListRef, -1)">
              ‹
            </button>
            <button class="nav-btn" @click="scrollPanel(skillsListRef, 1)">
              ›
            </button>
          </div>
        </div>
        <div class="chips-row" ref="skillsListRef">
          <div
            class="agent-card skill-card"
            v-for="agent in skillAgents"
            :key="agent.id"
            :title="getAgentDesc(agent.id)"
            :class="{
              active: activeAgents.includes(agent.id),
              processing: currentAgent === agent.id,
            }">
            <span class="agent-icon">{{ agent.icon }}</span>
            <span class="agent-name">{{ agent.name }}</span>
            <span
              v-if="currentAgent === agent.id"
              class="processing-dot"></span>
          </div>
        </div>
      </div>
    </div>

    <!-- RAG 知识库上传区域 -->
    <div class="knowledge-upload-area">
      <div class="upload-section">
        <h3>📚 知识库管理</h3>
        <div class="upload-controls">
          <input
            type="file"
            ref="fileInput"
            @change="handleFileUpload"
            accept=".txt,.md,.pdf,.docx"
            multiple
            style="display: none" />
          <button @click="selectFile" class="upload-btn">
            <span>📁 上传文档</span>
          </button>
          <button @click="clearKnowledge" class="clear-btn">
            <span>🗑️ 清空知识库</span>
          </button>
        </div>
        <div
          v-if="uploadStatus"
          class="upload-status"
          :class="uploadStatus.type">
          {{ uploadStatus.message }}
        </div>
      </div>
    </div>

    <div class="chat-messages" ref="messagesContainer">
      <div
        v-for="(msg, index) in messages"
        :key="index"
        :class="['message', msg.role]">
        <div class="message-header" v-if="msg.role === 'assistant'">
          <span
            class="agent-badge"
            :style="{ background: getAgentColor(msg.agent) }">
            {{ getAgentIcon(msg.agent) }} {{ getAgentName(msg.agent) }}
          </span>
        </div>
        <div class="message-content" v-html="formatMessage(msg.content)"></div>
        <span v-if="msg.streaming" class="cursor-blink">|</span>
        <div
          v-if="
            msg.role === 'assistant' &&
            msg.agent === 'guide' &&
            msg.kind === 'guide' &&
            Array.isArray(msg.options) &&
            msg.options.length
          "
          class="guide-actions">
          <div v-if="msg.selectedLabel" class="guide-selected">
            已选择：{{ msg.selectedLabel }}
          </div>
          <button
            v-for="opt in msg.options"
            :key="opt.id || opt.label"
            class="guide-option-btn"
            :disabled="loading || msg.optionsDisabled"
            @click="chooseGuideOption(opt, index)">
            {{ opt.label }}
          </button>
          <button
            class="guide-skip-btn"
            :disabled="loading || msg.optionsDisabled"
            @click="skipGuideAndGenerate(index)">
            跳过引导，直接生成
          </button>
        </div>
      </div>

      <div
        v-if="loading && !streamingMessage"
        class="message assistant loading">
        <div class="typing-indicator">
          <span></span>
          <span></span>
          <span></span>
        </div>
        <span class="loading-text">{{ loadingText }}</span>
      </div>
    </div>

    <div class="chat-controls">
      <div
        class="control-group"
        title="开启后模型会进行深思熟虑，关闭则快速输出">
        <label class="switch">
          <input type="checkbox" v-model="enableDeepThinking" />
          <span class="slider round"></span>
        </label>
        <span class="label-text">🧠 深度思考</span>
      </div>
      <div class="control-group" title="开启后模型会检索知识库内容">
        <label class="switch">
          <input type="checkbox" v-model="enableRag" />
          <span class="slider round"></span>
        </label>
        <span class="label-text">📚 使用知识库</span>
      </div>
    </div>

    <div class="chat-input-area">
      <div v-if="intent || isCheckingIntent" class="intent-display">
        <span class="intent-label">当前意图:</span>
        <span v-if="isCheckingIntent" class="intent-loading">正在分析...</span>
        <span v-else class="intent-value">{{ intent }}</span>
      </div>
      <textarea
        ref="inputTextarea"
        v-model="userInput"
        @input="adjustTextareaHeight"
        @keydown.enter.exact.prevent="sendMessage"
        placeholder="输入您的问题，按 Enter 发送..."
        :disabled="loading || isGuidedMode"
        rows="1"></textarea>
      <button
        class="secondary"
        @click="triggerImageUpload"
        title="上传图片 (多模态演示)"
        :disabled="loading">
        📷
      </button>
      <input
        type="file"
        ref="imageInput"
        accept="image/*"
        style="display: none"
        @change="handleImageUpload" />
      <button
        class="secondary"
        @click="summarizePreferencesAndDecision"
        :disabled="loading || messages.length < 2">
        整理偏好/决策
      </button>
      <button
        @click="sendMessage"
        :disabled="loading || isGuidedMode || !userInput.trim()">
        <span v-if="!loading">发送</span>
        <span v-else>处理中...</span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, onMounted, watch, computed } from "vue";

const userInput = ref("");
const messages = ref([]);
const loading = ref(false);
const intent = ref("");
const isCheckingIntent = ref(false);
const messagesContainer = ref(null);
const activeAgents = ref([]);
const currentAgent = ref(null);
const streamingMessage = ref(null);
const loadingText = ref("智能体正在协作处理中...");
const fileInput = ref(null);
const uploadStatus = ref(null);
const enableDeepThinking = ref(true);
const enableRag = ref(true);
const currentRequestId = ref("");
const streamLastEventAt = ref(0);
let intentRequestSeq = 0;
let intentAbortController = null;

const collectedInfo = ref("");
const isGuidedMode = ref(false);
const lastGuideQuestion = ref("");
const pendingGuidePatch = ref("");
const inputTextarea = ref(null);
const imageInput = ref(null);

const triggerImageUpload = () => {
  imageInput.value.click();
};

const handleImageUpload = (event) => {
  const file = event.target.files[0];
  if (file) {
    userInput.value += `\n[已上传图片: ${file.name}] (多模态分析暂未完全实装，仅作演示)`;
    // 这里可以添加实际的图片上传逻辑，将图片转为 base64 发送给后端
  }
};

const agents = ref([
  { id: "coordinator", name: "协调员", icon: "🎯" },
  { id: "extractor", name: "抽取器", icon: "🧩" },
  { id: "rag", name: "检索员", icon: "📚" },
  { id: "reasoner", name: "推理者", icon: "🧠" },
  { id: "researcher", name: "研究员", icon: "🔍" },
  { id: "analyst", name: "分析师", icon: "📊" },
  { id: "writer", name: "撰稿人", icon: "✍️" },
  { id: "guide", name: "引导者", icon: "🧭" },
]);
const baseAgents = computed(() =>
  agents.value.filter((a) => !String(a.id).startsWith("skill:")),
);
const skillAgents = computed(() =>
  agents.value.filter((a) => String(a.id).startsWith("skill:")),
);
const agentsListRef = ref(null);
const skillsListRef = ref(null);

const agentColors = {
  rag: "#8B5CF6",
  reasoner: "#E91E63",
  researcher: "#4CAF50",
  analyst: "#2196F3",
  writer: "#FF9800",
  coordinator: "#9C27B0",
  extractor: "#0EA5E9",
  guide: "#FF5722",
  system: "#607D8B",
};

const getAgentColor = (agentId) => agentColors[agentId] || "#607D8B";
const getAgentIcon = (agentId) => {
  const agent = agents.value.find((a) => a.id === agentId);
  return agent ? agent.icon : "🤖";
};
const getAgentName = (agentId) => {
  const agent = agents.value.find((a) => a.id === agentId);
  return agent ? agent.name : agentId;
};
const baseAgentDescMap = {
  coordinator: "负责任务分配与整合",
  extractor: "结构化抽取意图/实体/约束",
  rag: "知识库检索与编排",
  reasoner: "深度思考与逻辑推理",
  researcher: "信息收集与研究",
  analyst: "深度分析与洞察",
  writer: "生成最终回答",
  guide: "选项式引导补充信息",
};
const getAgentDesc = (agentId) => {
  const agent = agents.value.find((a) => a.id === agentId);
  if (!agent) return "";
  return agent.description || baseAgentDescMap[agent.id] || "";
};

const scrollPanel = (refEl, dir = 1) => {
  const el = refEl?.value;
  if (!el) return;
  el.scrollBy({ left: dir * 240, behavior: "smooth" });
};

const mergeAgents = (items) => {
  if (!Array.isArray(items) || items.length === 0) return;
  for (const item of items) {
    const id = item?.id;
    if (!id) continue;
    if (agents.value.some((a) => a.id === id)) continue;
    agents.value.push({
      id,
      name: item?.name || id,
      icon: item?.icon || "🛠️",
      description: item?.description || "",
    });
  }
};

const loadSkills = async () => {
  try {
    const resp = await fetch("/api/skills");
    if (!resp.ok) return;
    const data = await resp.json();
    mergeAgents(data?.skills || []);
  } catch (e) {
    console.warn("加载技能失败:", e);
  }
};

// 防抖函数
const debounce = (fn, delay) => {
  let timeoutId;
  return (...args) => {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => fn(...args), delay);
  };
};

const checkIntent = async (text) => {
  if (!text || !text.trim()) {
    intent.value = "";
    return;
  }

  isCheckingIntent.value = true;
  try {
    intentRequestSeq += 1;
    const seq = intentRequestSeq;
    if (intentAbortController) {
      intentAbortController.abort();
    }
    intentAbortController = new AbortController();
    const reqId =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`;

    const response = await fetch("/api/intent", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Request-Id": reqId,
      },
      body: JSON.stringify({ text: text }),
      signal: intentAbortController.signal,
    });
    if (response.ok) {
      const data = await response.json();
      if (seq === intentRequestSeq) {
        intent.value = data.intent || "";
      }
    }
  } catch (error) {
    if (error?.name !== "AbortError") {
      console.error("Failed to check intent:", error);
    }
  } finally {
    isCheckingIntent.value = false;
  }
};
//  FIXME: 当请求有多个的时候 返回时间不一致会出现bug
const debouncedCheckIntent = debounce((newVal) => {
  checkIntent(newVal);
}, 800);

watch(userInput, (newVal) => {
  if (!newVal.trim()) {
    intent.value = "";
    return;
  }
  debouncedCheckIntent(newVal);
});

const adjustTextareaHeight = async () => {
  await nextTick();
  const el = inputTextarea.value;
  if (!el) return;

  const style = window.getComputedStyle(el);
  const fontSize = parseFloat(style.fontSize || "16") || 16;

  let lineHeight = parseFloat(style.lineHeight || "");
  if (!Number.isFinite(lineHeight)) {
    lineHeight = Math.round(fontSize * 1.4);
  }

  const paddingTop = parseFloat(style.paddingTop || "0") || 0;
  const paddingBottom = parseFloat(style.paddingBottom || "0") || 0;
  const maxHeight = lineHeight * 5 + paddingTop + paddingBottom;

  el.style.height = "auto";
  const nextHeight = Math.min(el.scrollHeight, maxHeight);
  el.style.height = `${nextHeight}px`;
  el.style.overflowY = el.scrollHeight > maxHeight ? "auto" : "hidden";
};

watch(userInput, () => {
  adjustTextareaHeight();
});

const formatMessage = (content) => {
  // AI 直接输出 HTML，无需转换
  return content || "";
};

const escapeHtml = (text) => {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
};

const attachGuideOptionsToLastMessage = (payload) => {
  const prompt = payload?.prompt || "请选择一个选项继续：";
  const options = Array.isArray(payload?.options) ? payload.options : [];
  let idx = -1;
  for (let i = messages.value.length - 1; i >= 0; i--) {
    const m = messages.value[i];
    if (m && m.role === "assistant" && m.agent === "guide") {
      idx = i;
      break;
    }
  }

  const content = `<div class="guide-bubble"><div class="guide-bubble-title">🧭 需求引导</div><div class="guide-bubble-text">${escapeHtml(
    prompt,
  )}</div></div>`;
  if (idx >= 0) {
    messages.value[idx].content = content;
    messages.value[idx].kind = "guide";
    messages.value[idx].options = options;
    messages.value[idx].optionsDisabled = false;
    messages.value[idx].selectedLabel = "";
  } else {
    messages.value.push({
      role: "assistant",
      agent: "guide",
      content,
      kind: "guide",
      options,
      optionsDisabled: false,
      selectedLabel: "",
    });
  }

  lastGuideQuestion.value = prompt;
  scrollToBottom();
};

const toPlainText = (content) => {
  const text = String(content ?? "");
  return text
    .replace(/<script[\s\S]*?>[\s\S]*?<\/script>/gi, " ")
    .replace(/<style[\s\S]*?>[\s\S]*?<\/style>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
};

const buildTranscript = (maxMessages = 16) => {
  const picked = messages.value
    .filter((m) => m && typeof m.content === "string")
    .slice(-maxMessages);

  return picked
    .map((m) => {
      const role = m.role === "user" ? "用户" : "助手";
      const agent = m.role === "assistant" ? `(${m.agent || "assistant"})` : "";
      const content = toPlainText(m.content);
      return `${role}${agent}: ${content}`;
    })
    .filter(Boolean)
    .join("\n");
};

const scrollToBottom = async () => {
  await nextTick();
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
  }
};

const handleEvent = (type, data) => {
  streamLastEventAt.value = Date.now();
  if (type === "agent_start") {
    currentAgent.value = data.agent;
    loadingText.value =
      data.message || `${getAgentName(data.agent)}正在处理...`;

    if (data.agent !== "coordinator") {
      activeAgents.value.push(data.agent);
      streamingMessage.value = {
        role: "assistant",
        agent: data.agent,
        content: "",
        streaming: true,
      };
      messages.value.push(streamingMessage.value);
      scrollToBottom();
    }
  } else if (type === "agent_chunk") {
    if (streamingMessage.value && streamingMessage.value.agent === data.agent) {
      streamingMessage.value.content += data.chunk;
      scrollToBottom();
      console.log(
        streamingMessage.value,
        messages.value,
        "messages.valuemessages.value",
      );
    }
  } else if (type === "agent_end") {
    if (streamingMessage.value && streamingMessage.value.agent === data.agent) {
      streamingMessage.value.streaming = false;
      streamingMessage.value = null;
    }
    if (data.agent === currentAgent.value) {
      currentAgent.value = null;
    }
  } else if (type === "workflow_end") {
    console.log("工作流完成", data);
    if (data.message === "guided") {
      isGuidedMode.value = true;
      attachGuideOptionsToLastMessage(data.payload || {});
    } else {
      isGuidedMode.value = false;
      collectedInfo.value = ""; // 任务完成，清空上下文
    }
    loading.value = false;
    currentAgent.value = null;
    streamingMessage.value = null;
    scrollToBottom();
  } else if (type === "meta") {
    if (data?.request_id) {
      currentRequestId.value = data.request_id;
    }
  } else if (type === "heartbeat") {
    return;
  } else if (type === "error") {
    console.error("Backend error:", data);
    messages.value.push({
      role: "assistant",
      agent: "system",
      content: `系统错误: ${data.message || data.error || "未知错误"}${
        data.code ? `（${data.code}）` : ""
      }${data.request_id ? `<br/>请求ID: ${data.request_id}` : ""}`,
    });
    loading.value = false;
  }
};

const sendText = async (
  sendContent,
  displayContent,
  passedIntent,
  extraBody,
) => {
  const message = String(sendContent ?? "").trim();
  if (!message || loading.value) return;

  // 如果处于引导模式，且不是第一步，则将上一轮问答记录下来
  if (isGuidedMode.value && lastGuideQuestion.value) {
    const shown = String(displayContent ?? message).trim();
    collectedInfo.value += `\n\n【系统引导】：${lastGuideQuestion.value}\n【用户选择】：${shown}`;
    if (pendingGuidePatch.value) {
      collectedInfo.value += `\n【补充】：${pendingGuidePatch.value}`;
      pendingGuidePatch.value = "";
    }
  } else if (!isGuidedMode.value) {
    collectedInfo.value = "";
  }

  messages.value.push({ role: "user", content: displayContent ?? message });
  loading.value = true;
  activeAgents.value = [];
  currentAgent.value = null;
  streamingMessage.value = null;
  loadingText.value = "智能体正在协作处理中...";

  await scrollToBottom();

  try {
    const reqId =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    currentRequestId.value = reqId;
    streamLastEventAt.value = Date.now();
    const streamAbort = new AbortController();

    // 优先使用传入的 intent，否则使用当前的 intent.value（注意：userInput清空后intent可能被重置）
    const intentToSend =
      passedIntent !== undefined ? passedIntent : intent.value;

    const response = await fetch("/api/chat/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Request-Id": reqId,
      },
      body: JSON.stringify({
        message: message,
        deep_thinking: enableDeepThinking.value,
        use_rag: enableRag.value,
        intent: intentToSend,
        collected_info: collectedInfo.value,
        ...(extraBody || {}),
      }),
      signal: streamAbort.signal,
    });

    if (!response.ok) {
      let detail = "";
      try {
        const body = await response.json();
        detail =
          body?.detail || body?.message || body?.error || JSON.stringify(body);
      } catch (e) {
        try {
          detail = await response.text();
        } catch (e2) {
          detail = "";
        }
      }
      throw new Error(detail || `HTTP ${response.status}`);
    }
    if (!response.body) {
      throw new Error("SSE 响应为空");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    const watchdog = setInterval(() => {
      const lastAt = streamLastEventAt.value || 0;
      if (!lastAt) return;
      if (Date.now() - lastAt > 45000) {
        streamAbort.abort();
      }
    }, 2000);

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop(); // 保留最后可能不完整的部分

        for (const part of parts) {
          if (!part.trim()) continue;

          const lines = part.split("\n");
          let eventType = "";
          let data = null;

          for (const line of lines) {
            if (line.startsWith("event: ")) {
              eventType = line.substring(7).trim();
            } else if (line.startsWith("data: ")) {
              try {
                data = JSON.parse(line.substring(6));
              } catch (e) {
                console.error("JSON parse error:", e);
              }
            }
          }

          if (eventType && data) {
            handleEvent(eventType, data);
          }
        }
      }
    } finally {
      clearInterval(watchdog);
    }
  } catch (error) {
    console.error("发送消息失败:", error);
    loading.value = false;
    messages.value.push({
      role: "assistant",
      agent: "system",
      content:
        error?.name === "AbortError"
          ? `连接已中断，可重试。<br/>请求ID: ${currentRequestId.value || "-"}`
          : `抱歉，处理您的请求时出现错误：${escapeHtml(
              error?.message || String(error),
            )}<br/>请求ID: ${currentRequestId.value || "-"}`,
    });
    await scrollToBottom();
  }
};

const sendMessage = async () => {
  const message = userInput.value.trim();
  if (!message) return;

  // 在清空输入框前先捕获当前的 intent
  // 因为 userInput 清空会触发 watcher，导致 intent.value 被重置为空
  const currentIntent = intent.value;

  userInput.value = "";
  await sendText(message, null, currentIntent);
  adjustTextareaHeight();
};

const chooseGuideOption = async (option, msgIndex) => {
  if (!option || loading.value) return;
  if (typeof msgIndex === "number" && messages.value[msgIndex]) {
    messages.value[msgIndex].selectedLabel = option.label;
    messages.value[msgIndex].optionsDisabled = true;
  }
  if (option.collected_patch) {
    pendingGuidePatch.value = String(option.collected_patch);
  }
  await sendText(option.label, option.label, intent.value);
};

const skipGuideAndGenerate = async (msgIndex) => {
  if (loading.value) return;
  if (typeof msgIndex === "number" && messages.value[msgIndex]) {
    messages.value[msgIndex].selectedLabel = "跳过引导";
    messages.value[msgIndex].optionsDisabled = true;
  }
  isGuidedMode.value = false;
  await sendText("跳过引导", "跳过引导，直接生成", intent.value, {
    skip_guide: true,
  });
};

const summarizePreferencesAndDecision = async () => {
  const transcript = buildTranscript(16);
  if (!transcript.trim()) return;

  const prompt = `你是偏好与决策整理助手。请基于以下对话记录，整理出“偏好草稿”和“决策输入草稿”，用于我系统里的偏好设置与决策评估。

输出要求：
1) 必须输出 HTML，不要使用 Markdown。
2) 分两段输出：<h4>偏好草稿</h4> 与 <h4>决策输入草稿</h4>。
3) 每段都提供一个 JSON 代码块：<pre class="code-block"><code>{...}</code></pre>。

偏好草稿 JSON 结构（字段可为 null）：
{
  "preference_1": string|null,
  "preference_2": string|null,
  "decision_style": "rational"|"intuitive"|"mixed"|null,
  "risk_tolerance": "low"|"medium"|"high"|null,
  "language": "zh-CN"|"en-US"|null,
  "timezone": string|null,
  "extra": {
    "rules": [
      {"id": string, "when": object, "then": object, "weight": number}
    ]
  }
}

决策输入草稿 JSON 结构：
{
  "goal": string,
  "context": object
}

对话记录：
${transcript}`;

  await sendText(prompt, "请根据我们对话整理偏好与决策（自动生成）");
};

// 文档上传相关方法
const selectFile = () => {
  fileInput.value.click();
};

const handleFileUpload = async (event) => {
  const files = event.target.files;
  if (!files.length) return;

  for (let i = 0; i < files.length; i++) {
    await uploadFile(files[i]);
  }

  // 清空文件输入，以便可以重新上传同个文件
  event.target.value = "";
};

const uploadFile = async (file) => {
  const formData = new FormData();
  formData.append("file", file);

  try {
    uploadStatus.value = {
      type: "info",
      message: `正在上传 ${file.name}...`,
    };

    const response = await fetch("/api/knowledge/upload", {
      method: "POST",
      body: formData,
    });

    const result = await response.json();

    if (result.success) {
      uploadStatus.value = {
        type: "success",
        message: `✅ ${file.name} 上传成功，添加了 ${result.chunks_added} 个文本块`,
      };
    } else {
      uploadStatus.value = {
        type: "error",
        message: `❌ ${file.name} 上传失败: ${result.detail || "未知错误"}`,
      };
    }
  } catch (error) {
    uploadStatus.value = {
      type: "error",
      message: `❌ ${file.name} 上传失败: ${error.message}`,
    };
  }

  // 3秒后清除状态
  setTimeout(() => {
    if (uploadStatus.value && uploadStatus.value.message.includes(file.name)) {
      uploadStatus.value = null;
    }
  }, 3000);
};

const clearKnowledge = async () => {
  if (!confirm("确定要清空整个知识库吗？此操作不可撤销。")) {
    return;
  }

  try {
    uploadStatus.value = {
      type: "info",
      message: "正在清空知识库...",
    };

    const response = await fetch("/api/knowledge/clear", {
      method: "DELETE",
    });

    const result = await response.json();

    if (result.success) {
      uploadStatus.value = {
        type: "success",
        message: "✅ 知识库已清空",
      };
    } else {
      uploadStatus.value = {
        type: "error",
        message: `❌ 清空失败: ${result.detail || "未知错误"}`,
      };
    }
  } catch (error) {
    uploadStatus.value = {
      type: "error",
      message: `❌ 清空失败: ${error.message}`,
    };
  }

  // 3秒后清除状态
  setTimeout(() => {
    uploadStatus.value = null;
  }, 3000);
};

onMounted(() => {
  loadSkills();
  adjustTextareaHeight();
  messages.value.push({
    role: "assistant",
    agent: "coordinator",
    content:
      "您好！我是多智能体协作系统的协调员。我们的团队包括检索员、研究员、分析师和撰稿人，可以协作回答您的各种问题。您还可以上传文档到知识库，我会基于这些文档回答您的问题。",
  });
});
</script>

<style scoped>
.intent-display {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
  font-size: 0.9rem;
  color: #666;
  background: #f8f9fa;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid #e9ecef;
}

:deep(thinking) {
  display: block;
  background-color: #fff0f5; /* Light pink background */
  border-left: 4px solid #e91e63;
  padding: 12px 16px;
  margin: 12px 0;
  border-radius: 6px;
  font-family: "Consolas", "Monaco", monospace;
  font-size: 0.9em;
  color: #444;
  white-space: pre-wrap;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

:deep(thinking)::before {
  content: "🧠 深度思考中...";
  display: block;
  font-weight: bold;
  font-size: 0.85rem;
  margin-bottom: 8px;
  color: #e91e63;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.intent-label {
  font-weight: bold;
  color: #333;
}

.intent-loading {
  color: #999;
  font-style: italic;
}

.intent-value {
  color: #667eea;
  font-weight: 500;
  background: rgba(102, 126, 234, 0.1);
  padding: 2px 8px;
  border-radius: 4px;
}

.guide-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.guide-selected {
  width: 100%;
  font-size: 0.88rem;
  color: rgba(0, 0, 0, 0.65);
  background: rgba(102, 126, 234, 0.1);
  border: 1px solid rgba(102, 126, 234, 0.25);
  padding: 8px 10px;
  border-radius: 12px;
}

.guide-option-btn {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
  border: none;
  padding: 10px 14px;
  border-radius: 999px;
  cursor: pointer;
  font-size: 0.92rem;
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.35);
  transition:
    transform 0.15s ease,
    box-shadow 0.2s ease,
    opacity 0.2s;
}

.guide-option-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(102, 126, 234, 0.45);
}

.guide-option-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.guide-skip-btn {
  background: linear-gradient(135deg, #667eea 0%, #6fb1fc 100%);
  color: white;
  border: none;
  padding: 10px 14px;
  border-radius: 999px;
  cursor: pointer;
  font-size: 0.92rem;
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.35);
  transition:
    transform 0.15s ease,
    box-shadow 0.2s ease,
    opacity 0.2s;
}

.guide-skip-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(102, 126, 234, 0.45);
}

.guide-skip-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.chat-container {
  width: 100%;
  max-width: 900px;
  height: 90vh;
  background: white;
  border-radius: 20px;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-header {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 20px;
  text-align: center;
}

.chat-header h1 {
  font-size: 1.5rem;
  margin-bottom: 5px;
}

.subtitle {
  font-size: 0.9rem;
  opacity: 0.9;
}

.agents-panel {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
  padding: 12px 20px;
  background: #f8f9fa;
  border-bottom: 1px solid #e9ecef;
}

.panel-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: #333;
  font-size: 0.9rem;
  font-weight: 600;
  padding: 0 2px;
}

.panel-nav {
  display: flex;
  gap: 6px;
}

.nav-btn {
  width: 28px;
  height: 24px;
  border-radius: 8px;
  border: 1px solid #e9ecef;
  background: white;
  cursor: pointer;
  color: #667eea;
  font-weight: 700;
  line-height: 1;
}

.nav-btn:hover {
  border-color: #667eea;
}

.nav-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.chips-row {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding-bottom: 2px;
  scrollbar-width: none;
  -ms-overflow-style: none;
  scroll-snap-type: x mandatory;
}

.chips-row::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.agent-card {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  background: white;
  border-radius: 20px;
  font-size: 0.85rem;
  border: 2px solid transparent;
  transition: all 0.3s;
  position: relative;
  flex: 0 0 auto;
  scroll-snap-align: start;
}

.agent-card.active {
  border-color: #667eea;
  background: #f0f4ff;
}

.agent-card.processing {
  border-color: #667eea;
  background: linear-gradient(90deg, #f0f4ff, #e8f0ff, #f0f4ff);
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
}

@keyframes shimmer {
  0% {
    background-position: -200% 0;
  }
  100% {
    background-position: 200% 0;
  }
}

.processing-dot {
  width: 8px;
  height: 8px;
  background: #667eea;
  border-radius: 50%;
  animation: pulse 1s infinite;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.5;
    transform: scale(0.8);
  }
}

.agent-icon {
  font-size: 1.1rem;
}

.agent-name {
  white-space: nowrap;
}

.skill-card {
  border-style: dashed;
  border-color: rgba(102, 126, 234, 0.35);
}

@media (max-width: 520px) {
  .agents-panel {
    padding: 10px 12px;
    gap: 10px;
  }

  .agent-card {
    padding: 7px 10px;
    font-size: 0.82rem;
  }

  .panel-header {
    font-size: 0.86rem;
  }
}

.knowledge-upload-area {
  padding: 15px 20px;
  background: #f8f9fa;
  border-bottom: 1px solid #e9ecef;
}

.upload-section h3 {
  margin: 0 0 12px 0;
  color: #333;
  font-size: 1rem;
}

.upload-controls {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.upload-btn,
.clear-btn {
  padding: 8px 16px;
  border: 2px solid #667eea;
  background: white;
  color: #667eea;
  border-radius: 20px;
  font-size: 0.85rem;
  cursor: pointer;
  transition: all 0.3s;
  display: flex;
  align-items: center;
  gap: 6px;
}

.upload-btn:hover,
.clear-btn:hover {
  background: #667eea;
  color: white;
}

.clear-btn {
  border-color: #e74c3c;
  color: #e74c3c;
}

.clear-btn:hover {
  background: #e74c3c;
  color: white;
}

.upload-status {
  margin-top: 10px;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 0.8rem;
}

.upload-status.success {
  background: #d4edda;
  color: #155724;
  border: 1px solid #c3e6cb;
}

.upload-status.error {
  background: #f8d7da;
  color: #721c24;
  border: 1px solid #f5c6cb;
}

.upload-status.info {
  background: #d1ecf1;
  color: #0c5460;
  border: 1px solid #bee5eb;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.message {
  max-width: 85%;
  padding: 12px 16px;
  border-radius: 16px;
  line-height: 1.5;
}

.message.user {
  align-self: flex-end;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border-bottom-right-radius: 4px;
}

.message.assistant {
  align-self: flex-start;
  background: #f1f3f4;
  color: #333;
  border-bottom-left-radius: 4px;
}

.message-header {
  margin-bottom: 8px;
}

.agent-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 0.75rem;
  color: white;
  font-weight: 500;
}

.message-content {
  word-break: break-word;
}

.message-content :deep(.guide-bubble) {
  background: rgba(255, 255, 255, 0.65);
  border: 1px solid rgba(102, 126, 234, 0.22);
  border-radius: 14px;
  padding: 10px 12px;
}

.message-content :deep(.guide-bubble-title) {
  font-size: 0.86rem;
  font-weight: 700;
  color: #667eea;
  margin-bottom: 4px;
}

.message-content :deep(.guide-bubble-text) {
  font-size: 0.92rem;
  color: rgba(0, 0, 0, 0.75);
}

.message-content :deep(p) {
  margin: 0 0 10px 0;
}

.message-content :deep(p:last-child) {
  margin-bottom: 0;
}

.message-content :deep(code) {
  background: rgba(0, 0, 0, 0.1);
  padding: 2px 6px;
  border-radius: 4px;
  font-family: "Consolas", monospace;
}

.message-content :deep(pre) {
  background: #2d2d2d;
  color: #f8f8f2;
  padding: 12px;
  border-radius: 8px;
  overflow-x: auto;
}

/* HTML 模板样式 */
.message-content :deep(.section-title) {
  color: #667eea;
  font-size: 1.1rem;
  font-weight: 600;
  margin: 16px 0 10px 0;
  padding-bottom: 6px;
  border-bottom: 2px solid #e9ecef;
}

.message-content :deep(.section-title:first-child) {
  margin-top: 0;
}

.message-content :deep(.highlight) {
  background: linear-gradient(120deg, #fff3cd 0%, #fff3cd 100%);
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 500;
}

.message-content :deep(.keyword) {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 0.85em;
  font-weight: 500;
}

.message-content :deep(.styled-list) {
  margin: 10px 0;
  padding-left: 24px;
}

.message-content :deep(.styled-list li) {
  margin: 6px 0;
  line-height: 1.6;
}

.message-content :deep(.styled-list li::marker) {
  color: #667eea;
}

.message-content :deep(.quote) {
  border-left: 4px solid #667eea;
  background: #f8f9ff;
  padding: 12px 16px;
  margin: 12px 0;
  border-radius: 0 8px 8px 0;
  font-style: italic;
  color: #555;
}

.message-content :deep(.code-block) {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 16px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 12px 0;
  font-family: "Consolas", "Monaco", monospace;
  font-size: 0.9em;
  line-height: 1.5;
}

.message-content :deep(.tip-box) {
  background: linear-gradient(135deg, #e8f5e9 0%, #f1f8e9 100%);
  border-left: 4px solid #4caf50;
  padding: 12px 16px;
  margin: 12px 0;
  border-radius: 0 8px 8px 0;
  color: #2e7d32;
}

.message-content :deep(.warning-box) {
  background: linear-gradient(135deg, #fff3e0 0%, #fff8e1 100%);
  border-left: 4px solid #ff9800;
  padding: 12px 16px;
  margin: 12px 0;
  border-radius: 0 8px 8px 0;
  color: #e65100;
}

.message-content :deep(.success-box) {
  background: linear-gradient(135deg, #e3f2fd 0%, #e8eaf6 100%);
  border-left: 4px solid #2196f3;
  padding: 12px 16px;
  margin: 12px 0;
  border-radius: 0 8px 8px 0;
  color: #1565c0;
}

.message-content :deep(.divider) {
  border: none;
  height: 1px;
  background: linear-gradient(90deg, transparent, #667eea, transparent);
  margin: 16px 0;
}

.message-content :deep(h4) {
  margin: 0;
}

.message-content :deep(ol),
.message-content :deep(ul) {
  margin: 8px 0;
  padding-left: 20px;
}

.cursor-blink {
  animation: blink 1s infinite;
  font-weight: bold;
  color: #667eea;
}

@keyframes blink {
  0%,
  50% {
    opacity: 1;
  }
  51%,
  100% {
    opacity: 0;
  }
}

.message.loading {
  display: flex;
  align-items: center;
  gap: 10px;
}

.typing-indicator {
  display: flex;
  gap: 4px;
}

.typing-indicator span {
  width: 8px;
  height: 8px;
  background: #667eea;
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out;
}

.typing-indicator span:nth-child(1) {
  animation-delay: -0.32s;
}
.typing-indicator span:nth-child(2) {
  animation-delay: -0.16s;
}

@keyframes bounce {
  0%,
  80%,
  100% {
    transform: scale(0);
  }
  40% {
    transform: scale(1);
  }
}

.loading-text {
  font-size: 0.9rem;
  color: #666;
}

.chat-input-area {
  display: flex;
  gap: 12px;
  padding: 20px;
  background: #f8f9fa;
  border-top: 1px solid #e9ecef;
}

.chat-input-area textarea {
  flex: 1;
  padding: 14px 18px;
  border: 2px solid #e9ecef;
  border-radius: 25px;
  font-size: 1rem;
  resize: none;
  outline: none;
  transition: border-color 0.3s;
  font-family: inherit;
  overflow-y: hidden;
  scrollbar-width: none;
  -ms-overflow-style: none;
}

.chat-input-area textarea::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.chat-input-area textarea:focus {
  border-color: #667eea;
}

.chat-input-area button {
  padding: 14px 28px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  border-radius: 25px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition:
    transform 0.2s,
    box-shadow 0.2s;
}

.chat-input-area button:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.chat-input-area button.secondary {
  padding: 14px 18px;
  background: #ffffff;
  color: #333;
  border: 2px solid #e9ecef;
}

.chat-input-area button.secondary:hover:not(:disabled) {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.chat-input-area button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.chat-controls {
  padding: 10px 20px;
  background: #f8f9fa;
  border-top: 1px solid #e9ecef;
  display: flex;
  gap: 20px;
  align-items: center;
}

.control-group {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}

.label-text {
  font-size: 0.9rem;
  color: #555;
  font-weight: 500;
}

/* Switch Toggle CSS */
.switch {
  position: relative;
  display: inline-block;
  width: 40px;
  height: 20px;
}

.switch input {
  opacity: 0;
  width: 0;
  height: 0;
}

.slider {
  position: absolute;
  cursor: pointer;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: #ccc;
  transition: 0.4s;
}

.slider:before {
  position: absolute;
  content: "";
  height: 16px;
  width: 16px;
  left: 2px;
  bottom: 2px;
  background-color: white;
  transition: 0.4s;
}

input:checked + .slider {
  background-color: #667eea;
}

input:focus + .slider {
  box-shadow: 0 0 1px #667eea;
}

input:checked + .slider:before {
  transform: translateX(20px);
}

/* Rounded sliders */
.slider.round {
  border-radius: 20px;
}

.slider.round:before {
  border-radius: 50%;
}
</style>
