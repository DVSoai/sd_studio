// Read only links displayed on public Facebook video and reel pages.
const fs=require('node:fs');
const {chromium}=require(fs.existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
async function scan(input,limit) {
  if(!/^https:\/\/(?:www\.)?facebook\.com\/[a-zA-Z0-9._-]+\/(?:videos|reels)\/?$/.test(input))throw Error('Link trang Facebook không hợp lệ.');
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:12000});
  try {
    const page=await browser.newPage({viewport:{width:1280,height:1000}});
    // Only the Netscape export selected in SD for this source, never a browser profile.
    if(process.argv[4]==='--cookies'){
      const cookies=[];
      for(const line of fs.readFileSync(process.argv[5],'utf8').split(/\r?\n/)){
        const [domain,children,path,secure,expiry,name,value]=line.replace(/^#HttpOnly_/,'').split('\t');
        if(!name||!path?.startsWith('/')||!value||!/^\.?(?:[\w-]+\.)*facebook\.com$/i.test(domain))continue;
        const expires=Number(expiry);
        if(!Number.isFinite(expires)||(expires>0&&expires<=Date.now()/1000))continue;
        const host=domain.replace(/^\./,'');
        cookies.push({name,value,domain:children==='TRUE'?'.'+host:host,path,
          httpOnly:line.startsWith('#HttpOnly_'),secure:secure==='TRUE',...(expires>0?{expires}:{})});
      }
      if(!cookies.length)throw Error('Hồ sơ Facebook đã hết hạn hoặc thiếu cookie phù hợp.');
      try{await page.context().addCookies(cookies);}
      catch{throw Error('Không áp dụng được hồ sơ Facebook. Hãy kiểm tra tệp Netscape.');}
    }
    const seen=new Map();
    const deadline=Date.now()+60000;
    const pages=[input];
    if(input.match(/\/videos\/?$/))pages.push(input.replace(/\/videos\/?$/,'/reels/'));
    for(const url of pages){
      if(seen.size>=limit||Date.now()>=deadline)break;
      try{await page.goto(url,{timeout:18000,waitUntil:'domcontentloaded'});}
      catch(e){if(seen.size)break;throw e;}
      let idle=0,bottomHits=0;
      for(let step=0;Date.now()<deadline && idle<14 && seen.size<limit;step++){
        await page.waitForTimeout(1250);
        const current=new URL(page.url());
        if(/^\/(?:login|checkpoint|challenge)/.test(current.pathname)){
          if(seen.size)break;
          throw Error('Facebook yêu cầu đăng nhập hoặc xác minh để xem trang này.');
        }
        if(current.pathname.split('/')[1].toLowerCase()!==new URL(url).pathname.split('/')[1].toLowerCase())break;
        // Only dismiss an optional sign-in prompt over an already public grid.
        if(step<3 && await page.locator('[role=main] a[href*="/videos/"],[role=main] a[href*="/reel/"]').count()){
          const close=page.locator('[role=dialog]').getByRole('button',{name:/^(Close|Đóng)$/i}).first();
          if(await close.isVisible())await close.click({timeout:1200}).catch(()=>{});
        }
        const rows=await page.locator('[role=main] a[href],main a[href]').evaluateAll(links=>links.flatMap(a=>{
          const u=new URL(a.href,location.href);
          if(!['www.facebook.com','facebook.com'].includes(u.hostname))return [];
          const id=u.pathname.match(/\/(?:videos|reel)\/(?:[^/]+\/)?(\d{6,24})\/?$/)?.[1] || (['/watch/','/watch','/video.php','/video/video.php'].includes(u.pathname)?u.searchParams.get('v'):null);
          if(!id||!/^\d{6,24}$/.test(id))return [];
          const img=a.querySelector('img');
          const title=(img?.alt||a.getAttribute('aria-label')||a.innerText||'').trim().slice(0,200);
          const thumbnail=img?.src||a.querySelector('image')?.getAttribute('xlink:href')||'';
          return [{id,title:title && title!=='Video thumbnail'?title:'Video Facebook · '+id,thumbnail,webpage_url:'https://www.facebook.com/watch/?v='+id}];
        }));
        const before=seen.size;
        for(const row of rows)if(!seen.has(row.id)&&seen.size<limit)seen.set(row.id,row);
        idle=before===seen.size?idle+1:0;
        const position=await page.evaluate(()=>{
          let target=document.querySelector('[role=main],main');
          while(target && !(target.scrollHeight>target.clientHeight+30 &&
              /scroll|auto/.test(getComputedStyle(target).overflowY)))target=target.parentElement;
          target=target||document.scrollingElement;
          const rect=target.getBoundingClientRect();
          return {x:Math.max(1,Math.min(innerWidth-1,rect.left+rect.width/2)),
                  bottom:target.scrollTop+target.clientHeight>=target.scrollHeight-12};
        });
        bottomHits=position.bottom?bottomHits+1:0;
        await page.mouse.move(position.x,550);
        await page.mouse.wheel(0,bottomHits===3?-1200:820);
        if(bottomHits===3)bottomHits=0;
      }
    }
    if(!seen.size)throw Error('Trang Facebook không hiển thị video công khai. Hãy dán link video riêng.');
    for(const row of seen.values())console.log(JSON.stringify(row));
  }finally{await browser.close();}
}
scan(process.argv[2],Number(process.argv[3])).catch(e=>{console.error(e.message);process.exitCode=1;});

