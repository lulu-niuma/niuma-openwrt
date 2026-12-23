const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('index.html','utf8');
const data=JSON.parse(fs.readFileSync('catalog/tyfza1-baseline-packages.json','utf8'));
const nodes=new Map();
function node(id){
  if(!nodes.has(id))nodes.set(id,{value:'',textContent:'',className:'',disabled:false,children:[],events:{},addEventListener(n,f){this.events[n]=f},replaceChildren(){this.children=[]},appendChild(x){this.children.push(x)}});
  return nodes.get(id);
}
const ids=[50816924245,50819566336,50834093692];
const fetched=[];
const context={document:{querySelectorAll(){return []},getElementById(id){assert(html.includes('id="'+id+'"'));return node(id)},createElement(){return {textContent:'',children:[],appendChild(x){this.children.push(x)},addEventListener(){}}},createTextNode(t){return {textContent:t}}},fetch:async url=>{
  if(url.startsWith('./'))return {ok:true,json:async()=>data};
  const id=Number(url.split('/').pop());assert(ids.includes(id));fetched.push(id);
  return {ok:true,json:async()=>({id,status:id===ids[0]?'completed':id===ids[1]?'in_progress':'pending',conclusion:id===ids[0]?'success':null})};
},console,navigator:{}};
async function main(){
  vm.runInNewContext([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(x=>x.includes('trackedRuns')),context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(fetched.sort(),ids.slice().sort());
  assert.equal(node('run-50816924245').textContent,'编译成功，离线验收通过');
  assert.equal(node('run-50819566336').textContent,'编译中');
  assert.equal(node('run-50834093692').textContent,'等待中');
  assert.match(node('inventory-status').textContent,/495 \/ 495/);
  assert.equal(node('inventory-results').children.length,60);
  const input=node('inventory-filter');input.value='tcpdump';input.events.input();
  assert(node('inventory-results').children.some(x=>x.textContent.startsWith('tcpdump-')));
  input.value='NO_SUCH_PACKAGE_123456';input.events.input();
  assert.equal(node('inventory-results').children.length,0);
  assert.match(html,/每天 2 次/);
  for(const id of ['site-nav','nav-burger','theme-toggle','theme-label','repos'])assert(html.includes('id="'+id+'"'),id);
  for(const href of ['#categories','#cat-x86','#cat-pon','#catalog','#rules','#records','#repos','#pilot-account'])assert(html.includes('href="'+href+'"'),href);
  assert.match(html,/<html lang="zh-CN" data-theme="light">/);assert.match(html,/niuma-theme.*:"light"/);assert.doesNotMatch(html,/niuma-theme"\)\|\|"dark"/);assert.match(html,/data-theme="dark"/);assert.match(html,/prefers-reduced-motion/);
  for(const t of ['const CATEGORIES=','x86 / 64 软路由','"pon"','光猫','代理插件（只装一个）','配置摘要','编译提交未开放，管理员真编译待调度凭据','defaultProxy:"passwall2"','pon-pkg-search','docs/CATEGORIES.md'])assert(html.includes(t),t);
  console.log('PASS: real inventory and filtering, three live status paths, retained baseline audit, quota text; mocked HTTP/DOM, not browser E2E');
}
main().catch(e=>{console.error(e);process.exitCode=1});
