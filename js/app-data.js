// Sample data and storage helpers for the signed-in pages.
// There's no backend yet, so everything lives in this file and in localStorage.
// When a real server is added, these functions are what get replaced.

const SAMPLE_PROFILES = [
  { id: 1, name: "Maya", age: 27, city: "Chicago, IL", job: "Pediatric nurse",
    bio: "Weekend hiker, weekday coffee snob. Looking for someone to split dumplings with.",
    interests: ["Hiking", "Coffee", "Board games"], colors: ["#e8748f", "#f47c6e"], likesYou: true },
  { id: 2, name: "Jordan", age: 29, city: "Austin, TX", job: "Product designer",
    bio: "I will absolutely judge your playlist, but kindly. Live music any night of the week.",
    interests: ["Live music", "Design", "Tacos"], colors: ["#7db8ec", "#1e7a8c"], likesYou: true },
  { id: 3, name: "Priya", age: 26, city: "Seattle, WA", job: "Software engineer",
    bio: "Rainy-day reader and sunny-day kayaker. Tell me your favorite book and why.",
    interests: ["Reading", "Kayaking", "Cooking"], colors: ["#f47c6e", "#e8748f"], likesYou: false },
  { id: 4, name: "Sam", age: 31, city: "Denver, CO", job: "High school teacher",
    bio: "Teaching history by day, losing at trivia by night. Dog person, cat tolerant.",
    interests: ["Trivia", "Dogs", "Skiing"], colors: ["#1e7a8c", "#7db8ec"], likesYou: true },
  { id: 5, name: "Elena", age: 28, city: "Miami, FL", job: "Architect",
    bio: "Sketchbook always in my bag. Beach sunsets and long walks through old neighborhoods.",
    interests: ["Architecture", "Beach", "Salsa"], colors: ["#e8748f", "#7db8ec"], likesYou: false },
  { id: 6, name: "Chris", age: 30, city: "New York, NY", job: "Chef",
    bio: "I'll cook, you pick the movie. Fair trade? Always hunting for the best bagel.",
    interests: ["Cooking", "Film", "Running"], colors: ["#f47c6e", "#1e7a8c"], likesYou: true },
  { id: 7, name: "Ava", age: 25, city: "Los Angeles, CA", job: "Photographer",
    bio: "Golden hour enthusiast. Will make you stop the car for a good view.",
    interests: ["Photography", "Road trips", "Yoga"], colors: ["#7db8ec", "#e8748f"], likesYou: false },
  { id: 8, name: "Noah", age: 32, city: "Portland, OR", job: "Physical therapist",
    bio: "Trail runner, amateur baker, and the friend who always brings snacks.",
    interests: ["Running", "Baking", "Camping"], colors: ["#1e7a8c", "#f47c6e"], likesYou: true },
];

// Who you've already matched with, and the starting conversations.
const DEFAULT_MATCHES = [2, 4, 6];
const DEFAULT_MESSAGES = {
  2: [
    { from: "them", text: "Okay, your profile says you love live music. Best concert you've ever been to?", time: "Yesterday" },
    { from: "me", text: "Easy, a tiny jazz show in a basement bar. Ten people there and it was perfect.", time: "Yesterday" },
    { from: "them", text: "That's the dream. There's a spot like that near me, we should go sometime 👀", time: "9:41 AM" },
  ],
  4: [
    { from: "them", text: "Hi! I have to know: are you a trivia person?", time: "Mon" },
  ],
};

const DEFAULT_USER = {
  firstName: "You", gender: "", seeking: "", birthdate: "",
  city: "", job: "", bio: "", interests: [],
};

const Store = {
  get(key, fallback) {
    try {
      const value = localStorage.getItem(key);
      return value ? JSON.parse(value) : fallback;
    } catch {
      return fallback;
    }
  },
  set(key, value) {
    localStorage.setItem(key, JSON.stringify(value));
  },
};

function getUser() {
  return { ...DEFAULT_USER, ...Store.get("duo-user", {}) };
}

function saveUser(user) {
  Store.set("duo-user", user);
}

function getMatches() {
  return Store.get("duo-matches", DEFAULT_MATCHES);
}

function addMatch(id) {
  const matches = getMatches();
  if (!matches.includes(id)) Store.set("duo-matches", [id, ...matches]);
}

function getMessages() {
  return Store.get("duo-messages", DEFAULT_MESSAGES);
}

function addMessage(id, message) {
  const all = getMessages();
  all[id] = [...(all[id] || []), message];
  Store.set("duo-messages", all);
}

function profileById(id) {
  return SAMPLE_PROFILES.find((p) => p.id === Number(id));
}

function ageFrom(dateString) {
  if (!dateString) return null;
  const birth = new Date(dateString + "T00:00");
  const today = new Date();
  let age = today.getFullYear() - birth.getFullYear();
  if (today < new Date(today.getFullYear(), birth.getMonth(), birth.getDate())) age--;
  return age;
}

// Escape user-typed text before putting it into HTML.
function escapeHTML(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

// A round avatar with the person's initial on their gradient.
function avatarHTML(person, size = "") {
  const [a, b] = person.colors || ["#e8748f", "#1e7a8c"];
  const initial = escapeHTML((person.name || person.firstName || "?").charAt(0).toUpperCase());
  return `<span class="avatar ${size}" style="--a:${a};--b:${b}" aria-hidden="true">${initial}</span>`;
}

// Put the signed-in user's avatar in the header on every app page.
document.addEventListener("DOMContentLoaded", () => {
  const slot = document.querySelector("[data-user-avatar]");
  if (slot) slot.outerHTML = avatarHTML(getUser(), "avatar-sm");
});
