'use strict';
// Public BiliBili metadata only. Video downloads resolve the public page again.
const base='https://www.bilibili.com/';
const api='https://api.bilibili.com/x/web-interface/';
const ids=[0,1,181,4,3,160,211,36,188,5];
async function query(route){
  const r=await fetch(api+route,{headers:{Referer:base},signal:AbortSignal.timeout(10000)});
  if(!r.ok)throw Error('BiliBili HTTP '+r.status);
  const j=await r.json();
  if(j.code!==0)throw Error('BiliBili: '+j.message+' ('+j.code+')');
  return j.data;
}
function clip(x,part){
  const id=x.bvid;
  if(!/^BV[\w]{10}$/.test(id))throw Error('Mã BV không hợp lệ.');
  const suffix=part?'?p='+part.page:'';
  const s=part?.duration||x.duration||0;
  const badge=[Math.floor(s/60),s%60].map((n,i)=>i?String(n).padStart(2,'0'):String(n)).join(':');
  const cover=new URL(x.pic||'',base);
  return {id:id+suffix,title:part?x.title+' · '+part.part:x.title,author:x.owner?.name||'',
    address:base+'video/'+id+suffix,badge,duration:s,
    cover:cover.hostname.endsWith('.hdslb.com')?'https://'+cover.host+cover.pathname:''};
}
async function search(text,page){
  const {chromium}=require(require('fs').existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:10000});
  try{
    const p=await browser.newPage({serviceWorkers:'block',acceptDownloads:false});
    await p.route('**/*',r=>['media','image','font'].includes(r.request().resourceType())?r.abort():r.continue());
    const start=(page-1)*16;
    let series=[],more=false;
    for(let n=Math.floor(start/36)+1;n<=Math.floor((start+15)/36)+1;n++){
      await p.goto('https://search.bilibili.com/video?keyword='+encodeURIComponent(text)+'&page='+n,{waitUntil:'domcontentloaded',timeout:15000});
      await p.locator('.bili-video-card h3').first().waitFor({timeout:6500}).catch(()=>{});
      const rows=await p.locator('.bili-video-card').evaluateAll(cards=>cards.map(c=>{
        const id=c.querySelector('a[href*="/video/BV"]')?.href.match(/\/video\/(BV[A-Za-z0-9]{10})/)?.[1];
        const img=c.querySelector('img');
        const cover=img?.getAttribute('data-src')||img?.src||c.querySelector('source')?.srcset?.split(' ')[0]||'';
        const badge=c.querySelector('.bili-video-card__stats__duration')?.textContent?.trim()||'';
        return {id,title:c.querySelector('h3')?.textContent.trim(),badge,cover,
          author:c.querySelector('.bili-video-card__info--author')?.textContent.trim()||''};
      }).filter(x=>x.id&&x.title));
      if(!rows.length&&/验证|captcha|412|访问受限/i.test((await p.innerText('body')).slice(0,500)))throw Error('BiliBili đang tạm giới hạn tìm kiếm.');
      const offset=Math.max(0,start-36*(n-1));
      const take=16-series.length;
      for(const x of rows.slice(offset,offset+take)){
        const img=new URL(x.cover,base);
        x.cover=img.hostname.endsWith('.hdslb.com')?'https://'+img.host+img.pathname.split('@')[0]:'';
        x.address=base+'video/'+x.id;
        x.duration=x.badge.split(':').reduce((v,k)=>60*v+Number(k),0)||0;
        series.push(x);
      }
      more=offset+take<rows.length||rows.length>=36;
      if(!more)break;
    }
    return {series,hasNext:more};
  }finally{await browser.close()}
}
async function ranking(rid){
  const {chromium}=require(require('fs').existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:12000});
  try{
    const p=await browser.newPage({serviceWorkers:'block',acceptDownloads:false});
    await p.route('**/*',r=>['media','image','font'].includes(r.request().resourceType())?r.abort():r.continue());
    await p.goto(base+'v/popular/rank/douga',{waitUntil:'domcontentloaded',timeout:20000});
    const res=await p.request.get(api+'ranking/v2?rid='+rid+'&type=all',{headers:{Referer:base},timeout:12000});
    const j=await res.json().catch(()=>({}));
    if(!j.data?.list?.length)throw Error('BiliBili chưa trả bảng xếp hạng của thể loại này.');
    return j.data.list;
  }finally{await browser.close()}
}
// Read the public channel page if the playlist reader could not list videos.
async function channel(url,start,limit,batch){
  if(!/^https:\/\/space\.bilibili\.com\/\d+\/video$/.test(url))throw Error('Kênh không hợp lệ.');
  const {chromium}=require(require('fs').existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
  const b=await chromium.launch({channel:'msedge',chromiumSandbox:true});
  try{
    const p=await b.newPage({serviceWorkers:'block',acceptDownloads:false});
    await p.route('**/*',r=>['media','image','font'].includes(r.request().resourceType())?r.abort():r.continue());
    const series=[];
    let size=40,total=0,pos=start;
    const take=batch?96:16;
    const deadline=Date.now()+28000;
    for(let i=0;i<5&&series.length<take&&pos<limit;i++){
      if(series.length&&Date.now()>deadline)break;
      try{
      const page=i===0?1:Math.floor(pos/size)+1;
      const ready=p.waitForResponse(r=>{
        const u=new URL(r.url());
        return u.hostname==='api.bilibili.com'&&u.pathname.endsWith('/arc/search')&&u.searchParams.get('mid')===url.split('/')[3];
      },{timeout:11500}).catch(()=>null);
      if(i===0)await p.goto(url,{waitUntil:'domcontentloaded',timeout:12500});
      else {
        const button=p.locator('[class*="pagination"] button,[class*="pagination"] [class*="item"],.vui_pagenation--btn').filter({hasText:new RegExp('^'+page+'$')}).first();
        await button.click({timeout:5000}).catch(()=>{throw Error('Kênh BiliBili chưa hiển thị trang '+page);});
      }
      const res=await ready;
      const data=res?.ok()?await res.json().catch(()=>null):null;
      const info=data?.data?.page,rows=data?.data?.list?.vlist;
      if(!rows||!info?.ps||Number(info.pn)!==page)throw Error('BiliBili chưa trả video công khai của kênh. Hãy thử lại sau hoặc nhập link video.');
      size=Number(info.ps);total=Number(info.count);
      if(Math.floor(pos/size)+1!==page)continue;
      const offset=pos%size;
      for(const x of rows.slice(offset,offset+Math.min(limit-pos,take-series.length))){
        const duration=String(x.length||'0').split(':').reduce((t,n)=>60*t+Number(n),0);
        series.push(clip({...x,duration,owner:{name:x.author}}));
        pos++;
      }
      if(pos>=total||!rows.length)break;
      }catch(error){
        if(series.length<16)throw error;
        break;
      }
    }
    const hasNext=pos<Math.min(total,limit);
    if(hasNext&&series.length>16)series.length-=series.length%16;
    return {series,hasNext};
  }finally{await b.close()}
}
async function run([mode,arg,pageStr,limitStr]){
  const page=Number(pageStr),limit=Number(limitStr),start=16*(page-1);
  let series=[],hasNext=false;
  if(mode==='channel'||mode==='channel-batch')return console.log(JSON.stringify(await channel(arg,start,limit,mode==='channel-batch')));
  if(mode==='search')return console.log(JSON.stringify(await search(arg,page)));
  if(mode==='category'){
    if(!+arg){
      const j=await query('popular?pn='+page+'&ps=16');
      series=j.list.map(x=>clip(x));hasNext=!j.no_more&&series.length===16;
    }else{
      const rows=await ranking(ids[+arg]);
      series=rows.slice(start,start+16).map(x=>clip(x));hasNext=rows.length>start+16;
    }
  }else if(mode==='ids'){
    const keys=arg.split(',').filter(x=>/^(BV[a-zA-Z0-9]{10}|av\d+)$/.test(x)).slice(0,16);
    for(let i=0;i<keys.length;i+=4){
      const rows=await Promise.allSettled(keys.slice(i,i+4).map(async k=>clip(await query('view?'+(k.startsWith('av')?'aid='+k.slice(2):'bvid='+k)))));
      for(const row of rows)if(row.status==='fulfilled')series.push(row.value);
    }
    if(keys.length&&!series.length)throw Error('Không đọc được thông tin video BiliBili.');
    hasNext=keys.length===16;
  }else{
    let url=new URL(arg);
    if(url.hostname==='b23.tv'){
      const r=await fetch(url,{redirect:'manual',signal:AbortSignal.timeout(10000)});
      url=new URL(r.headers.get('location'),base);
    }
    const key=url.pathname.match(/\/video\/(BV[a-zA-Z0-9]{10}|av\d+)\/?$/)?.[1];
    if(!key||!/(^|\.)bilibili\.com$/.test(url.hostname))throw Error('Liên kết BiliBili không hợp lệ.');
    const x=await query('view?'+(key.startsWith('av')?'aid='+key.slice(2):'bvid='+key));
    const n=Number(url.searchParams.get('p')||1);
    if(!x.pages?.[n-1])throw Error('Không tìm thấy phần video này.');
    if(mode==='scan'&&x.pages.length>1&&!url.searchParams.has('p')){
      series=x.pages.slice(start,Math.min(start+16,limit)).map(v=>clip(x,v));
      hasNext=start+16<Math.min(limit,x.pages.length);
    }else series=[clip(x,x.pages.length>1?x.pages[n-1]:null)];
  }
  console.log(JSON.stringify({series,hasNext}));
}
run(process.argv.slice(2)).catch(e=>{console.error(e.message.split('\n')[0]);process.exitCode=1});

