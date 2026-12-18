"use strict";
const accessPanel = document.querySelector("#account-access");
const memberPanel = document.querySelector("#member-area");
const memberForm = document.querySelector("#member-form");
const memberName = document.querySelector("#member-name");
const memberEmail = document.querySelector("#member-email");
const subscription = document.querySelector("#member-subscription");
const accountStatus = document.querySelector("#account-status");
const membershipStatus = document.querySelector("#membership-status");
const saveMember = memberForm.querySelector("button");

function displayText(element, key) {
  element.dataset.t = key;
  element.textContent = translations[language.value][key] || "";
}

function renderMember(data) {
  document.querySelector("#register-start").hidden = true;
  accessPanel.hidden = true;
  memberPanel.hidden = false;
  memberName.value = data.name;
  memberEmail.value = data.email;
  subscription.checked = data.subscribed;
  membershipStatus.hidden = !data.registered;
  displayText(document.querySelector("#member-heading"), data.registered ? "profileTitle" : "join");
  displayText(saveMember, data.registered ? "save" : "finish");
  displayText(membershipStatus, data.subscribed ? "enrolled" : "paused");
}

async function loadMember() {
  try {
    const response = await fetch("/api/member", {cache:"no-store"});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (data.signedIn) {
      if (!data.registered && new URLSearchParams(location.search).get("register") === "1") {
        try {
          const draft = JSON.parse(sessionStorage.getItem("mx-registration") || "null");
          if (draft?.email === data.email.toLowerCase() && draft.expires > Date.now()) data.name = draft.name;
        } catch {}
      }
      try { sessionStorage.removeItem("mx-registration"); } catch {}
      renderMember(data);
    }
    else {
      memberPanel.hidden = true;
      accessPanel.hidden = !document.querySelector("#register-start").hidden;
      memberForm.reset();
      memberEmail.value = "";
    }
  } catch {
    displayText(accountStatus, "accountError");
  }
}
memberForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (saveMember.disabled) return;
  saveMember.disabled = true;
  displayText(accountStatus, "loading");
  try {
    const response = await fetch("/api/member", {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({name:memberName.value.trim(), subscribed:subscription.checked})
    });
    if (response.status === 401) {
      location.assign("/signin-with-chatgpt?return_to=%2Faccount.html");
      return;
    }
    if (!response.ok) throw new Error();
    renderMember(await response.json());
    displayText(accountStatus, "profileSaved");
  } catch {
    displayText(accountStatus, "accountError");
  } finally {
    saveMember.disabled = false;
  }
});
window.addEventListener("pageshow", loadMember);

const registerStart = document.querySelector("#register-start");
const registerLink = document.querySelector("#register-link");
registerLink.addEventListener("click", event => {
  event.preventDefault();
  accessPanel.hidden = true;
  registerStart.hidden = false;
  document.querySelector("#register-name").focus();
});
document.querySelector("#register-form").addEventListener("submit", event => {
  event.preventDefault();
  const draft = {
    name: document.querySelector("#register-name").value.trim(),
    email: document.querySelector("#register-email").value.trim().toLowerCase(),
    expires: Date.now() + 30 * 60 * 1000
  };
  try { sessionStorage.setItem("mx-registration", JSON.stringify(draft)); } catch {}
  window.top.location.href = registerLink.href;
});
