const assert = require("node:assert/strict");
const connect = require("./pilot-ui.js");
function fixture(pathname="/",protocol="https:") {
  const element = () => ({hidden:true,disabled:false,textContent:"",children:[],
    replaceChildren(...items){this.children=items;},appendChild(item){this.children.push(item);},
    addEventListener(name,fn){this[name]=fn;}});
  const nodes = new Map(["pilot-account","pilot-account-status","pilot-login","pilot-logout",
    "pilot-history","pilot-history-status","pilot-history-list","pilot-history-refresh","pilot-trial","pilot-trial-status","pilot-trial-submit","pilot-trial-result","pilot-trial-result-refresh"].map(id=>[id,element()]));
  let authenticated = false, role = "normal", valid = true, unavailable = false;
  const calls = [];
  let malformed = false, trial = null, failSubmit = false, posts = 0, result = null;
  const ctx = {location:{pathname,protocol},document:{getElementById:id=>nodes.get(id),createElement:element},fetch:async(url,options)=>{
    calls.push({url,options});
    assert.equal(options.credentials,"same-origin");
    assert.equal(options.redirect,"error");
    if(url==="/api/logout"){assert.equal(options.method,"POST");authenticated=false;return {ok:true};}
    if(url==="/api/admin-trial/result"){
      assert.equal(role,"admin");assert.equal(authenticated,true);
      return {ok:true,headers:{get:()=>"application/json"},json:async()=>result};
    }
    if(url==="/api/admin-trial"){
      assert.equal(role,"admin");assert.equal(authenticated,true);
      return {ok:!!trial,headers:{get:()=>"application/json"},json:async()=>trial};
    }
    if(url==="/api/builds" && options.method==="POST"){
      posts++;assert.deepEqual(JSON.parse(options.body),{request_id:"trial-once",payload:{
        device:"tyfza1-2p5g",profile:"original",extra_packages:[]}});
      assert.equal(options.headers["Content-Type"],"application/json");
      if(failSubmit) throw new Error("network");
      return {ok:true,headers:{get:()=>"application/json"},json:async()=>({state:"submitted",run_id:123})};
    }
    if(url==="/api/quota"){
      assert.equal(authenticated,true);
      return {ok:true,headers:{get:()=>"application/json"},json:async()=>({day:"2026-12-22",timezone:"Asia/Shanghai",used:1,limit:role==="admin"?null:2,remaining:role==="admin"?null:1,submission_enabled:!!trial && trial.available})};
    }
    if(url==="/api/builds"){
      assert.equal(authenticated,true);
      return {ok:true,headers:{get:()=>"application/json"},json:async()=>({limit:50,requests:[
        {request_id:"confirmed",day:"2026-12-22",state:"submitted",state_label:"已提交 · 待查实际编译结果",run_id:malformed?"javascript:bad":"9007199254740993",run_url:"https://github.com/lulu-niuma/niuma-openwrt/actions/runs/9007199254740993",download_state:"check-run-page",download_note:"产物限期保存，过期或未生成时运行页面无下载；本平台不保证产物仍可用。"},
        {request_id:"unknown",day:"2026-12-22",state:"uncertain",state_label:"提交结果待核实",run_id:null,run_url:null,download_state:"unavailable",download_note:"暂无可下载产物。"}
      ]})};
    }
    assert.equal(url,"/api/me");
    if(unavailable) return {ok:false,status:404,headers:{get:()=>"text/html"},json:async()=>({})};
    return {ok:true,headers:{get:()=>valid?"application/json; charset=utf-8":"text/html"},json:async()=>({authenticated,role:authenticated?role:null})};
  }};
  return {nodes,calls,ctx,posts:()=>posts,result(v){result=v;},trial(v=true){trial={request_id:"trial-once",device:"tyfza1-2p5g",variant:"original",available:v,state:"unused"};},failSubmit(){failSubmit=true;},login(r="normal"){authenticated=true;role=r;},invalid(){valid=false;},malformed(){malformed=true;},unavailable(){unavailable=true;}};
}
(async()=>{
  for(const f of [fixture("/other/"),fixture("/","http:")]){
    await connect(f.ctx);assert.equal(f.calls.length,0);assert.equal(f.nodes.get("pilot-account").hidden,true);
  }
  // GitHub Pages path with no same-origin backend: panel visible, honest
  // preparing text, and no usable login/logout.
  for(const pathname of ["/niuma-openwrt/","/niuma-openwrt"]){
    const pages=fixture(pathname);pages.unavailable();await connect(pages.ctx);
    assert.equal(pages.nodes.get("pilot-account").hidden,false);
    assert.equal(pages.nodes.get("pilot-account-status").textContent,
      "登录状态确认失败（接口超时或被拦截），请刷新页面重试；编译提交未开放");
    assert.equal(pages.nodes.get("pilot-login").hidden,true);
    assert.equal(pages.nodes.get("pilot-logout").hidden,true);
    assert.equal(pages.nodes.get("pilot-history").hidden,true);
  }
  const bad=fixture();bad.invalid();await connect(bad.ctx);
  assert.equal(bad.nodes.get("pilot-account").hidden,false);
  assert.match(bad.nodes.get("pilot-account-status").textContent,/登录状态确认失败/);
  assert.equal(bad.nodes.get("pilot-login").hidden,false);
  const anon=fixture();await connect(anon.ctx);assert.equal(anon.nodes.get("pilot-account").hidden,false);assert.equal(anon.nodes.get("pilot-login").hidden,false);assert.equal(anon.nodes.get("pilot-logout").hidden,true);
  for(const role of ["normal","admin"]){
    const f=fixture();f.login(role);await connect(f.ctx);assert.equal(f.nodes.get("pilot-login").hidden,true);assert.equal(f.nodes.get("pilot-logout").hidden,false);
    assert.match(f.nodes.get("pilot-account-status").textContent,role==="admin"?/管理员/:/普通用户/);
    assert.match(f.nodes.get("pilot-account-status").textContent,role==="admin"?/不限额/:/剩余 1 \/ 2/);
    assert.match(f.nodes.get("pilot-account-status").textContent,/编译提交关闭/);
    const list=f.nodes.get("pilot-history-list");
    assert.equal(f.nodes.get("pilot-history").hidden,false);
    assert.equal(list.children.length,2);
    assert.match(list.children[0].textContent,/待查实际编译结果/);
    assert.equal(list.children[0].children[0].href,"https://github.com/lulu-niuma/niuma-openwrt/actions/runs/9007199254740993");
    assert.match(list.children[0].children[1].textContent,/过期或未生成时运行页面无下载/);
    assert.match(list.children[1].textContent,/提交结果待核实/);
    assert.equal(list.children[1].children.length,0);
    f.malformed();await f.nodes.get("pilot-history-refresh").click();
    assert.equal(list.children.length,0);
    assert.match(f.nodes.get("pilot-history-status").textContent,/暂不可查询/);
    await f.nodes.get("pilot-logout").click();
    assert.equal(f.nodes.get("pilot-login").hidden,false);assert.equal(f.nodes.get("pilot-logout").hidden,true);
    assert.equal(f.nodes.get("pilot-history").hidden,true);assert.equal(list.children.length,0);
    assert.equal(f.calls.length,role==="admin"?7:6);
  }
  for(const fail of [false,true]){
    const f=fixture();f.login("admin");f.trial();if(fail)f.failSubmit();
    await connect(f.ctx);
    const btn=f.nodes.get("pilot-trial-submit"), panel=f.nodes.get("pilot-trial");
    assert.equal(panel.hidden,false);assert.equal(btn.hidden,false);
    await Promise.all([btn.click(),btn.click()]);
    assert.equal(f.posts(),1);assert.equal(btn.hidden,true);
    assert.match(f.nodes.get("pilot-trial-status").textContent,fail?/未知.*请勿重试/:/已接收/);
    await f.nodes.get("pilot-logout").click();assert.equal(panel.hidden,true);
  }
  const done=fixture();done.login("admin");done.trial(false);await connect(done.ctx);
  const refreshResult=done.nodes.get("pilot-trial-result-refresh"), resultPanel=done.nodes.get("pilot-trial-result");
  const artifact={id:"456",name:"tyfza1-repacked-test-only",size_bytes:79800252,
    expires_at:"2099-12-28T18:51:04Z",digest:"sha256:"+"a".repeat(64),
    url:"https://github.com/lulu-niuma/niuma-openwrt/actions/runs/123/artifacts/456"};
  done.result({run_id:"123",state:"artifact-listed",artifact});await refreshResult.click();
  assert.equal(resultPanel.children[0].href,artifact.url);
  done.result({run_id:"123",state:"artifact-listed",artifact:{...artifact,url:"https://evil.invalid"}});
  await refreshResult.click();assert.equal(resultPanel.children.length,0);
  assert.match(resultPanel.textContent,/暂无法核实/);
  done.result({run_id:"123",state:"expired",artifact:null});await refreshResult.click();
  assert.match(resultPanel.textContent,/过期/);assert.equal(resultPanel.children.length,0);
  await done.nodes.get("pilot-logout").click();assert.equal(refreshResult.hidden,true);
  const locked=fixture();locked.login("admin");locked.trial(false);await connect(locked.ctx);
  assert.equal(locked.nodes.get("pilot-trial-submit").hidden,true);
  assert.match(locked.nodes.get("pilot-trial-status").textContent,/未就绪/);
  const normal=fixture();normal.login();normal.trial();await connect(normal.ctx);
  assert.equal(normal.nodes.get("pilot-trial").hidden,true);assert.equal(normal.posts(),0);
  // Login-gate app page: served at /api/app, logout and expiry return home.
  const app=fixture("/api/app");app.login("admin");app.trial();
  const replaced=[];app.ctx.location.replace=u=>replaced.push(u);
  await connect(app.ctx);
  assert.equal(app.nodes.get("pilot-trial").hidden,false);
  await app.nodes.get("pilot-logout").click();
  assert.deepEqual(replaced,["/"]);
  const expired=fixture("/api/app");const gone=[];expired.ctx.location.replace=u=>gone.push(u);
  await connect(expired.ctx);assert.deepEqual(gone,["/"]);
  console.log("PASS: pilot UI login, quota, private history, validated run links, logout and Pages isolation (mocked)");
})().catch(e=>{console.error(e);process.exitCode=1;});
