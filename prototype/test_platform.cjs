const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('prototype/app.html','utf8');
const gate=fs.readFileSync('index.html','utf8');
const data=JSON.parse(fs.readFileSync('catalog/tyfza1-baseline-packages.json','utf8'));
const official=JSON.parse(fs.readFileSync('catalog/official-plugins.json','utf8'));
const nodes=new Map();
function node(id){
  if(!nodes.has(id))nodes.set(id,{value:'',textContent:'',className:'',disabled:false,children:[],events:{},addEventListener(n,f){this.events[n]=f},replaceChildren(){this.children=[]},appendChild(x){this.children.push(x)},dispatchEvent(){}});
  return nodes.get(id);
}
const ids=[50816924245,50819566336,50834093692];
const fetched=[];
const context={document:{querySelectorAll(){return []},getElementById(id){assert(html.includes('id="'+id+'"')||html.includes("id='"+id+"'")||html.includes('id=\\"'+id+'\\"'),id);return node(id)},createElement(){return {textContent:'',children:[],appendChild(x){this.children.push(x)},addEventListener(){}}},createTextNode(t){return {textContent:t}}},fetch:async url=>{
  if(url.includes('official-plugins'))return {ok:true,json:async()=>official};
  if(url.startsWith('./'))return {ok:true,json:async()=>data};
  const id=Number(url.split('/').pop());assert(ids.includes(id));fetched.push(id);
  return {ok:true,json:async()=>({id,status:id===ids[0]?'completed':id===ids[1]?'in_progress':'pending',conclusion:id===ids[0]?'success':null})};
},console,navigator:{},localStorage:{getItem(){return null},setItem(){}},Event:class{}};
context.document.documentElement={dataset:{theme:'light'}};
async function main(){
  vm.runInNewContext([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(x=>x.includes('trackedRuns')),context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(fetched.sort(),ids.slice().sort());
  assert.equal(node('run-50816924245').textContent,'编译成功，离线验收通过');
  assert.equal(node('run-50819566336').textContent,'编译中');
  assert.equal(node('run-50834093692').textContent,'等待中');
  assert.match(node('pon-pkg-status').textContent,/495 个包里匹配/);
  assert.equal(node('pon-packages').children.length,60);
  const input=node('pon-pkg-search');input.value='tcpdump';input.events.input();
  assert(node('pon-packages').children.length>0);
  input.value='NO_SUCH_PACKAGE_123456';input.events.input();
  assert.equal(node('pon-packages').children.length,0);
  assert.match(html,/每天 2 次/);
  for(const id of ['theme-toggle','theme-label','repos','custom','records','pilot-account'])assert(html.includes('id="'+id+'"'),id);
  for(const href of ['#custom','#records','#repos','#pilot-account'])assert(html.includes('href="'+href+'"'),href);
  assert.match(html,/<html lang="zh-CN" data-theme="light">/);assert.match(html,/niuma-theme.*:"light"/);assert.match(html,/data-theme="dark"/);assert.match(html,/prefers-reduced-motion/);
  for(const t of ['const CATEGORIES=','x86 / 64 软路由','"pon"','光猫','只装一个','配置摘要','编译提交未开放，管理员真编译待调度凭据','proxy:"passwall2"','pon-pkg-search','更多设置','已选 '])assert(html.includes(t),t);
  assert(!html.includes('step-no'),'six-step numbering removed');
  assert(!html.includes('id="catalog"'),'standalone catalog removed');
  assert(official.version==='25.12.6');assert(official.groups.reduce((n,g)=>n+g.items.length,0)>=120);
  assert.match(node('x86-pkg-status').textContent,/官方插件/);
  for(const t of ['第三方源','OpenWrt 官方 25.12.6','x86-pkg-search','待验证'])assert(html.includes(t),t);
  assert(html.length<80000,'page stays light (data+login inlined, CDN blocks subresources): '+html.length);
  assert(!html.includes('<script src='),'no external script: CDN bot challenge blocks it');
  assert(!html.includes("fetch('./catalog"),'no catalog fetch: CDN bot challenge blocks it');
  for(const t of ['PassWall','OpenClash','Nikki','HomeProxy','SSR-Plus','科学上网','cat-tabs','x86-pkg-search','495'])assert(!gate.includes(t),'gate hides '+t);
  for(const t of ['使用 GitHub 登录','选设备','挑插件','云端编译','每天计划 2 次','编译提交未开放','gate-login','/api/app','prefers-reduced-motion'])assert(gate.includes(t),'gate has '+t);
  assert(!gate.includes('<script src='),'gate no external script');
  assert(gate.length<20000,'gate stays light: '+gate.length);
  console.log('PASS: login-gate homepage hides custom content, app page simple one-line, catalog search in pon panel, live status paths, quota text; mocked HTTP/DOM, not browser E2E');
}
main().catch(e=>{console.error(e);process.exitCode=1});
