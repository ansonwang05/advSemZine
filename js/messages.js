// Messages page: new matches, conversation list, and the chat itself.
const layout = document.getElementById("messages");
const newMatchesEl = document.getElementById("new-matches");
const convoList = document.getElementById("convo-list");
const chatPanel = document.getElementById("chat-panel");

let activeId = Number(new URLSearchParams(location.search).get("id")) || null;

function renderSidebar() {
  const matches = getMatches().map(profileById).filter(Boolean);
  const messages = getMessages();
  const fresh = matches.filter((p) => !(messages[p.id] || []).length);
  const talking = matches.filter((p) => (messages[p.id] || []).length);

  newMatchesEl.innerHTML = fresh.length
    ? fresh.map((p) => `
        <button type="button" class="new-match" data-id="${p.id}">
          ${avatarHTML(p, "avatar-lg")}
          <span>${p.name}</span>
        </button>`).join("")
    : `<p class="sidebar-empty">No new matches yet. <a href="discover.html">Keep discovering</a></p>`;

  convoList.innerHTML = talking.length
    ? talking.map((p) => {
        const last = messages[p.id].at(-1);
        const preview = (last.from === "me" ? "You: " : "") + last.text;
        return `
          <li>
            <button type="button" class="convo" data-id="${p.id}" ${p.id === activeId ? 'aria-current="true"' : ""}>
              ${avatarHTML(p)}
              <span class="convo-text">
                <span class="convo-top"><strong>${p.name}</strong><time>${last.time}</time></span>
                <span class="convo-preview">${escapeHTML(preview)}</span>
              </span>
            </button>
          </li>`;
      }).join("")
    : `<li class="sidebar-empty">No conversations yet.</li>`;
}

function renderChat() {
  const p = profileById(activeId);
  if (!p || !getMatches().includes(p.id)) {
    layout.dataset.view = "list";
    return;
  }
  layout.dataset.view = "chat";
  const thread = getMessages()[p.id] || [];

  chatPanel.innerHTML = `
    <header class="chat-header">
      <button type="button" class="chat-back" aria-label="Back to conversations">
        <svg viewBox="0 0 24 24" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>
      </button>
      ${avatarHTML(p)}
      <div>
        <h2>${p.name}</h2>
        <p>${p.age} · ${p.city}</p>
      </div>
    </header>
    <div class="chat-thread" id="chat-thread">
      ${thread.length
        ? thread.map((m) => `
            <div class="bubble ${m.from === "me" ? "mine" : "theirs"}">
              <p>${escapeHTML(m.text)}</p>
              <time>${m.time}</time>
            </div>`).join("")
        : `<div class="chat-start">
             ${avatarHTML(p, "avatar-lg")}
             <p>You matched with ${p.name}! Ask about <strong>${p.interests[0].toLowerCase()}</strong> to break the ice.</p>
           </div>`}
    </div>
    <form class="chat-form" id="chat-form">
      <label for="chat-input" class="visually-hidden">Message ${p.name}</label>
      <input id="chat-input" type="text" placeholder="Message ${p.name}…" autocomplete="off" maxlength="500" />
      <button type="submit" aria-label="Send">
        <svg viewBox="0 0 24 24" aria-hidden="true"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
      </button>
    </form>`;

  const threadEl = document.getElementById("chat-thread");
  threadEl.scrollTop = threadEl.scrollHeight;

  document.getElementById("chat-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const input = document.getElementById("chat-input");
    const text = input.value.trim();
    if (!text) return;
    const time = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    addMessage(p.id, { from: "me", text, time });
    renderAll();
    document.getElementById("chat-input").focus();
  });

  chatPanel.querySelector(".chat-back").addEventListener("click", () => {
    activeId = null;
    history.replaceState(null, "", "messages.html");
    layout.dataset.view = "list";
    renderSidebar();
  });
}

function renderAll() {
  renderSidebar();
  renderChat();
}

// Clicking any match or conversation opens it.
document.querySelector(".convo-sidebar").addEventListener("click", (event) => {
  const button = event.target.closest("[data-id]");
  if (!button) return;
  activeId = Number(button.dataset.id);
  history.replaceState(null, "", `messages.html?id=${activeId}`);
  renderAll();
});

renderAll();
