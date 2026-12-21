/* Login-only pilot UI. No credentials or build dispatch in browser. */
(function () {
  "use strict";
  async function connect({location, document, fetch}) {
    if (location.protocol !== "https:" ||
        !["/", "/niuma-openwrt", "/niuma-openwrt/"].includes(location.pathname)) return;
    const panel = document.getElementById("pilot-account");
    const status = document.getElementById("pilot-account-status");
    const login = document.getElementById("pilot-login");
    const logout = document.getElementById("pilot-logout");
    if (!panel || !status || !login || !logout) return;
    const history = document.getElementById("pilot-history");
    const historyStatus = document.getElementById("pilot-history-status");
    const historyList = document.getElementById("pilot-history-list");
    const historyRefresh = document.getElementById("pilot-history-refresh");
    const options = {credentials:"same-origin", cache:"no-store", redirect:"error"};
    let generation = 0;
    function clearHistory() {
      generation++;
      if (history) history.hidden = true;
      if (historyList) historyList.replaceChildren();
      if (historyStatus) historyStatus.textContent = "";
    }
    async function refreshHistory() {
      if (!history || !historyStatus || !historyList || !historyRefresh || history.hidden) return;
      const current = ++generation;
      historyRefresh.disabled = true;
      historyList.replaceChildren();
      historyStatus.textContent = "正在查询";
      try {
        const response = await fetch("/api/builds", options);
        if (!response.ok || !/^application\/json(?:;|$)/i.test(response.headers.get("content-type") || ""))
          throw new Error("Build history unavailable");
        const data = await response.json();
        const labels = {reserved:"已预留 · 尚未提交",uncertain:"提交结果待核实",rejected:"未提交",submitted:"已提交 · 待查实际编译结果"};
        const downloadNote = "产物限期保存，过期或未生成时运行页面无下载；本平台不保证产物仍可用。";
        if (data.limit !== 50 || !Array.isArray(data.requests) || data.requests.length > 50)
          throw new Error("Invalid history");
        const entries = data.requests.map(r => {
          if (!/^[A-Za-z0-9_-]{1,128}$/.test(r.request_id) || typeof r.request_id !== "string" ||
              typeof r.day !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(r.day) ||
              !Object.prototype.hasOwnProperty.call(labels,r.state) ||
              r.state_label !== labels[r.state] ||
              (r.state === "submitted" ?
                typeof r.run_id !== "string" || !/^[1-9]\d{0,18}$/.test(r.run_id) ||
                r.run_url !== "https://github.com/lulu-niuma/niuma-openwrt/actions/runs/" + r.run_id ||
                r.download_state !== "check-run-page" || r.download_note !== downloadNote :
                r.run_id !== null || r.run_url !== null ||
                r.download_state !== "unavailable" || r.download_note !== "暂无可下载产物。"))
            throw new Error("Invalid history row");
          const li = document.createElement("li");
          li.textContent = r.day + " · " + r.request_id + " · " + r.state_label;
          if (r.state === "submitted") {
            const a = document.createElement("a");
            a.href = r.run_url;
            a.textContent = " 查看运行及产物";
            li.appendChild(a);
            const note = document.createElement("span");
            note.textContent = "（" + r.download_note + "）";
            li.appendChild(note);
          }
          return li;
        });
        if (current !== generation || history.hidden) return;
        historyList.replaceChildren(...entries);
        historyStatus.textContent = entries.length ? "最近 " + entries.length + " 条记录" : "暂无编译记录";
      } catch (_) {
        if (current === generation) historyStatus.textContent = "记录暂不可查询";
      } finally {
        if (current === generation) historyRefresh.disabled = false;
      }
    }
    function render(me) {
      if (!me || typeof me.authenticated !== "boolean" ||
          (me.authenticated ? !["admin","normal"].includes(me.role) : me.role !== null))
        throw new Error("Invalid account response");
      status.textContent = me.authenticated
        ? (me.role === "admin" ? "已登录 · 管理员" : "已登录 · 普通用户")
        : "尚未登录";
      login.hidden = me.authenticated;
      logout.hidden = !me.authenticated;
      panel.hidden = false;
      clearHistory();
      if (me.authenticated && history && historyRefresh) {
        history.hidden = false;
        historyRefresh.disabled = false;
      }
    }
    async function refresh() {
      const response = await fetch("/api/me", options);
      if (!response.ok || !/^application\/json(?:;|$)/i.test(response.headers.get("content-type") || ""))
        throw new Error("Account API unavailable");
      const me = await response.json();
      render(me);
      if (me.authenticated) {
        try {
          const quotaResponse = await fetch("/api/quota", options);
          if (!quotaResponse.ok || !/^application\/json(?:;|$)/i.test(quotaResponse.headers.get("content-type") || ""))
            throw new Error("Quota API unavailable");
          const q = await quotaResponse.json();
          if (q.timezone !== "Asia/Shanghai" || !/^\d{4}-\d{2}-\d{2}$/.test(q.day) ||
              !Number.isSafeInteger(q.used) || q.used < 0 ||
              typeof q.submission_enabled !== "boolean" ||
              (me.role === "admin" ? q.limit !== null || q.remaining !== null :
               q.limit !== 2 || q.remaining !== Math.max(0, q.limit-q.used)))
            throw new Error("Invalid quota");
          status.textContent += me.role === "admin" ? " · 今日已用 " + q.used + " 次（不限额）" :
            " · 今日剩余 " + q.remaining + " / " + q.limit + " 次";
          status.textContent += q.submission_enabled ? "" : " · 编译提交关闭";
        } catch (_) {
          status.textContent += " · 额度暂不可查询";
        }
        await refreshHistory();
      }
    }
    try { await refresh(); } catch (_) {
      // Static hosting (e.g. GitHub Pages) has no same-origin backend yet:
      // show the panel honestly instead of hiding progress, with no login.
      clearHistory();
      status.textContent = "登录试点准备中：后端尚未上线，编译提交未开放";
      login.hidden = true;
      logout.hidden = true;
      panel.hidden = false;
      return;
    }
    if (historyRefresh) historyRefresh.addEventListener("click", refreshHistory);
    logout.addEventListener("click", async () => {
      clearHistory();
      logout.disabled = true;
      try {
        const response = await fetch("/api/logout", {...options, method:"POST"});
        if (!response.ok) throw new Error("Logout failed");
        await refresh();
      } catch (_) {
        status.textContent = "退出或状态确认失败，请刷新页面重试。";
      } finally { logout.disabled = false; }
    });
  }
  if (typeof module !== "undefined" && module.exports) module.exports = connect;
  else connect({location:window.location, document:window.document, fetch:window.fetch.bind(window)});
})();
