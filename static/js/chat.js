/* =========================================================
   Smart AI Chatbot Assistant - chat.js
   Handles: chat list, sending messages, rendering, theme,
   file upload context, rename/delete/export, search, ratings.
   ========================================================= */

(function () {
  "use strict";

  // ---------- State ----------
  let currentChatId = null;
  let pendingFileContext = null; // { filename, content }
  let chatToDeleteId = null;
  let chatToRenameId = null;

  // ---------- DOM references ----------
  const sidebar = document.getElementById("sidebar");
  const sidebarOverlay = document.getElementById("sidebarOverlay");
  const openSidebarBtn = document.getElementById("openSidebarBtn");
  const closeSidebarBtn = document.getElementById("closeSidebarBtn");
  const newChatBtn = document.getElementById("newChatBtn");
  const chatList = document.getElementById("chatList");
  const searchInput = document.getElementById("searchChats");

  const chatArea = document.getElementById("chatArea");
  const messagesEl = document.getElementById("messages");
  const emptyState = document.getElementById("emptyState");
  const typingIndicator = document.getElementById("typingIndicator");
  const currentChatTitle = document.getElementById("currentChatTitle");

  const messageInput = document.getElementById("messageInput");
  const sendBtn = document.getElementById("sendBtn");
  const charCount = document.getElementById("charCount");

  const themeToggleBtn = document.getElementById("themeToggleBtn");
  const themeIcon = document.getElementById("themeIcon");

  const uploadFileBtn = document.getElementById("uploadFileBtn");
  const fileInput = document.getElementById("fileInput");
  const fileContextBanner = document.getElementById("fileContextBanner");
  const fileContextName = document.getElementById("fileContextName");
  const removeFileContextBtn = document.getElementById("removeFileContextBtn");

  const renameModalEl = document.getElementById("renameModal");
  const renameInput = document.getElementById("renameInput");
  const confirmRenameBtn = document.getElementById("confirmRenameBtn");
  const renameModal = new bootstrap.Modal(renameModalEl);

  const deleteModalEl = document.getElementById("deleteModal");
  const confirmDeleteBtn = document.getElementById("confirmDeleteBtn");
  const deleteModal = new bootstrap.Modal(deleteModalEl);

  const messageTemplate = document.getElementById("messageTemplate");
  const MAX_LEN = (window.APP_CONFIG && window.APP_CONFIG.maxMessageLength) || 4000;

  // Configure markdown renderer once
  if (window.marked) {
    marked.setOptions({
      breaks: true,
      gfm: true,
    });
  }

  // =========================================================
  // Theme (dark / light)
  // =========================================================
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
    themeIcon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
  }

  themeToggleBtn.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    applyTheme(current === "dark" ? "light" : "dark");
  });

  applyTheme(localStorage.getItem("theme") || "dark");

  // =========================================================
  // Sidebar (mobile)
  // =========================================================
  function openSidebar() {
    sidebar.classList.add("open");
    sidebarOverlay.style.display = "block";
  }
  function closeSidebar() {
    sidebar.classList.remove("open");
    sidebarOverlay.style.display = "none";
  }
  openSidebarBtn && openSidebarBtn.addEventListener("click", openSidebar);
  closeSidebarBtn && closeSidebarBtn.addEventListener("click", closeSidebar);
  sidebarOverlay.addEventListener("click", closeSidebar);

  // =========================================================
  // Helpers
  // =========================================================
  async function apiFetch(url, options = {}) {
    const opts = Object.assign({ headers: {} }, options);
    if (opts.body && !(opts.body instanceof FormData)) {
      opts.headers["Content-Type"] = "application/json";
    }
    const res = await fetch(url, opts);
    let data = null;
    try {
      data = await res.json();
    } catch (e) {
      data = null;
    }
    if (!res.ok) {
      const message = (data && data.error) || `Request failed (${res.status})`;
      throw new Error(message);
    }
    return data;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  function renderMarkdown(text) {
    if (window.marked) {
      return marked.parse(text);
    }
    return `<p>${escapeHtml(text)}</p>`;
  }

  function highlightCodeBlocks(container) {
    if (window.hljs) {
      container.querySelectorAll("pre code").forEach((block) => {
        window.hljs.highlightElement(block);
      });
    }
  }

  function scrollToBottom() {
    chatArea.scrollTop = chatArea.scrollHeight;
  }

  function toast(message, isError) {
    const el = document.createElement("div");
    el.className = `alert alert-${isError ? "danger" : "success"} alert-dismissible fade show flash-alert`;
    el.style.position = "fixed";
    el.style.top = "16px";
    el.style.right = "16px";
    el.style.zIndex = "3000";
    el.innerHTML = `${escapeHtml(message)}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  }

  // =========================================================
  // Rendering messages
  // =========================================================
  function appendMessage(msg) {
    emptyState.classList.add("d-none");

    const node = messageTemplate.content.cloneNode(true);
    const row = node.querySelector(".message-row");
    const avatar = node.querySelector(".message-avatar");
    const content = node.querySelector(".message-content");
    const time = node.querySelector(".message-time");
    const rateBtns = node.querySelectorAll(".rate-btn");
    const copyBtn = node.querySelector(".copy-btn");

    const isUser = msg.sender === "user";
    row.classList.add(isUser ? "user-row" : "bot-row");
    row.dataset.messageId = msg.id;

    avatar.classList.add(isUser ? "user-avatar" : "bot-avatar");
    avatar.innerHTML = isUser
      ? escapeHtml((window.CURRENT_USERNAME || "U")[0].toUpperCase())
      : '<i class="bi bi-robot"></i>';

    content.innerHTML = renderMarkdown(msg.message || "");
    if (msg.is_error) content.classList.add("error-message");
    highlightCodeBlocks(content);

    time.textContent = msg.timestamp || "";

    if (isUser) {
      // Users don't rate their own messages
      rateBtns.forEach((b) => b.remove());
    } else {
      rateBtns.forEach((btn) => {
        const rating = btn.dataset.rating;
        if (msg.rating === rating) {
          btn.classList.add(rating === "up" ? "active-up" : "active-down");
        }
        btn.addEventListener("click", () => handleRate(msg.id, rating, btn));
      });
    }

    copyBtn.addEventListener("click", () => handleCopy(msg.message, copyBtn));

    messagesEl.appendChild(node);
    scrollToBottom();
  }

  function handleCopy(text, btn) {
    navigator.clipboard.writeText(text).then(() => {
      const icon = btn.querySelector("i");
      icon.className = "bi bi-check2";
      setTimeout(() => (icon.className = "bi bi-clipboard"), 1500);
    });
  }

  async function handleRate(messageId, rating, btn) {
    const isActive = btn.classList.contains(rating === "up" ? "active-up" : "active-down");
    const newRating = isActive ? null : rating;

    try {
      await apiFetch(`/api/messages/${messageId}/rate`, {
        method: "PUT",
        body: JSON.stringify({ rating: newRating }),
      });
      const row = btn.closest(".message-row");
      row.querySelectorAll(".rate-btn").forEach((b) => b.classList.remove("active-up", "active-down"));
      if (newRating) {
        btn.classList.add(newRating === "up" ? "active-up" : "active-down");
      }
    } catch (err) {
      toast(err.message, true);
    }
  }

  function showTyping() {
    typingIndicator.classList.remove("d-none");
    scrollToBottom();
  }
  function hideTyping() {
    typingIndicator.classList.add("d-none");
  }

  // =========================================================
  // Chat list (sidebar)
  // =========================================================
  async function loadChatList(query) {
    try {
      const url = query ? `/api/chats?q=${encodeURIComponent(query)}` : "/api/chats";
      const chats = await apiFetch(url);
      renderChatList(chats);
    } catch (err) {
      toast(err.message, true);
    }
  }

  function renderChatList(chats) {
    chatList.innerHTML = "";
    chats.forEach((chat) => {
      const item = document.createElement("div");
      item.className = "chat-item" + (chat.id === currentChatId ? " active" : "");
      item.dataset.chatId = chat.id;
      item.innerHTML = `
        <i class="bi bi-chat-left-text"></i>
        <span class="chat-item-title">${escapeHtml(chat.title)}</span>
        <div class="chat-item-actions">
          <button class="icon-btn rename-chat-btn" title="Rename"><i class="bi bi-pencil"></i></button>
          <button class="icon-btn export-chat-btn" title="Export to PDF"><i class="bi bi-download"></i></button>
          <button class="icon-btn delete-chat-btn" title="Delete"><i class="bi bi-trash"></i></button>
        </div>`;
      chatList.appendChild(item);
      wireChatItem(item, chat);
    });
  }

  function wireChatItem(item, chat) {
    item.addEventListener("click", (e) => {
      if (e.target.closest(".chat-item-actions")) return;
      selectChat(chat.id);
      if (window.innerWidth < 992) closeSidebar();
    });

    item.querySelector(".rename-chat-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      chatToRenameId = chat.id;
      renameInput.value = item.querySelector(".chat-item-title").textContent;
      renameModal.show();
    });

    item.querySelector(".delete-chat-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      chatToDeleteId = chat.id;
      deleteModal.show();
    });

    item.querySelector(".export-chat-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      window.open(`/api/chats/${chat.id}/export`, "_blank");
    });
  }

  function setActiveChatItem(chatId) {
    document.querySelectorAll(".chat-item").forEach((el) => {
      el.classList.toggle("active", Number(el.dataset.chatId) === Number(chatId));
    });
  }

  // =========================================================
  // Selecting / creating chats
  // =========================================================
  async function selectChat(chatId) {
    try {
      const data = await apiFetch(`/api/chats/${chatId}`);
      currentChatId = data.chat.id;
      currentChatTitle.textContent = data.chat.title;
      setActiveChatItem(chatId);

      messagesEl.innerHTML = "";
      hideTyping();

      if (data.messages.length === 0) {
        emptyState.classList.remove("d-none");
      } else {
        emptyState.classList.add("d-none");
        data.messages.forEach((m) => appendMessage(m));
      }
      clearFileContext();
    } catch (err) {
      toast(err.message, true);
    }
  }

  newChatBtn.addEventListener("click", async () => {
    try {
      const chat = await apiFetch("/api/chats", { method: "POST" });
      await loadChatList();
      selectChat(chat.id);
      if (window.innerWidth < 992) closeSidebar();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // =========================================================
  // Rename / delete
  // =========================================================
  confirmRenameBtn.addEventListener("click", async () => {
    const title = renameInput.value.trim();
    if (!title || !chatToRenameId) return;
    try {
      await apiFetch(`/api/chats/${chatToRenameId}/rename`, {
        method: "PUT",
        body: JSON.stringify({ title }),
      });
      if (chatToRenameId === currentChatId) currentChatTitle.textContent = title;
      await loadChatList(searchInput.value.trim());
      renameModal.hide();
    } catch (err) {
      toast(err.message, true);
    }
  });

  confirmDeleteBtn.addEventListener("click", async () => {
    if (!chatToDeleteId) return;
    try {
      await apiFetch(`/api/chats/${chatToDeleteId}`, { method: "DELETE" });
      const wasCurrent = chatToDeleteId === currentChatId;
      await loadChatList(searchInput.value.trim());
      deleteModal.hide();

      if (wasCurrent) {
        currentChatId = null;
        messagesEl.innerHTML = "";
        currentChatTitle.textContent = "Smart AI Chatbot Assistant";
        emptyState.classList.remove("d-none");
      }
    } catch (err) {
      toast(err.message, true);
    }
  });

  // =========================================================
  // Search
  // =========================================================
  let searchDebounce;
  searchInput.addEventListener("input", () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(() => loadChatList(searchInput.value.trim()), 250);
  });

  // =========================================================
  // Sending messages
  // =========================================================
  function autoResizeTextarea() {
    messageInput.style.height = "auto";
    messageInput.style.height = Math.min(messageInput.scrollHeight, 160) + "px";
  }

  messageInput.addEventListener("input", () => {
    autoResizeTextarea();
    const len = messageInput.value.length;
    charCount.textContent = `${len} / ${MAX_LEN}`;
    sendBtn.disabled = len === 0 || len > MAX_LEN;
  });

  messageInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  sendBtn.addEventListener("click", sendMessage);

  async function sendMessage() {
    const text = messageInput.value.trim();
    if (!text || text.length > MAX_LEN) return;

    // Create a chat on the fly if none is selected yet
    if (!currentChatId) {
      try {
        const chat = await apiFetch("/api/chats", { method: "POST" });
        currentChatId = chat.id;
        await loadChatList();
        setActiveChatItem(chat.id);
      } catch (err) {
        toast(err.message, true);
        return;
      }
    }

    // Optimistically render the user's message
    appendMessage({
      id: `temp-${Date.now()}`,
      sender: "user",
      message: text,
      timestamp: "Just now",
    });

    messageInput.value = "";
    autoResizeTextarea();
    charCount.textContent = `0 / ${MAX_LEN}`;
    sendBtn.disabled = true;
    showTyping();

    try {
      const payload = { message: text };
      if (pendingFileContext) payload.file_context = pendingFileContext.content;

      const data = await apiFetch(`/api/chats/${currentChatId}/messages`, {
        method: "POST",
        body: JSON.stringify(payload),
      });

      hideTyping();
      data.bot_message.is_error = !!data.ai_error;
      appendMessage(data.bot_message);

      currentChatTitle.textContent = data.chat.title;
      await loadChatList(searchInput.value.trim());
      setActiveChatItem(currentChatId);
    } catch (err) {
      hideTyping();
      toast(err.message, true);
    }
  }

  // =========================================================
  // File upload (context)
  // =========================================================
  uploadFileBtn.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", async () => {
    const file = fileInput.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);

    try {
      const data = await apiFetch("/api/upload", { method: "POST", body: formData });
      pendingFileContext = { filename: data.filename, content: data.content };
      fileContextName.textContent = `Using "${data.filename}" as context for your next message`;
      fileContextBanner.classList.remove("d-none");
      toast(`"${data.filename}" attached as context.`, false);
    } catch (err) {
      toast(err.message, true);
    } finally {
      fileInput.value = "";
    }
  });

  function clearFileContext() {
    pendingFileContext = null;
    fileContextBanner.classList.add("d-none");
    fileContextName.textContent = "";
  }
  removeFileContextBtn.addEventListener("click", clearFileContext);

  // =========================================================
  // Init
  // =========================================================
  loadChatList();
})();
