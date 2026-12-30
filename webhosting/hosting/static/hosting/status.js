(() => {
  "use strict";
  const detail = document.getElementById("hosting-status-page");
  const historyPage = document.getElementById("hosting-history-page");
  if (!detail && !historyPage) return;
  const statuses = ["pending", "submitted", "approved", "creating", "deployed", "completed", "failed", "deleting", "delete_failed", "deleted"];
  const pollInterval = 5000;
  const byId = id => document.getElementById(id);
  const setText = (element, text) => {
    if (element.textContent !== String(text || "")) element.textContent = text || "";
  };

  async function getSnapshot(url) {
    const response = await fetch(url, {
      credentials: "same-origin",
      cache: "no-store",
      headers: {"Accept": "application/json"},
    });
    if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
      throw new Error("Unable to retrieve request status");
    }
    return response.json();
  }

  function setBadge(element, status, text) {
    element.classList.remove(...statuses);
    if (statuses.includes(status)) element.classList.add(status);
    setText(element, text);
  }

  function refreshNote(element, successful) {
    element.classList.toggle("is-offline", !successful);
    setText(element, successful ? "● 자동 갱신 · 5초 간격" : "연결 확인 중 · 다시 시도합니다");
  }

  function poll(action, indicator) {
    let running = false;
    let timer;
    async function tick() {
      if (running) return;
      clearTimeout(timer);
      running = true;
      try {
        if (!document.hidden) {
          await action();
          refreshNote(indicator, true);
        }
      } catch (error) {
        refreshNote(indicator, false);
      } finally {
        running = false;
        timer = setTimeout(tick, pollInterval);
      }
    }
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) tick();
    });
    tick();
  }

  if (detail) {
    let domain = byId("domain-actions").hidden ? "" : byId("published-domain").textContent.trim();

    function updateDetail(data) {
      const deleted = data.status === "deleted";
      const requested = data.deletion_active || Boolean(data.deletion_requested_at);
      byId("deletion-options").hidden = requested;
      byId("deletion-errors").hidden = requested;
      byId("deletion-receipt").hidden = deleted || !requested;
      setText(byId("deletion-label"), data.deletion_active ? data.status_label : "삭제 요청 접수");
      byId("deletion-note").hidden = data.deletion_active;
      setText(byId("deletion-time"), data.deletion_requested_at);
      byId("deletion-complete").hidden = !deleted;
      setText(byId("deleted-time"), data.deleted_at || "완료 시각 기록 없음");
      byId("domain-card").hidden = data.deletion_active;
      setBadge(byId("summary-status"), data.status, "● " + data.status_label);
      setBadge(byId("domain-status"), data.status, data.status_label);
      const progress = Math.max(0, Math.min(100, Number(data.progress)));
      byId("deployment-progress").value = progress;
      setText(byId("progress-percent"), progress + "%");
      setText(byId("stage-count"), "완료 단계 " + data.completed_steps + "/4");
      setText(byId("status-message"), data.message);
      const steps = byId("timeline-list").querySelectorAll("li");
      data.steps.forEach((step, index) => {
        const row = steps[index];
        if (!row) return;
        row.className = ["waiting", "done", "current", "failed"].includes(step.state) ? step.state : "waiting";
        setText(row.querySelector("h3"), step.title);
        setText(row.querySelector("p"), step.message);
        setText(row.querySelector("time"), step.time);
      });
      const failed = data.status === "failed";
      byId("failure-box").hidden = !failed && data.status !== "delete_failed";
      setText(byId("failure-title"), data.status_label);
      setText(byId("failure-message"), data.failure_message || "상세 사유가 아직 등록되지 않았습니다.");
      domain = data.domain || "";
      const published = Boolean(domain && data.domain_url && data.status === "completed");
      setText(byId("published-domain"), domain || (failed ? "도메인 미발급" : data.status === "completed" ? "도메인 정보 확인 중" : "도메인 발급 대기 중"));
      byId("domain-actions").hidden = !published;
      byId("domain-help").hidden = published;
      setText(byId("domain-help"), failed ? "배포가 완료되지 않아 도메인이 발급되지 않았습니다." : data.status === "completed" ? "발급 주소 정보를 확인하고 있습니다." : "배포 완료 후 접속 주소를 확인할 수 있어요.");
      if (published) byId("open-domain").href = data.domain_url;
      else byId("open-domain").removeAttribute("href");
      const adminLink = byId("grav-admin-link");
      if (adminLink) {
        byId("grav-management").hidden = data.deletion_active;
        const ready = data.status === "completed";
        byId("grav-waiting").hidden = ready;
        const login = byId("grav-login");
        if (login.hidden !== !ready) {
          login.hidden = !ready;
          if (!ready) login.dispatchEvent(new Event("clear-credentials"));
        }
        adminLink.hidden = !published;
        if (published) adminLink.href = data.domain_url + "/admin";
        else adminLink.removeAttribute("href");
      }
      setText(byId("last-updated"), data.updated_at);
      byId("completion-row").hidden = data.status !== "completed";
      setText(byId("completion-time"), data.completed_at || "기록 없음");
    }

    byId("copy-domain").addEventListener("click", async () => {
      if (!domain) return;
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(domain);
        } else {
          const input = document.createElement("textarea");
          input.value = domain;
          input.setAttribute("readonly", "");
          input.style.position = "fixed";
          input.style.opacity = "0";
          document.body.appendChild(input);
          try {
            input.select();
            if (!document.execCommand("copy")) throw new Error("Copy unavailable");
          } finally { input.remove(); }
        }
        setText(byId("copy-feedback"), "도메인 주소를 복사했습니다.");
      } catch (error) {
        setText(byId("copy-feedback"), "복사가 제한되어 있습니다. 위 도메인 주소를 직접 복사해 주세요.");
      }
    });
    poll(async () => updateDetail(await getSnapshot(detail.dataset.api)), byId("refresh-indicator"));
  }

  if (historyPage) {
    let selected = historyPage.dataset.filter;
    let revision = 0;
    let requestVersion = 0;
    const filters = [...historyPage.querySelectorAll(".status-filters a")];
    const list = byId("history-list");
    let lastRendered = "";

    function renderHistory(data) {
      const fingerprint = JSON.stringify(data.requests);
      if (fingerprint === lastRendered) return;
      lastRendered = fingerprint;
      const fragment = document.createDocumentFragment();
      if (!data.requests.length) {
        const empty = byId("history-empty-template").content.cloneNode(true);
        if (selected === "all") empty.querySelector("h2").textContent = "아직 호스팅 요청이 없습니다.";
        fragment.append(empty);
      }
      data.requests.forEach(item => {
        const row = byId("history-row-template").content.cloneNode(true);
        row.querySelector("a").href = item.url;
        setText(row.querySelector(".history-info strong"), item.name);
        const adminId = item.grav_admin_id ? " · 관리자 " + item.grav_admin_id : "";
        const deletedTime = item.deleted_at ? " · 삭제 " + item.deleted_at : "";
        setText(row.querySelector(".history-info span"), item.subdomain + " · " + item.created_at + adminId + deletedTime);
        row.querySelector(".history-progress").hidden = item.deletion_active;
        const bar = row.querySelector("progress");
        bar.value = item.progress;
        bar.setAttribute("aria-label", item.name + " 진행률");
        setText(row.querySelector(".history-progress span"), item.progress + "%");
        setBadge(row.querySelector(".status-badge"), item.status, item.status_label);
        fragment.append(row);
      });
      list.replaceChildren(fragment);
    }

    async function loadHistory() {
      const currentRevision = revision;
      const version = ++requestVersion;
      const url = new URL(historyPage.dataset.api, window.location.origin);
      url.searchParams.set("status", selected);
      const data = await getSnapshot(url);
      if (currentRevision === revision && version === requestVersion) renderHistory(data);
    }

    function setFilter(value) {
      selected = value;
      revision += 1;
      lastRendered = "";
      filters.forEach(link => {
        const active = link.dataset.filter === selected;
        link.classList.toggle("active", active);
        if (active) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
      window.history.replaceState(null, "", "?status=" + encodeURIComponent(selected));
      loadHistory().then(() => refreshNote(byId("history-refresh"), true))
        .catch(() => refreshNote(byId("history-refresh"), false));
    }

    filters.forEach(link => link.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      setFilter(link.dataset.filter);
    }));
    poll(loadHistory, byId("history-refresh"));
  }
})();
