const assert = require("node:assert/strict");
const connect = require("./pilot-ui.js");
function fixture(pathname="/",protocol="https:") {
  const nodes = new Map(["pilot-account","pilot-account-status","pilot-login","pilot-logout"].map(id=>[id,{hidden:true,disabled:false,textContent:"",addEventListener(name,fn){this[name]=fn;}}]));
  let authenticated = false, role = "normal", valid = true;
  const calls = [];
  const ctx = {location:{pathname,protocol},document:{getElementById:id=>nodes.get(id)},fetch:async(url,options)=>{
    calls.push({url,options});
    assert.equal(options.credentials,"same-origin");
    assert.equal(options.redirect,"error");
    if(url==="/api/logout"){assert.equal(options.method,"POST");authenticated=false;return {ok:true};}
    if(url==="/api/quota"){
      assert.equal(authenticated,true);
      return {ok:true,headers:{get:()=>"application/json"},json:async()=>({day:"2026-12-22",timezone:"Asia/Shanghai",used:1,limit:role==="admin"?null:2,remaining:role==="admin"?null:1,submission_enabled:false})};
    }
    assert.equal(url,"/api/me");
    return {ok:true,headers:{get:()=>valid?"application/json; charset=utf-8":"text/html"},json:async()=>({authenticated,role:authenticated?role:null})};
  }};
  return {nodes,calls,ctx,login(r="normal"){authenticated=true;role=r;},invalid(){valid=false;}};
}
(async()=>{
  for(const f of [fixture("/niuma-openwrt/"),fixture("/","http:")]){
    await connect(f.ctx);assert.equal(f.calls.length,0);assert.equal(f.nodes.get("pilot-account").hidden,true);
  }
  const bad=fixture();bad.invalid();await connect(bad.ctx);assert.equal(bad.nodes.get("pilot-account").hidden,true);
  const anon=fixture();await connect(anon.ctx);assert.equal(anon.nodes.get("pilot-account").hidden,false);assert.equal(anon.nodes.get("pilot-login").hidden,false);assert.equal(anon.nodes.get("pilot-logout").hidden,true);
  for(const role of ["normal","admin"]){
    const f=fixture();f.login(role);await connect(f.ctx);assert.equal(f.nodes.get("pilot-login").hidden,true);assert.equal(f.nodes.get("pilot-logout").hidden,false);
    assert.match(f.nodes.get("pilot-account-status").textContent,role==="admin"?/管理员/:/普通用户/);
    assert.match(f.nodes.get("pilot-account-status").textContent,role==="admin"?/不限额/:/剩余 1 \/ 2/);
    assert.match(f.nodes.get("pilot-account-status").textContent,/编译提交关闭/);
    await f.nodes.get("pilot-logout").click();assert.equal(f.nodes.get("pilot-login").hidden,false);assert.equal(f.nodes.get("pilot-logout").hidden,true);assert.equal(f.calls.length,4);
  }
  console.log("PASS: pilot UI login states, logout, unavailable API and Pages isolation (mocked)");
})().catch(e=>{console.error(e);process.exitCode=1;});
