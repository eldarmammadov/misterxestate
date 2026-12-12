const serviceAssets = [
  ["villa", "villa"], ["watch", "watch"], ["bedroom", "stay"],
  ["interior", "decor"], ["estate", "estate"]
];
const valueIcons = ["gem", "stack", "person", "lock", "star"];
const conceptImages = ["villa", "interior", "bedroom"];
const language = document.querySelector("#language");
const serviceSelect = document.querySelector("#service-select");
const navigation = document.querySelector("#navigation");
const menuButton = document.querySelector(".menu-button");
const dialog = document.querySelector("#detail");
const detailImage = document.querySelector("#detail-image");
const callbackForm = document.querySelector("#callback-form");
const callbackPhone = document.querySelector("#callback-phone");
const callbackStatus = document.querySelector("#callback-status");
const callbackTelegram = document.querySelector("#callback-telegram");
const telegramContact = "https://t.me/+994107157513";
const callbackButton = callbackForm.querySelector("button");
const callbackServices = ["villa", "watch", "rental", "decoration", "real_estate"];
let callbackState = "";
let callbackOpenCount = 0;
const form = document.querySelector("#request-form");
const formStatus = document.querySelector("#form-status");
let copyStatus = "";
let copyText = "";

function imagePath(name) {
  return "assets/" + name + ".webp";
}

function icon(name) {
  return '<svg class="icon" aria-hidden="true" viewBox="0 0 32 32"><use href="#i-' + name + '"></use></svg>';
}

function setLanguage(code) {
  const words = translations[code];
  const selected = serviceSelect.value;
  document.documentElement.lang = code;
  language.value = code;
  document.querySelector("#active-language").textContent = code.toUpperCase();
  document.title = "Mister X Estate | " + words.region;
  navigation.setAttribute("aria-label", words.navigation);
  document.querySelector(".close").setAttribute("aria-label", words.close);
  document.querySelectorAll("[data-t]").forEach((element) => {
    element.textContent = words[element.dataset.t];
  });
  document.querySelectorAll("[data-rich]").forEach((element) => {
    const [first, accent] = words[element.dataset.rich];
    const emphasis = document.createElement("em");
    emphasis.textContent = accent;
    const phrase = document.createElement("span");
    phrase.append(first + " ", emphasis);
    element.replaceChildren(phrase);
  });

  document.querySelector("#service-cards").innerHTML = words.cards.map(([title, description], index) => {
    const [image, symbol] = serviceAssets[index];
    return `<button type="button" class="service-card" data-detail="${index}">
      <img class="card-image" src="${imagePath(image)}" alt="" loading="lazy">
      ${icon(symbol)}<h3>${title}</h3><p>${description}</p><span class="card-more">${words.more}</span>
    </button>`;
  }).join("");
  document.querySelector("#values").innerHTML = words.values.map((value, index) =>
    `<div class="value">${icon(valueIcons[index])}${value}</div>`
  ).join("");
  document.querySelector("#portfolio-grid").innerHTML = words.concepts.map((title, index) =>
    `<button type="button" class="portfolio-card" data-concept="${index}"><img src="${imagePath(conceptImages[index])}" alt="" loading="lazy"><h3>${title}</h3></button>`
  ).join("");
  serviceSelect.replaceChildren(new Option(words.choose, ""), ...words.cards.map(([title], index) => new Option(title, String(index))));
  serviceSelect.value = selected;
  renderFormStatus();
  renderCallbackStatus();
}

function renderFormStatus() {
  const words = translations[language.value];
  formStatus.textContent = copyStatus === "manual" ? words.manual + "\n" + copyText : (words[copyStatus] || "");
}

function showDetail(image, title, text, serviceIndex) {
  detailImage.src = imagePath(image);
  document.querySelector("#detail-title").textContent = title;
  document.querySelector("#detail-text").textContent = text;
  callbackOpenCount += 1;
  callbackForm.reset();
  callbackTelegram.hidden = true;
  callbackTelegram.removeAttribute("href");
  callbackForm.hidden = serviceIndex === undefined;
  callbackForm.dataset.callbackService = callbackServices[serviceIndex] || "";
  callbackState = "";
  renderCallbackStatus();
  dialog.showModal();
}

function updateNavigation() {
  const current = location.hash || "#home";
  navigation.querySelectorAll("a").forEach((link) => {
    const active = link.hash === current;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  });
}

function closeMenu() {
  navigation.classList.remove("open");
  menuButton.setAttribute("aria-expanded", "false");
}

let previousLanguage;
try {
  previousLanguage = localStorage.getItem("mister-x-language");
} catch {}
setLanguage(Object.hasOwn(translations, previousLanguage) ? previousLanguage : "az");
updateNavigation();

language.addEventListener("change", () => {
  setLanguage(language.value);
  try {
    localStorage.setItem("mister-x-language", language.value);
  } catch {}
});
menuButton.addEventListener("click", () => {
  menuButton.setAttribute("aria-expanded", String(navigation.classList.toggle("open")));
});
navigation.addEventListener("click", (event) => {
  if (event.target.closest("a")) closeMenu();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && navigation.classList.contains("open")) {
    closeMenu();
    menuButton.focus();
  }
});
window.addEventListener("hashchange", updateNavigation);

document.addEventListener("click", (event) => {
  const serviceCard = event.target.closest("[data-detail]");
  const conceptCard = event.target.closest("[data-concept]");
  const serviceLink = event.target.closest("[data-service]");
  const words = translations[language.value];
  if (serviceCard) {
    const index = serviceCard.dataset.detail;
    const [title, , details] = words.cards[index];
    showDetail(serviceAssets[index][0], title, details, index);
  }
  if (conceptCard) {
    const index = conceptCard.dataset.concept;
    showDetail(conceptImages[index], words.concepts[index], "");
  }
  if (serviceLink && serviceLink.dataset.service !== "") {
    serviceSelect.value = serviceLink.dataset.service;
    if (dialog.open) dialog.close();
  }
});
dialog.setAttribute("aria-labelledby", "detail-title");
dialog.addEventListener("click", (event) => {
  if (event.target === dialog) dialog.close();
});

form.addEventListener("input", () => {
  copyStatus = "";
  renderFormStatus();
});
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const words = translations[language.value];
  const values = new FormData(form);
  copyText = "Mister X Estate\n" + words.name + ": " + values.get("name").trim()
    + "\n" + words.service + ": " + words.cards[values.get("service")][0]
    + "\n\n" + values.get("message").trim();
  try {
    await navigator.clipboard.writeText(copyText);
    copyStatus = "copied";
  } catch {
    copyStatus = "manual";
  }
  renderFormStatus();
});


function renderCallbackStatus() {
  const words = translations[language.value];
  const sending = callbackState === "callbackSending";
  callbackStatus.textContent = callbackState ? words[callbackState] : "";
  callbackButton.textContent = words[sending ? "callbackSending" : "callbackSend"];
  callbackButton.disabled = sending || callbackState === "callbackSuccess";
  callbackPhone.disabled = callbackButton.disabled;
}

callbackPhone.addEventListener("input", () => {
  callbackState = "";
  renderCallbackStatus();
});

callbackForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (callbackButton.disabled) return;

  const openCount = callbackOpenCount;
  const phone = callbackPhone.value.trim();
  const service = callbackForm.dataset.callbackService;
  const body = JSON.stringify({ phone, service });
  callbackState = "callbackSending";
  renderCallbackStatus();

  let result = "callbackError";
  try {
    const response = await fetch("/api/callback-requests", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      signal: AbortSignal.timeout(12000)
    });
    const receipt = await response.json();
    if (response.status === 201 && receipt.saved === true) result = "callbackSuccess";
    if (response.status === 422) result = "callbackInvalid";
  } catch {}

  if (openCount !== callbackOpenCount) return;
  callbackState = result;
  if (result === "callbackSuccess") {
    const serviceTitle = translations.az.cards[callbackServices.indexOf(service)][0];
    const message = "Salam, Mister X Estate. Geri zəng üçün müraciət etmək istəyirəm.\n"
      + "Xidmət: " + serviceTitle + "\nƏlaqə nömrəm: " + phone;
    callbackTelegram.href = telegramContact + "?text=" + encodeURIComponent(message);
    callbackTelegram.hidden = false;
    callbackForm.reset();
  }
  renderCallbackStatus();
  if (result === "callbackInvalid") callbackPhone.focus();
});
