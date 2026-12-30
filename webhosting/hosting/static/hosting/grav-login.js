(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const panel = byId("grav-login");
  const reveal = byId("grav-reveal");
  const confirm = byId("grav-confirm");
  const credentials = byId("grav-credentials");
  const password = byId("grav-password");
  const link = byId("grav-login-url");
  const message = byId("grav-message");
  let pending = null;

  function feedback(text, error = false) {
    message.textContent = text;
    message.classList.toggle("is-error", error);
  }

  function clearCredentials() {
    pending?.abort();
    password.textContent = "";
    byId("grav-username").textContent = "";
    link.removeAttribute("href");
    link.textContent = "";
    credentials.hidden = true;
    reveal.hidden = false;
    feedback("");
  }

  panel.addEventListener("clear-credentials", clearCredentials);
  window.addEventListener("pagehide", clearCredentials);

  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const saving = form === confirm;
    if (pending || panel.hidden || (saving && credentials.hidden)) return;
    const button = form.querySelector("button");
    button.disabled = true;
    pending = new AbortController();
    feedback(saving ? "저장 확인을 전달하고 있습니다." : "비밀번호를 확인하고 있습니다.");
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        credentials: "same-origin",
        cache: "no-store",
        redirect: "error",
        signal: pending.signal,
      });
      const data = await response.json();
      if (pending.signal.aborted) return;
      if (!response.ok) {
        if (response.status === 410) {
          clearCredentials();
          reveal.hidden = true;
        }
        feedback(data.message || "잠시 후 다시 시도해 주세요.", true);
        return;
      }
      if (saving) {
        if (data.confirmed !== true) throw new Error("Invalid confirmation");
        clearCredentials();
        reveal.hidden = true;
        feedback("저장 확인이 완료됐습니다. 비밀번호는 다시 볼 수 없습니다.");
        return;
      }
      link.href = data.login_url;
      link.textContent = data.login_url;
      byId("grav-username").textContent = data.username;
      password.textContent = data.password;
      reveal.hidden = true;
      credentials.hidden = false;
      feedback("");
    } catch {
      if (!pending.signal.aborted) feedback("잠시 후 다시 시도해 주세요.", true);
    } finally {
      pending = null;
      button.disabled = false;
    }
  }

  reveal.addEventListener("submit", submit);
  confirm.addEventListener("submit", submit);
  byId("grav-copy").addEventListener("click", async () => {
    if (!password.textContent) return;
    try {
      await navigator.clipboard.writeText(password.textContent);
      feedback("비밀번호를 복사했습니다.");
    } catch {
      feedback("복사가 제한되어 있습니다. 비밀번호를 직접 선택해 복사해 주세요.", true);
    }
  });
})();
