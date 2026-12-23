/* Same-origin account and explicitly approved one-run trial. No GitHub credentials in browser. */
(function () {
  "use strict";
  async function connect({location, document, fetch}) {
    if (location.protocol !== "https:" ||
        !["/", "/api/app", "/niuma-openwrt", "/niuma-openwrt/"].includes(location.pathname)) return;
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
    const rawFetch = fetch;
    fetch = (u,o) => Promise.race([rawFetch(u,o), new Promise((_,rej)=>setTimeout(()=>rej(new Error("timeout")),8000))]);
    let generation = 0;
    const trial = document.getElementById("pilot-trial");
    const trialStatus = document.getElementById("pilot-trial-status");
    const trialSubmit = document.getElementById("pilot-trial-submit");
    const resultPanel = document.getElementById("pilot-trial-result");
    const resultRefresh = document.getElementById("pilot-trial-result-refresh");
    let trialGeneration = 0, offer = null, attempted = false, resultBusy = false;
    const trialStates = {unused:"尚未提交",reserved:"已预留，待管理员核实",
      uncertain:"提交结果待核实，请勿重试",rejected:"未提交，请核对原因",
      submitted:"GitHub 已接收，实际编译结果待查"};
    function clearTrial() {
      trialGeneration++;
      offer = null;
      if (trial) trial.hidden = true;
      if (trialStatus) trialStatus.textContent = "";
      if (trialSubmit) {trialSubmit.hidden = true; trialSubmit.disabled = true;}
      if (resultPanel) resultPanel.replaceChildren();
      if (resultRefresh) {resultRefresh.hidden = true; resultRefresh.disabled = false;}
      resultBusy = false;
    }
    async function refreshTrial() {
      if (!trial || !trialStatus || !trialSubmit || !["/", "/api/app"].includes(location.pathname)) return;
      const current = ++trialGeneration;
      try {
        const res = await fetch("/api/admin-trial",options);
        if (!res.ok || !/^application\/json(?:;|$)/i.test(res.headers.get("content-type") || "")) return;
        const data = await res.json();
        if (!data || typeof data.request_id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(data.request_id)
            || data.device !== "tyfza1-2p5g" || !["original","without-tcpdump"].includes(data.variant)
            || typeof data.available !== "boolean" || !Object.prototype.hasOwnProperty.call(trialStates,data.state)
            || (data.available && data.state !== "unused")) return;
        if (current !== trialGeneration) return;
        trial.hidden = false;
        offer = data;
        const variant = data.variant === "original" ? "保留 tcpdump" : "不含 tcpdump";
        trialStatus.textContent = variant + " · " + trialStates[data.state] +
          (data.state === "unused" && !data.available ? " · 编译锁未就绪" : "");
        trialSubmit.hidden = !data.available || attempted;
        trialSubmit.disabled = trialSubmit.hidden;
        if (resultRefresh) resultRefresh.hidden = false;
      } catch (_) { /* No offer means no submission. */ }
    }
    async function refreshResult() {
      if (!offer || !resultPanel || !resultRefresh || resultBusy) return;
      const current=trialGeneration;
      resultBusy=true;
      resultRefresh.disabled=true;
      resultPanel.replaceChildren();
      resultPanel.textContent="查询 GitHub 实际结果中";
      const messages={"not-confirmed":"暂无已确认的任务",unknown:"任务来源或状态暂不可核实",
        queued:"等待编译",running:"正在编译",failed:"编译未成功",
        "success-no-artifact":"编译成功，但暂无已核实的固件产物",
        expired:"编译成功，产物已过期","artifact-listed":"编译成功，GitHub 显示固件产物存在"};
      try {
        const res=await fetch("/api/admin-trial/result",options);
        if (!res.ok || !/^application\/json(?:;|$)/i.test(res.headers.get("content-type")||"")) throw new Error("unknown");
        const data=await res.json();
        if (!data || !Object.prototype.hasOwnProperty.call(messages,data.state)
            || (data.state==="not-confirmed" ? data.run_id!==null :
                typeof data.run_id!=="string" || !/^[1-9]\d{0,18}$/.test(data.run_id))) throw new Error("unknown");
        let artifact=data.artifact;
        if (data.state==="artifact-listed") {
          if (!artifact || typeof artifact.id!=="string" || !/^[1-9]\d{0,18}$/.test(artifact.id)
              || artifact.name!=="tyfza1-repacked-test-only" || !Number.isSafeInteger(artifact.size_bytes) || artifact.size_bytes<=0
              || typeof artifact.digest!=="string" || !/^sha256:[a-f0-9]{64}$/.test(artifact.digest)
              || typeof artifact.expires_at!=="string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(artifact.expires_at)
              || !Number.isFinite(Date.parse(artifact.expires_at))
              || artifact.url!=="https://github.com/lulu-niuma/niuma-openwrt/actions/runs/"+data.run_id+"/artifacts/"+artifact.id)
            throw new Error("invalid artifact");
        } else if (artifact!==null) throw new Error("unexpected artifact");
        if (current!==trialGeneration) return;
        resultPanel.replaceChildren();
        resultPanel.textContent=messages[data.state];
        if (artifact) {
          if (Date.parse(artifact.expires_at)<=Date.now()) {
            resultPanel.textContent=messages.expired;return;
          }
          const link=document.createElement("a");
          link.href=artifact.url;link.textContent=" 下载测试固件包（GitHub 登录）";
          resultPanel.appendChild(link);
          const detail=document.createElement("p");
          detail.textContent="有效期至 "+artifact.expires_at+" · ZIP "+artifact.size_bytes+" 字节 · GitHub 记录 "+artifact.digest+
            "；未独立核验下载字节，不代表真机可刷。";
          resultPanel.appendChild(detail);
        }
      } catch (_) {
        if (current===trialGeneration) resultPanel.textContent="暂无法核实编译结果，请稍后手动查询。";
      } finally {
        if (current===trialGeneration) {resultBusy=false;resultRefresh.disabled=false;}
      }
    }
    if (resultRefresh) resultRefresh.addEventListener("click",refreshResult);
    if (trialSubmit) trialSubmit.addEventListener("click", async () => {
      if (!offer || !offer.available || attempted || trialSubmit.disabled) return;
      const selected = offer;
      const current = trialGeneration;
      attempted = true;
      trialSubmit.disabled = true;
      trialSubmit.hidden = true;
      trialStatus.textContent = "正在提交一次试点，请勿重复操作";
      try {
        const res = await fetch("/api/builds",{...options,method:"POST",
          headers:{"Content-Type":"application/json"},
          body:JSON.stringify({request_id:selected.request_id,payload:{
            device:selected.device,profile:selected.variant,extra_packages:[]}})});
        if (!/^application\/json(?:;|$)/i.test(res.headers.get("content-type") || "")) throw new Error("unknown");
        const result = await res.json();
        const messages = {submitted:"GitHub 已接收，实际编译结果待查",
          duplicate:"已有请求，请核对历史记录，不会重复提交",
          uncertain:"提交结果待核实，请勿重试", "not-claimed":"请求待核实，请勿重试",
          disabled:"编译关闭，请联系管理员", "device-disabled":"编译锁未就绪，请联系管理员",
          denied:"请求未获授权", unauthenticated:"登录已失效", rejected:"请求未提交，请核对原因",
          conflict:"请求冲突，请勿重试"};
        if (!result || !Object.prototype.hasOwnProperty.call(messages,result.state)) throw new Error("unknown");
        if (current !== trialGeneration) return;
        trialStatus.textContent = messages[result.state];
      } catch (_) {
        if (current !== trialGeneration) return;
        trialStatus.textContent = "提交结果未知，请勿重试；先查询任务记录。";
      }
      if (current === trialGeneration) await refreshHistory();
    });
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
      if (!me.authenticated && location.pathname === "/api/app" && location.replace) location.replace("/");
      panel.hidden = false;
      clearHistory();
      clearTrial();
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
        if (me.role === "admin") await refreshTrial();
      }
    }
    try { await refresh(); } catch (_) {
      // Static hosting (e.g. GitHub Pages) has no same-origin backend yet:
      // show the panel honestly instead of hiding progress, with no login.
      clearHistory();
      clearTrial();
      status.textContent = "登录状态确认失败（接口超时或被拦截），请刷新页面重试；编译提交未开放";
      login.hidden = !["/", "/api/app"].includes(location.pathname);
      logout.hidden = true;
      panel.hidden = false;
      return;
    }
    if (historyRefresh) historyRefresh.addEventListener("click", refreshHistory);
    logout.addEventListener("click", async () => {
      clearHistory();
      clearTrial();
      logout.disabled = true;
      try {
        const response = await fetch("/api/logout", {...options, method:"POST"});
        if (!response.ok) throw new Error("Logout failed");
        if (location.replace) { location.replace("/"); return; }
        await refresh();
      } catch (_) {
        status.textContent = "退出或状态确认失败，请刷新页面重试。";
      } finally { logout.disabled = false; }
    });
  }
  if (typeof module !== "undefined" && module.exports) module.exports = connect;
  else connect({location:window.location, document:window.document, fetch:window.fetch.bind(window)});
})();
