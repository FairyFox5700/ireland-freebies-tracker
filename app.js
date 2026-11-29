const state = {
  offers: [],
  type: "all",
  query: "",
  category: "all",
  requirement: "all",
  sort: "closing",
  saved: new Set(JSON.parse(localStorage.getItem("free-finds-saved") || "[]")),
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const results = $("#results");
const template = $("#offer-template");

const safeDate = (value) => value ? new Date(`${value}T12:00:00`) : null;
const daysUntil = (value) => value ? Math.ceil((safeDate(value) - new Date()) / 86400000) : null;
const formatDate = (value) => safeDate(value)?.toLocaleDateString("en-IE", { day: "numeric", month: "short", year: "numeric" });

function deadlineText(item) {
  if (!item.expires) return { text: "Ongoing / check stock", urgent: false };
  const days = daysUntil(item.expires);
  if (days < 0) return { text: "Expired", urgent: true };
  if (days === 0) return { text: "Closes today", urgent: true };
  if (days === 1) return { text: "Closes tomorrow", urgent: true };
  if (days <= 7) return { text: `Closes in ${days} days`, urgent: true };
  return { text: `Closes ${formatDate(item.expires)}`, urgent: false };
}

function trustChips(item) {
  const chips = [];
  chips.push({ label: item.chanceToWin ? "Chance to win" : "Free item · eligibility applies", good: !item.chanceToWin });
  if (item.noPurchase) chips.push({ label: "No purchase", good: true });
  item.requirements.forEach((label) => chips.push({ label, good: false }));
  return chips;
}

function matches(item) {
  const haystack = `${item.title} ${item.summary} ${item.category} ${item.howToClaim}`.toLowerCase();
  const typeOk = state.type === "all" || item.type === state.type || (state.type === "saved" && state.saved.has(item.id));
  const categoryOk = state.category === "all" || item.category === state.category;
  const requirementOk = state.requirement === "all"
    || (state.requirement === "none" && !item.requirements.some((x) => ["Account or membership", "App", "Social media"].includes(x)))
    || item.requirements.includes(state.requirement);
  return typeOk && categoryOk && requirementOk && haystack.includes(state.query);
}

function sorted(items) {
  return [...items].sort((a, b) => {
    if (state.sort === "checked") return (b.sourceChecked || "").localeCompare(a.sourceChecked || "");
    if (state.sort === "items") return (a.type === b.type ? 0 : a.type === "free-item" ? -1 : 1) || (a.expires || "9999").localeCompare(b.expires || "9999");
    return (a.expires || "9999-12-31").localeCompare(b.expires || "9999-12-31");
  });
}

function render() {
  const visible = sorted(state.offers.filter(matches));
  results.replaceChildren();
  $("#result-count").textContent = visible.length;
  $("#result-label").textContent = visible.length === 1 ? "find" : "finds";
  $("#stat-saved").textContent = state.saved.size;

  if (!visible.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.innerHTML = "<h2>No matching finds</h2><p>Try clearing a filter. New offers are checked each day.</p>";
    results.append(empty);
    results.setAttribute("aria-busy", "false");
    return;
  }

  visible.forEach((item) => {
    const node = template.content.cloneNode(true);
    const card = node.querySelector(".offer-card");
    card.dataset.id = item.id;
    if (state.saved.has(item.id)) card.classList.add("saved");

    const image = node.querySelector(".offer-image");
    if (item.imageUrl) {
      image.src = item.imageUrl;
      image.alt = "";
      image.addEventListener("load", () => {
        if (image.naturalHeight > image.naturalWidth * 1.15) image.classList.add("contain");
      });
      image.addEventListener("error", () => {
        image.closest(".offer-image-wrap").classList.add("image-missing");
      });
    } else {
      image.closest(".offer-image-wrap").classList.add("image-missing");
    }
    node.querySelector(".offer-badge").textContent = item.badge;
    node.querySelector(".category").textContent = item.category;
    const deadline = deadlineText(item);
    const deadlineNode = node.querySelector(".deadline");
    deadlineNode.textContent = deadline.text;
    deadlineNode.classList.toggle("urgent", deadline.urgent);
    node.querySelector(".offer-title").textContent = item.title;
    node.querySelector(".offer-summary").textContent = item.summary;
    node.querySelector(".claim-copy").textContent = item.howToClaim;
    node.querySelector(".location").textContent = item.location;
    node.querySelector(".checked").textContent = item.sourceChecked ? formatDate(item.sourceChecked) : "Date unavailable";

    const trustRow = node.querySelector(".trust-row");
    trustChips(item).forEach(({ label, good }) => {
      const chip = document.createElement("span");
      chip.className = `trust-chip${good ? " good" : ""}`;
      chip.textContent = label;
      trustRow.append(chip);
    });

    const official = node.querySelector(".primary-action");
    official.href = item.officialUrl;
    official.setAttribute("aria-label", `Open official offer for ${item.title}`);
    const source = node.querySelector(".source-link");
    source.href = item.listingUrl;
    source.textContent = "Read verified listing on Freebie.ie ↗";

    const save = node.querySelector(".save-button");
    const isSaved = state.saved.has(item.id);
    save.setAttribute("aria-pressed", String(isSaved));
    save.innerHTML = `<span aria-hidden="true">${isSaved ? "★" : "☆"}</span> ${isSaved ? "Saved" : "Save"}`;
    save.addEventListener("click", () => toggleSaved(item.id));
    results.append(node);
  });
  results.setAttribute("aria-busy", "false");
}

function toggleSaved(id) {
  state.saved.has(id) ? state.saved.delete(id) : state.saved.add(id);
  localStorage.setItem("free-finds-saved", JSON.stringify([...state.saved]));
  render();
}

function populateCategories() {
  const category = $("#category");
  [...new Set(state.offers.map((item) => item.category))].sort().forEach((value) => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    category.append(option);
  });
}

function setType(type) {
  state.type = type;
  $$(".tab").forEach((tab) => {
    const active = tab.dataset.type === type;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-pressed", String(active));
  });
  render();
}

function clearFilters() {
  state.query = "";
  state.category = "all";
  state.requirement = "all";
  state.sort = "closing";
  $("#search").value = "";
  $("#category").value = "all";
  $("#requirement").value = "all";
  $("#sort").value = "closing";
  setType("all");
}

function wireControls() {
  $$(".tab").forEach((button) => button.addEventListener("click", () => setType(button.dataset.type)));
  $("#search").addEventListener("input", (event) => { state.query = event.target.value.trim().toLowerCase(); render(); });
  $("#category").addEventListener("change", (event) => { state.category = event.target.value; render(); });
  $("#requirement").addEventListener("change", (event) => { state.requirement = event.target.value; render(); });
  $("#sort").addEventListener("change", (event) => { state.sort = event.target.value; render(); });
  $("#clear-filters").addEventListener("click", clearFilters);
}

async function init() {
  wireControls();
  try {
    const response = await fetch("data.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data.offers)) throw new Error("Invalid data format");
    state.offers = data.offers.filter((item) => !item.expires || daysUntil(item.expires) >= 0);
    populateCategories();
    $("#stat-total").textContent = state.offers.length;
    $("#stat-items").textContent = state.offers.filter((item) => item.type === "free-item").length;
    $("#stat-draws").textContent = state.offers.filter((item) => item.type === "competition").length;
    const generated = new Date(data.generatedAt);
    $("#freshness").textContent = `Updated ${generated.toLocaleDateString("en-IE", { day: "numeric", month: "short" })} · daily check`;
    render();
  } catch (error) {
    console.error(error);
    results.innerHTML = '<div class="error-state"><h2>Latest offers could not load</h2><p>Refresh the page in a moment. The last good dataset remains protected from failed updates.</p></div>';
    results.setAttribute("aria-busy", "false");
    $("#freshness").textContent = "Update status unavailable";
  }
}

init();
