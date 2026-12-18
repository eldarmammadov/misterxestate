"use strict";
const language = document.querySelector("#language");
const navigation = document.querySelector("#navigation");
const menuButton = document.querySelector(".menu-button");
const page = document.body.dataset.page || "home";
const serviceIndex = page.startsWith("service-") ? Number(page.split("-")[1]) : null;
const dialog = document.querySelector("#detail");
const callbackForm = document.querySelector("#callback-form");
const callbackPhone = document.querySelector("#callback-phone");
const serviceSelect = document.querySelector("#service-select");
const callbackStatus = document.querySelector("#callback-status");
const callbackTelegram = document.querySelector("#callback-telegram");
const callbackButton = callbackForm?.querySelector("button");
const callbackServices = ["villa", "watch", "guest_concierge", "decoration", "sale_preparation", "rent_preparation", "homecoming", "move_in", "apartment"];
const conceptImages = ["villa", "interior", "bedroom"];
const telegramContact = "https://t.me/+994107157513";
let callbackState = "";
let submittedService = "";

function renderCallbackStatus() {
  if (!callbackForm) return;
  const words = translations[language.value];
  const sending = callbackState === "callbackSending";
  callbackStatus.textContent = words[callbackState] || "";
  callbackButton.textContent = words[sending ? "callbackSending" : "callbackSend"];
  callbackButton.disabled = sending || callbackState === "callbackSuccess";
  callbackPhone.disabled = callbackButton.disabled;
  if (serviceSelect) serviceSelect.disabled = sending;
}

function setLanguage(code) {
  const words = translations[code];
  document.documentElement.lang = code;
  language.value = code;
  document.querySelector("#active-language").textContent = code.toUpperCase();
  const label = serviceIndex === null ? words[page] : words.cards[serviceIndex][0];
  document.title = page === "home" ? "Mister X Estate | " + words.region : label + " | Mister X Estate";
  navigation.setAttribute("aria-label", words.navigation);
  document.querySelector(".close")?.setAttribute("aria-label", words.close);
  document.querySelectorAll("[data-t]").forEach(element => {
    if (typeof words[element.dataset.t] === "string") element.textContent = words[element.dataset.t];
  });
  document.querySelectorAll("[data-aria]").forEach(element => {
    element.setAttribute("aria-label", words[element.dataset.aria]);
  });
  document.querySelectorAll("[data-rich]").forEach(element => {
    const [first, accent] = words[element.dataset.rich];
    const emphasis = document.createElement("em");
    emphasis.textContent = accent;
    const phrase = document.createElement("span");
    phrase.append(first + " ", emphasis);
    element.replaceChildren(phrase);
  });
  document.querySelectorAll("[data-card]").forEach(element => {
    const [title, description] = words.cards[Number(element.dataset.card)];
    element.querySelector("h3").textContent = title;
    element.querySelector("p").textContent = description;
  });
  document.querySelectorAll("[data-value]").forEach(element => {
    element.querySelector("span").textContent = words.values[Number(element.dataset.value)];
  });
  document.querySelectorAll("[data-concept]").forEach(element => {
    element.querySelector("h3").textContent = words.concepts[Number(element.dataset.concept)];
  });
  document.querySelectorAll("[data-preparation-title]").forEach(element => {
    element.textContent = words.cards[Number(element.dataset.preparationTitle)][0];
  });
  document.querySelectorAll("[data-service-option]").forEach(element => {
    element.textContent = words.cards[Number(element.dataset.serviceOption)][0];
  });
  if (serviceIndex !== null) {
    document.querySelectorAll("[data-service-text]").forEach(element => {
      element.textContent = words.cards[serviceIndex][Number(element.dataset.serviceText)];
    });
    const image = document.querySelector("[data-service-alt]");
    if (image) image.alt = words.cards[serviceIndex][0];
  }
  renderCallbackStatus();
}

let previousLanguage;
try { previousLanguage = localStorage.getItem("mister-x-language"); } catch {}
setLanguage(Object.hasOwn(translations, previousLanguage) ? previousLanguage : "az");

language.addEventListener("change", () => {
  setLanguage(language.value);
  try { localStorage.setItem("mister-x-language", language.value); } catch {}
});

function closeMenu() {
  navigation.classList.remove("open");
  menuButton.setAttribute("aria-expanded", "false");
}
menuButton.addEventListener("click", () => {
  menuButton.setAttribute("aria-expanded", String(navigation.classList.toggle("open")));
});
navigation.addEventListener("click", event => {
  if (event.target.closest("a")) closeMenu();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && navigation.classList.contains("open")) {
    closeMenu();
    menuButton.focus();
  }
});

if (dialog) {
  dialog.setAttribute("aria-labelledby", "detail-title");
  dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
  });
  document.querySelectorAll("[data-concept]").forEach(card => {
    card.addEventListener("click", () => {
      const index = Number(card.dataset.concept);
      const title = translations[language.value].concepts[index];
      const image = dialog.querySelector("#detail-image");
      image.src = "/static/assets/" + conceptImages[index] + ".webp";
      image.alt = title;
      dialog.querySelector("#detail-title").textContent = title;
      dialog.showModal();
    });
  });
}

if (callbackForm) {
  if (serviceSelect) {
    const service = new URLSearchParams(location.search).get("service");
    if (callbackServices.includes(service)) serviceSelect.value = service;
  }
  const quoteFields = callbackForm.querySelector("#quote-fields");
  function updateQuoteFields() {
    if (!quoteFields) return;
    const selected = callbackForm.dataset.callbackService || serviceSelect?.value;
    const show = selected === "villa" || selected === "apartment";
    quoteFields.hidden = !show;
    quoteFields.disabled = !show;
  }
  updateQuoteFields();
  serviceSelect?.addEventListener("change", updateQuoteFields);
  callbackForm.addEventListener("input", () => {
    if (callbackState === "callbackSending") return;
    callbackState = "";
    if (callbackTelegram.hasAttribute("data-direct")) {
      callbackTelegram.href = telegramContact;
    } else {
      callbackTelegram.hidden = true;
      callbackTelegram.removeAttribute("href");
    }
    renderCallbackStatus();
  });
  callbackForm.addEventListener("submit", async event => {
    event.preventDefault();
    if (callbackButton.disabled) return;

    const phone = callbackPhone.value.trim();
    const service = callbackForm.dataset.callbackService || serviceSelect?.value;
    if (!callbackServices.includes(service)) return;
    const area = quoteFields && !quoteFields.disabled ? quoteFields.querySelector("input").value : "";
    const work = quoteFields && !quoteFields.disabled ? quoteFields.querySelector("textarea").value.trim() : "";
    submittedService = service;
    callbackState = "callbackSending";
    renderCallbackStatus();

    let result = "callbackError";
    try {
      const response = await fetch(callbackForm.action, {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content},
        body: JSON.stringify({phone, service, area:area ? Number(area) : undefined, work:work || undefined, arrivalDate: document.querySelector("#arrival-date")?.value || undefined}),
        signal: AbortSignal.timeout(12000)
      });
      const receipt = await response.json();
      if (response.status === 201 && receipt.saved === true) result = "callbackSuccess";
      if (response.status === 422) result = "callbackInvalid";
    } catch {}

    callbackState = result;
    if (result === "callbackSuccess") {
      const words = translations[language.value];
      const serviceTitle = words.cards[callbackServices.indexOf(submittedService)][0];
      const message = words.telegramIntro + "\n" + words.serviceLabel + ": " + serviceTitle;
      callbackTelegram.href = telegramContact + "?text=" + encodeURIComponent(message);
      callbackTelegram.hidden = false;
      callbackPhone.value = "";
    }
    renderCallbackStatus();
    if (result === "callbackInvalid") callbackPhone.focus();
  });
}
