const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const url = 'https://lulu-niuma.github.io/niuma-openwrt/';
async function main() {
  const browser=await chromium.launch({headless:true});
  try {
    for(const viewport of [{width:1280,height:900},{width:360,height:800}]){
      const ctx=await browser.newContext({viewport,permissions:['clipboard-read','clipboard-write']});
      try{
        const page=await ctx.newPage();
        const errors=[];
        page.on('pageerror', e=>errors.push(e.message));
        const response=await page.goto(url,{waitUntil:'domcontentloaded',timeout:45000});
        assert(response && response.ok(),'Deployed page must load');
        await page.waitForFunction(()=>!document.getElementById('inventory-filter').disabled,{},{timeout:30000});
        assert.match(await page.locator('#inventory-status').innerText(),/495 \/ 495/);
        assert.equal(await page.locator('#inventory-results li').count(),60);
        await page.locator('#inventory-filter').fill('tcpdump');
        await page.waitForFunction(()=>Array.from(document.querySelectorAll('#inventory-results li')).some(x=>x.textContent.startsWith('tcpdump-')));
        await page.locator('#inventory-filter').fill('NO_SUCH_PACKAGE_123456');
        assert.equal(await page.locator('#inventory-results li').count(),0);
        await page.locator('#inventory-filter').fill('');
        await page.locator('#packages input[value=htop]').check();
        await page.locator('#packages input[value=curl]').check();
        assert.equal(await page.locator('#package-list').innerText(),'htop curl');
        await page.locator('#copy').click();
        await page.waitForFunction(()=>document.getElementById('package-list').textContent.startsWith('已复制：'));
        assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'htop curl');
        await page.locator('#packages input[value=htop]').uncheck();
        assert.equal(await page.locator('#package-list').innerText(),'curl');
        assert.match(await page.locator('body').innerText(),/每天 2 次/);
        assert.match(await page.locator('body').innerText(),/正式用户提交尚未开放/);
        assert.equal(await page.locator('a[href*="/artifacts/17452834715"]').count(),1);
        assert.equal(await page.locator('a[href*="/actions/runs/50840821788"]').count(),1);
        for(const variant of ['original','without-tcpdump']){
          await page.locator('#tyfza1-variant').selectOption(variant);
          await page.locator('#tyfza1-copy').click();
          await page.waitForFunction(()=>document.getElementById('tyfza1-copy-status').textContent.startsWith('已复制参数：'));
          assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'source_run=50834093692\nsource_commit=e5c239339401db0de052757d65fccc63f0744dc7\nvariant='+variant);
        }
        assert.equal(await page.locator('a[href*="/artifacts/17465693211"]').count(),1);
        assert.equal(await page.locator('a[href*="/artifacts/17464431870"]').count(),1);
        const refresh=page.locator('#refresh-builds');
        await page.waitForFunction(()=>!document.getElementById('refresh-builds').disabled,{}, {timeout:45000});
        await refresh.click();
        await page.waitForFunction(()=>!document.getElementById('refresh-builds').disabled,{}, {timeout:45000});
        const refreshText=await page.locator('#build-refresh-result').innerText();
        assert.match(refreshText,/已读取 GitHub|未能更新/);
        const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1);
        if(overflow) console.error('Overflow elements:', await page.evaluate(()=>Array.from(document.querySelectorAll('body *')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,12).map(e=>({tag:e.tagName,id:e.id,right:e.getBoundingClientRect().right}))));
        assert(!overflow,'Horizontal document overflow at '+viewport.width);
        assert.deepEqual(errors,[]);
        console.log('PASS viewport',viewport.width,'selection, clipboard, live inventory, no overflow, owner-only, refresh:',refreshText);
      }finally{await ctx.close();}
    }
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
