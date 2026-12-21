/* Login-only pilot UI. No credentials or build dispatch in browser. */
(function () {
  "use strict";
  async function connect({location, document, fetch}) {
    if (location.protocol !== "https:" || location.pathname !== "/") return;
    const panel = document.getElementById("pilot-account");
    const status = document.getElementById("pilot-account-status");
    const login = document.getElementById("pilot-login");
    const logout = document.getElementById("pilot-logout");
    if (!panel || !status || !login || !logout) return;
    const options = {credentials:"same-origin", cache:"no-store", redirect:"error"};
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
    }
    async function refresh() {
      const response = await fetch("/api/me", options);
      if (!response.ok || !/^application\/json(?:;|$)/i.test(response.headers.get("content-type") || ""))
        throw new Error("Account API unavailable");
      render(await response.json());
    }
    try { await refresh(); } catch (_) { return; }
    logout.addEventListener("click", async () => {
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
