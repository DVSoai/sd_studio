// Read only links displayed on public Facebook video and reel pages.
const fs=require('node:fs');
const {chromium}=require(fs.existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
async function scan(input,limit) {
  if(!/^https:\/\/(?:www\.)?facebook\.com\/[a-zA-Z0-9._-]+\/(?:videos|reels)\/?$/.test(input))throw Error('Link trang Facebook không hợp lệ.');
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:12000});
  try {
    const page=await browser.newPage({viewport:{width:1280,height:1000}});
    const seen=new Map();
    const pages=[input];
    if(input.match(/\/videos\/?$/))pages.push(input.replace(/\/videos\/?$/,'/reels/'));
    for(const url of pages){
      if(seen.size>=limit)break;
      try{await page.goto(url,{timeout:18000,waitUntil:'domcontentloaded'});}
      catch(e){if(seen.size)break;throw e;}
      let idle=0;
      for(let step=0;step<14 && idle<4 && seen.size<limit;step++){
        await page.waitForTimeout(1500);
        const rows=await page.locator('a[href]').evaluateAll(links=>links.flatMap(a=>{
          const u=new URL(a.href,location.href);
          if(!['www.facebook.com','facebook.com'].includes(u.hostname))return [];
          const id=u.pathname.match(/\/(?:videos|reel)\/(?:[^/]+\/)?(\d{6,24})\/?$/)?.[1] || (u.pathname==='/watch/'?u.searchParams.get('v'):null);
          if(!id||!/^\d{6,24}$/.test(id))return [];
          const img=a.querySelector('img');
          const title=(img?.alt||a.getAttribute('aria-label')||a.innerText||'').trim().slice(0,200);
          const thumbnail=img?.src||a.querySelector('image')?.getAttribute('xlink:href')||'';
          return [{id,title:title && title!=='Video thumbnail'?title:'Video Facebook · '+id,thumbnail,webpage_url:'https://www.facebook.com/watch/?v='+id}];
        }));
        const before=seen.size;
        for(const row of rows)if(!seen.has(row.id)&&seen.size<limit)seen.set(row.id,row);
        idle=before===seen.size?idle+1:0;
        await page.mouse.wheel(0,950);
      }
    }
    if(!seen.size)throw Error('Trang Facebook không hiển thị video công khai. Hãy dán link video riêng.');
    for(const row of seen.values())console.log(JSON.stringify(row));
  }finally{await browser.close();}
}
scan(process.argv[2],Number(process.argv[3])).catch(e=>{console.error(e.message);process.exitCode=1;});

