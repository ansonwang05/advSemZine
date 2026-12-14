// Messages page: new matches, conversation list, and the chat itself.
// Checks the server for new messages every few seconds while the page is open.
const layout = document.getElementById("messages");
const newMatchesEl = document.getElementById("new-matches");
const convoList = document.getElementById("convo-list");
const chatPanel = document.getElementById("chat-panel");
const POLL_MS = 4000;

let matches = [];
let activeId = Number(new URLSearchParams(location.search).get("id")) || null;
let thread = [];
let awaitingReply = false; // a demo profile's AI reply is on its way
let allowance = null; // free AI messages left and links balance (null when chatting with a real person)

const linksDialog = document.getElementById("links-dialog");

function renderSidebar() {
  const e = escapeHTML;
  const fresh = matches.filter((m) => !m.lastMessage);
  const talking = matches.filter((m) => m.lastMessage);

  newMatchesEl.innerHTML = fresh.length
    ? fresh.map(({ profile: p }) => `
        <button type="button" class="new-match" data-id="${p.id}">
          ${avatarHTML(p, "avatar-lg")}
          <span>${e(p.name)}</span>
        </button>`).join("")
    : `<p class="sidebar-empty">No new matches yet. <a href="discover.html">Keep discovering</a></p>`;

  convoList.innerHTML = talking.length
    ? talking.map(({ profile: p, lastMessage: last }) => `
        <li>
          <button type="button" class="convo" data-id="${p.id}" ${p.id === activeId ? 'aria-current="true"' : ""}>
            ${avatarHTML(p)}
            <span class="convo-text">
              <span class="convo-top"><strong>${e(p.name)}</strong><time>${formatTime(last.sentAt)}</time></span>
              <span class="convo-preview">${e((last.mine ? "You: " : "") + last.text)}</span>
            </span>
          </button>
        </li>`).join("")
    : `<li class="sidebar-empty">No conversations yet.</li>`;
}

function renderThread(profile) {
  const threadEl = document.getElementById("chat-thread");
  if (!threadEl) return;
  const e = escapeHTML;
  threadEl.innerHTML = thread.length
    ? thread.map((m) => `
        <div class="bubble ${m.mine ? "mine" : "theirs"}">
          <p>${e(m.text)}</p>
          <time>${formatTime(m.sentAt)}</time>
        </div>`).join("")
    : `<div class="chat-start">
         ${avatarHTML(profile, "avatar-lg")}
         <p>You matched with ${e(profile.name)}!${profile.isDemo
           ? ` This is a demo profile${profile.aiReplies ? " that replies with AI" : ""}.`
           : ""}${profile.interests.length
           ? ` Ask about <strong>${e(profile.interests[0].toLowerCase())}</strong> to break the ice.`
           : " Say hi 👋"}</p>
       </div>`;
  if (awaitingReply) {
    threadEl.insertAdjacentHTML("beforeend",
      `<div class="bubble theirs typing" aria-label="${e(profile.name)} is typing"><p><span></span><span></span><span></span></p></div>`);
  }
  threadEl.scrollTop = threadEl.scrollHeight;
}

// Build the chat panel for one match (header, thread, and message box).
async function openChat(id) {
  activeId = id;
  awaitingReply = false;
  history.replaceState(null, "", `messages.html?id=${id}`);
  renderSidebar();

  let data;
  try {
    data = await api(`/api/messages/${id}`);
  } catch {
    closeChat();
    return;
  }
  const p = data.profile;
  thread = data.messages;
  allowance = data.allowance;
  layout.dataset.view = "chat";

  chatPanel.innerHTML = `
    <header class="chat-header">
      <button type="button" class="chat-back" aria-label="Back to conversations">
        <svg viewBox="0 0 24 24" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>
      </button>
      ${avatarHTML(p)}
      <div>
        <h2>${escapeHTML(p.name)}${p.isDemo ? ' <span class="demo-badge">Demo</span>' : ""}</h2>
        <p>${[p.age, p.city].filter(Boolean).map(escapeHTML).join(" · ")}</p>
      </div>
    </header>
    <div class="chat-thread" id="chat-thread"></div>
    <div class="links-meter" id="links-meter" hidden></div>
    <form class="chat-form" id="chat-form">
      <label for="chat-input" class="visually-hidden">Message ${escapeHTML(p.name)}</label>
      <input id="chat-input" type="text" placeholder="Message ${escapeHTML(p.name)}…" autocomplete="off" maxlength="500" />
      <button type="submit" aria-label="Send">
        <svg viewBox="0 0 24 24" aria-hidden="true"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
      </button>
    </form>`;
  renderThread(p);
  renderMeter();

  const input = document.getElementById("chat-input");
  document.getElementById("chat-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    try {
      const result = await api(`/api/messages/${id}`, { method: "POST", body: { text } });
      thread.push(result.message);
      allowance = result.allowance;
      renderMeter();
      if (p.aiReplies) waitForReply(p);
      renderThread(p);
      loadMatches();
    } catch (error) {
      input.value = text; // keep what they typed so they can retry
      if (error.data?.needLinks) {
        allowance = error.data.allowance;
        renderMeter();
        openLinksDialog(`You've used your ${allowance.freeLimit} free messages. Each message costs ${plural(allowance.cost, "link")} after that.`);
        return;
      }
      alert(error.message);
    }
    input.focus();
  });

  chatPanel.querySelector(".chat-back").addEventListener("click", closeChat);
}

// The line above the message box: free messages left, or the links balance.
function renderMeter() {
  const meter = document.getElementById("links-meter");
  if (!meter) return;
  meter.hidden = !allowance;
  if (!allowance) return;
  const { freeLeft, freeLimit, links, cost, moreFreeAt, spentCents } = allowance;
  const status = freeLeft > 0
    ? `<strong>${freeLeft} of ${freeLimit}</strong> free messages left`
    : `${plural(cost, "link")} per message${moreFreeAt ? ` · next free one ${clockTime(moreFreeAt)}` : ""}`;
  const spent = spentCents > 0 ? ` · <span class="links-spent">${money(spentCents)} spent</span>` : "";
  meter.innerHTML = `
    <span>${status}${spent}</span>
    <button type="button" class="links-balance" aria-label="You have ${plural(links, "link")}. Get more">
      🔗 ${links} <span>Get links</span>
    </button>`;
  meter.querySelector(".links-balance").addEventListener("click", () => openLinksDialog());
}

async function openLinksDialog(reason) {
  let info;
  try {
    info = await api("/api/links");
  } catch (error) {
    alert(error.message);
    return;
  }
  document.getElementById("links-text").textContent =
    `${reason ? reason + " " : ""}You have ${plural(info.links, "link")}.`;
  document.getElementById("links-spent").innerHTML = spendingHTML(info);
  document.getElementById("links-packs").innerHTML = info.packs.map((pack) => `
    <button type="button" class="links-pack" data-pack="${escapeHTML(pack.id)}">
      ${pack.tag ? `<span class="links-pack-tag">${escapeHTML(pack.tag)}</span>` : ""}
      <strong>+${pack.links}</strong> links
      <span class="links-pack-price">${money(pack.priceCents)}</span>
    </button>`).join("");
  if (!linksDialog.open) linksDialog.showModal();
}

document.getElementById("links-packs").addEventListener("click", async (event) => {
  const button = event.target.closest("[data-pack]");
  if (!button) return;
  try {
    const result = await api("/api/links/buy", { method: "POST", body: { pack: button.dataset.pack } });
    if (allowance) allowance = result;
    renderMeter();
    linksDialog.close();
    document.getElementById("chat-input")?.focus();
  } catch (error) {
    alert(error.message);
  }
});

document.getElementById("links-close").addEventListener("click", () => linksDialog.close());

// The running total of pretend money, and what each paid message has cost on average.
function spendingHTML({ spentCents, centsPerMessage }) {
  if (!spentCents) return "";
  return `You've spent <strong>${money(spentCents)}</strong> on links so far. ` +
    `Each message is costing you about <strong>${money(centsPerMessage)}</strong>.`;
}

function money(cents) {
  return (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

// "at 3:03 PM", or "tomorrow at 3:03 PM" when it isn't today.
function clockTime(iso) {
  const date = new Date(iso);
  const time = date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  return date.toDateString() === new Date().toDateString() ? `at ${time}` : `tomorrow at ${time}`;
}

function closeChat() {
  activeId = null;
  allowance = null;
  history.replaceState(null, "", "messages.html");
  layout.dataset.view = "list";
  renderSidebar();
}

async function loadMatches() {
  try {
    matches = await api("/api/matches");
    renderSidebar();
  } catch {
    /* keep showing what we have */
  }
}

// Fetch the open conversation again and redraw only if something new arrived.
async function refreshThread() {
  if (!activeId || document.hidden) return;
  try {
    const data = await api(`/api/messages/${activeId}`);
    if (data.messages.at(-1)?.id !== thread.at(-1)?.id) {
      thread = data.messages;
      if (thread.at(-1) && !thread.at(-1).mine) awaitingReply = false;
      renderThread(data.profile);
    }
  } catch {
    /* try again next time */
  }
}

// After messaging a demo profile, show "typing…" and check quickly for its AI reply.
async function waitForReply(profile) {
  awaitingReply = true;
  const chatId = activeId;
  for (let i = 0; i < 20 && awaitingReply && activeId === chatId; i++) {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await refreshThread();
  }
  if (awaitingReply && activeId === chatId) {
    awaitingReply = false; // gave up (e.g. the AI service failed)
    renderThread(profile);
  }
}

// Clicking any match or conversation opens it.
document.querySelector(".convo-sidebar").addEventListener("click", (event) => {
  const button = event.target.closest("[data-id]");
  if (button) openChat(Number(button.dataset.id));
});

(async () => {
  await loadMatches();
  if (activeId) openChat(activeId);
  setInterval(() => {
    if (document.hidden) return;
    loadMatches();
    refreshThread();
  }, POLL_MS);
})();
