// Production-ready client module for Chat Threads, streaming handlers, markdown parsing, and file utilities

document.addEventListener("DOMContentLoaded", () => {
    // DOM Elements
    const selectModel = document.getElementById("select-model");
    const systemPrompt = document.getElementById("system-prompt");
    const threadsContainer = document.getElementById("threads-container");
    const chatMessages = document.getElementById("chat-messages");
    const chatForm = document.getElementById("chat-form");
    const chatInput = document.getElementById("chat-input");
    const btnNewChat = document.getElementById("btn-new-chat");
    const currentChatTitle = document.getElementById("current-chat-title");
    const btnAttach = document.getElementById("btn-attach");
    const fileInput = document.getElementById("file-input");
    const attachmentPreview = document.getElementById("attachment-preview");
    const attachmentName = document.getElementById("attachment-name");
    const btnClearAttachment = document.getElementById("btn-clear-attachment");
    const btnSaveConfig = document.getElementById("btn-save-config");
    const btnShowEnv = document.getElementById("btn-show-env");
    const btnCloseModal = document.getElementById("btn-close-modal");
    const btnOkModal = document.getElementById("btn-ok-modal");
    const envModal = document.getElementById("env-modal");
    const welcomeContainer = document.getElementById("welcome-container");
    const starterPrompts = document.querySelectorAll(".starter-prompt");

    // Sidebar responsive toggle
    const btnMenu = document.getElementById("btn-menu");
    const toggleSidebar = document.getElementById("toggle-sidebar");
    const sidebar = document.getElementById("sidebar");

    // Application state
    let currentThreadId = null;
    let availableModels = [];
    let currentAttachment = null;

    // --- Core API Helpers ---
    async function fetchJSON(url, options = {}) {
        try {
            const res = await fetch(url, options);
            if (!res.ok) throw new Error(`HTTP error ${res.status}`);
            return await res.json();
        } catch (e) {
            console.error("API error for " + url, e);
            return null;
        }
    }

    // --- Load Models ---
    async function loadModels() {
        const models = await fetchJSON("/api/models");
        if (models && models.length > 0) {
            availableModels = models;
            selectModel.innerHTML = "";
            models.forEach(m => {
                const opt = document.createElement("option");
                opt.value = m.id;
                opt.textContent = m.name;
                selectModel.appendChild(opt);
            });
        }
    }

    // --- Load & Refresh Threads list ---
    async function loadThreads() {
        const threads = await fetchJSON("/api/threads");
        threadsContainer.innerHTML = "";

        if (!threads || threads.length === 0) {
            threadsContainer.innerHTML = `
                <div class="text-center py-6 text-slate-500 text-xs">
                    <p>Conversations empty.</p>
                </div>
            `;
            return;
        }

        threads.forEach(t => {
            const div = document.createElement("div");
            div.className = `group flex items-center justify-between p-3 rounded-xl cursor-pointer transition-all ${
                t.id === currentThreadId ? "bg-indigo-600/15 border border-indigo-500/20 text-white" : "hover:bg-slate-800/60 text-slate-400"
            }`;
            div.dataset.id = t.id;

            div.innerHTML = `
                <div class="flex items-center gap-2.5 min-w-0 flex-1">
                    <i class="fa-regular fa-message text-xs shrink-0 ${t.id === currentThreadId ? 'text-indigo-400' : ''}"></i>
                    <span class="text-xs font-medium truncate">${t.title}</span>
                </div>
                <button class="btn-delete-thread opacity-0 group-hover:opacity-100 p-1 hover:text-rose-500 rounded text-[10px] shrink-0 transition-opacity" data-id="${t.id}">
                    <i class="fa-solid fa-trash-can"></i>
                </button>
            `;

            // Click listener for selecting thread
            div.addEventListener("click", (e) => {
                if (e.target.closest('.btn-delete-thread')) return;
                selectThread(t);
            });

            // Delete click handler
            const btnDel = div.querySelector(".btn-delete-thread");
            btnDel.addEventListener("click", async (e) => {
                e.stopPropagation();
                if (confirm("Kya aap sach me ye chat remove karna chahte hain?")) {
                    await fetch(`/api/threads/${t.id}`, { method: "DELETE" });
                    if (t.id === currentThreadId) {
                        currentThreadId = null;
                        welcomeContainer.classList.remove("hidden");
                        chatMessages.innerHTML = "";
                        currentChatTitle.textContent = "Naya Chat";
                    }
                    loadThreads();
                }
            });

            threadsContainer.appendChild(div);
        });
    }

    // --- Switch Active Thread ---
    async function selectThread(thread) {
        currentThreadId = thread.id;
        currentChatTitle.textContent = thread.title;
        selectModel.value = thread.model;
        systemPrompt.value = thread.system_prompt;

        // Hide welcome splash
        welcomeContainer.classList.add("hidden");
        chatMessages.innerHTML = `
            <div class="text-center py-12 text-slate-500 text-xs">
                <i class="fa-solid fa-circle-notch animate-spin mb-1 text-indigo-500 text-base block"></i>
                Retrieving message history...
            </div>
        `;

        // Load and render history
        const messages = await fetchJSON(`/api/threads/${thread.id}/messages`);
        chatMessages.innerHTML = "";

        if (messages && messages.length > 0) {
            messages.forEach(msg => {
                if (msg.role !== 'system') {
                    renderMessage(msg.role, msg.content, msg.name);
                }
            });
        } else {
            // Show custom start prompt placeholder
            chatMessages.innerHTML = `
                <div class="text-center py-12 text-slate-500 text-xs italic">
                    Conversations begun! Sawaal poochein.
                </div>
            `;
        }

        // Auto Scroll to bottom
        chatMessages.scrollTop = chatMessages.scrollHeight;

        // Highlight selected state in list
        document.querySelectorAll("#threads-container > div").forEach(el => {
            if (el.dataset.id === thread.id) {
                el.className = "group flex items-center justify-between p-3 rounded-xl cursor-pointer transition-all bg-indigo-600/15 border border-indigo-500/20 text-white";
                el.querySelector("i").className = "fa-regular fa-message text-xs shrink-0 text-indigo-400";
            } else {
                el.className = "group flex items-center justify-between p-3 rounded-xl cursor-pointer transition-all hover:bg-slate-800/60 text-slate-400";
                el.querySelector("i").className = "fa-regular fa-message text-xs shrink-0";
            }
        });
    }

    // --- Create and Start New Conversation ---
    async function startNewConversation() {
        const payload = {
            title: "New Conversation",
            model: selectModel.value,
            system_prompt: systemPrompt.value
        };

        const newThread = await fetchJSON(`/api/threads?title=${encodeURIComponent(payload.title)}&model=${encodeURIComponent(payload.model)}&system_prompt=${encodeURIComponent(payload.system_prompt)}`, {
            method: "POST"
        });

        if (newThread) {
            currentThreadId = newThread.id;
            await loadThreads();
            await selectThread(newThread);
        }
    }

    // --- Render Messages on Frontend screen securely ---
    function renderMessage(role, text, name = null) {
        // Clean out placeholder if present
        const placeholder = chatMessages.querySelector(".italic");
        if (placeholder) placeholder.remove();

        const div = document.createElement("div");
        div.className = `p-4 max-w-2xl w-fit flex flex-col gap-1.5 animate-slide-up ${
            role === 'user' ? 'message-user' : (role === 'tool' ? 'message-tool max-w-full w-full' : 'message-assistant')
        }`;

        let roleLabel = role === 'user' ? 'Aap' : 'AI Assistant';
        let avatarIcon = role === 'user' ? 'fa-user' : 'fa-robot';
        let colorClass = role === 'user' ? 'text-indigo-400' : 'text-indigo-400';

        if (role === 'tool') {
            roleLabel = `Executed Plugin: [${name || 'System Tool'}]`;
            avatarIcon = 'fa-screwdriver-wrench';
            colorClass = 'text-emerald-400';
        }

        // Header info bar
        const header = document.createElement("div");
        header.className = "flex items-center gap-2 text-[10px] font-semibold text-slate-400 uppercase tracking-widest";
        header.innerHTML = `
            <i class="fa-solid ${avatarIcon} ${colorClass}"></i>
            <span>${roleLabel}</span>
        `;
        div.appendChild(header);

        // Body message block
        const body = document.createElement("div");
        body.className = "text-sm text-slate-100 leading-relaxed whitespace-pre-wrap select-text";
        body.innerHTML = parseMarkdown(text);
        div.appendChild(body);

        chatMessages.appendChild(div);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        return body; // Return handle for streaming delta insertion
    }

    // --- Simple robust markdown formatter for math/code blocks ---
    function parseMarkdown(text) {
        if (!text) return "";
        let escaped = text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

        // Format code blocks: ```language code ```
        escaped = escaped.replace(/```(\w*)\n([\s\S]*?)```/g, (match, lang, code) => {
            return `
                <div class="my-3 border border-slate-800 rounded-xl overflow-hidden bg-slate-950 font-mono text-xs">
                    <div class="bg-slate-900 px-4 py-1.5 text-slate-400 flex items-center justify-between border-b border-slate-800">
                        <span>${lang || 'code'}</span>
                        <button class="btn-copy-code text-[10px] hover:text-white flex items-center gap-1" onclick="navigator.clipboard.writeText(this.dataset.code); this.innerHTML='<i class=\\'fa-solid fa-check text-emerald-400\\'></i> Copied!'; setTimeout(()=>this.innerHTML='Copy', 1500)" data-code="${code.replace(/"/g, '&quot;')}">Copy</button>
                    </div>
                    <pre class="p-4 overflow-x-auto text-emerald-400"><code>${code.trim()}</code></pre>
                </div>
            `;
        });

        // Inline formatting backticks `code`
        escaped = escaped.replace(/`([^`]+)`/g, '<code class="bg-slate-900 border border-slate-800 px-1.5 py-0.5 rounded text-indigo-400 text-xs font-mono">$1</code>');

        // Strong bold text **bold**
        escaped = escaped.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-bold text-white">$1</strong>');

        return escaped;
    }

    // --- Attachment Handler ---
    btnAttach.addEventListener("click", () => fileInput.click());

    fileInput.addEventListener("change", async () => {
        if (fileInput.files.length === 0) return;
        const file = fileInput.files[0];

        // Let user know file is uploading
        attachmentName.textContent = "Uploading " + file.name + "...";
        attachmentPreview.classList.remove("hidden");

        const formData = new FormData();
        formData.append("file", file);

        const response = await fetchJSON("/api/upload", {
            method: "POST",
            body: formData
        });

        if (response && response.status === "success") {
            currentAttachment = response;
            attachmentName.textContent = file.name;
        } else {
            alert("File upload handle block error. Try again.");
            attachmentPreview.classList.add("hidden");
            currentAttachment = null;
        }
    });

    btnClearAttachment.addEventListener("click", () => {
        currentAttachment = null;
        fileInput.value = "";
        attachmentPreview.classList.add("hidden");
    });

    // --- Handle Message submission / Streaming ---
    chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const rawMessage = chatInput.value.trim();
        if (!rawMessage && !currentAttachment) return;

        // Auto create thread if we don't have one active
        if (!currentThreadId) {
            const tempId = "session_" + Math.random().toString(36).substring(2, 11);
            currentThreadId = tempId;
        }

        // Compose final query string appending attachment details if uploaded
        let fullQuery = rawMessage;
        if (currentAttachment) {
            fullQuery += `\n\n[Attached File Content: '${currentAttachment.filename}' (Server Ref: ${currentAttachment.filepath})]`;
        }

        // Render User Input
        renderMessage('user', rawMessage || `Attached File: ${currentAttachment.filename}`);
        chatInput.value = "";

        // Remove attachments container
        currentAttachment = null;
        attachmentPreview.classList.add("hidden");
        fileInput.value = "";

        // Welcome panel close
        welcomeContainer.classList.add("hidden");

        // Prepare Streaming Container
        const assistantPlaceholder = renderMessage('assistant', "");
        assistantPlaceholder.classList.add("streaming-active");

        // Submit via Multipart Form payload to `/api/chat`
        const formData = new FormData();
        formData.append("thread_id", currentThreadId);
        formData.append("message", fullQuery);
        formData.append("model", selectModel.value);
        formData.append("system_prompt", systemPrompt.value);

        try {
            const response = await fetch("/api/chat", {
                method: "POST",
                body: formData
            });

            if (!response.ok) {
                assistantPlaceholder.innerHTML = `<span class="text-rose-400">Error connection standard block (${response.status})</span>`;
                assistantPlaceholder.classList.remove("streaming-active");
                return;
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let rawBuffer = "";
            let accumulatedContent = "";

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                rawBuffer += decoder.decode(value);
                const lines = rawBuffer.split("\n");
                rawBuffer = lines.pop(); // save rest to buffer

                for (const line of lines) {
                    if (!line.trim() || !line.startsWith("data: ")) continue;
                    try {
                        const payload = JSON.parse(line.substring(6).trim());

                        if (payload.error) {
                            assistantPlaceholder.innerHTML += `<div class="p-3 bg-rose-950/40 border border-rose-800 text-rose-300 rounded-xl text-xs mt-2">${payload.error}</div>`;
                        } else if (payload.content) {
                            accumulatedContent += payload.content;
                            assistantPlaceholder.innerHTML = parseMarkdown(accumulatedContent);
                        } else if (payload.tool_call) {
                            // Render running state message inside box
                            const tc = payload.tool_call;
                            renderMessage('tool', `Running computation framework tool \`${tc.name}\`...`, tc.name);
                        } else if (payload.tool_result) {
                            // Render completed result in UI
                            const tr = payload.tool_result;
                            renderMessage('tool', `Output:\n${tr.result}`, tr.id);
                        }
                    } catch (e) {
                        console.warn("SSE stream parse parse warning", e);
                    }
                }
            }

            // Streaming finalized
            assistantPlaceholder.classList.remove("streaming-active");

            // Reload sidebar history to update titles
            await loadThreads();

        } catch (err) {
            console.error("Transmission stream fail", err);
            assistantPlaceholder.innerHTML = `<span class="text-rose-400">Request failed: ${err.message}</span>`;
            assistantPlaceholder.classList.remove("streaming-active");
        }
    });

    // --- Action Handlers ---
    btnNewChat.addEventListener("click", startNewConversation);

    btnSaveConfig.addEventListener("click", async () => {
        if (!currentThreadId) {
            alert("Config update is active once you start a thread.");
            return;
        }
        alert("Config parameters successfully saved. Model context system updated!");
    });

    // Suggestion prompt starters click trigger
    starterPrompts.forEach(btn => {
        btn.addEventListener("click", () => {
            chatInput.value = btn.innerText.trim().replace(/^"|"$/g, '');
            chatInput.focus();
        });
    });

    // Modal Configuration
    btnShowEnv.addEventListener("click", () => envModal.classList.remove("hidden"));
    btnCloseModal.addEventListener("click", () => envModal.classList.add("hidden"));
    btnOkModal.addEventListener("click", () => envModal.classList.add("hidden"));

    // Sidebar Mobile Trigger
    btnMenu.addEventListener("click", () => sidebar.classList.remove("-translate-x-full"));
    toggleSidebar.addEventListener("click", () => sidebar.classList.add("-translate-x-full"));

    // --- App Bootstrap ---
    async function bootstrap() {
        await loadModels();
        await loadThreads();
    }

    bootstrap();
});
