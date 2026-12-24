'use strict';
const fs=require('node:fs'),path=require('node:path');
const {chromium}=require(fs.existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
const home='https://www.rednote.com/';
const channels=['','movie_and_tv','fashion','cosmetics','food','travel','household_product','gaming','fitness','love'];
const notePath=/^\/(?:explore|discovery\/item|search_result)\/([a-f0-9]{24})\/?$/;
const profilePath=/^\/user\/profile\/([a-f0-9]{24})\/?$/;
function allowed(u){
  return u.protocol==='https:'&&!u.port&&!u.username&&!u.password&&/(^|\.)(rednote\.com|xiaohongshu\.com|xhslink\.com)$/.test(u.hostname);
}
function address(id){return home+'discovery/item/'+id}
function card(id,n){
  if(!/^[a-f0-9]{24}$/.test(id)||n?.type!=='video')return;
  const duration=Number(n.video?.capa?.duration||n.video?.media?.video?.duration)||0;
  const pic=n.cover?.urlDefault||n.imageList?.[0]?.urlDefault||n.cover?.url||'';
  return {id,address:address(id),title:(n.displayTitle||n.title||n.desc||n.user?.nickname||id).slice(0,300),
    author:n.user?.nickname||n.user?.nickName||'',badge:duration?duration.toFixed(1):'',duration:Math.round(duration),
    cover:/^https?:\/\/[\w.-]+\.(xhscdn\.com|xhscdn\.net|rednotecdn\.com)\//.test(pic)?pic.replace(/^http:/,'https:'):''};
}
async function save(media,quality,stage){
  if(!media||media.video?.drmType)throw Error('Không có luồng MP4 công khai tương thích.');
  const max=parseInt(quality)||Infinity;
  const size=x=>Math.min(x.width,x.height);
  const streams=['h264','h265','av1'].flatMap(k=>media.stream?.[k]||[]).filter(x=>x.format==='mp4'&&x.duration>0);
  streams.sort((a,b)=>Number(size(b)<=max)-Number(size(a)<=max)||(size(a)>max?1:-1)*(size(a)-size(b))||b.size-a.size);
  const file=path.join(stage,'result.mp4');
  for(const s of streams)for(const link of new Set([s.masterUrl,...(s.backupUrls||[])])){
    if(!/^https?:\/\/[\w.-]+\.(rednotecdn\.com|xhscdn\.com|xhscdn\.net)\//.test(link))continue;
    const r=await fetch(link.replace(/^http:/,'https:'),{redirect:'error',headers:{Referer:home},signal:AbortSignal.timeout(600000)}).catch(()=>null);
    if(!r)continue;
    const total=Number(s.size||r.headers.get('content-length'));
    if(!r.ok||!total||!/(video|octet-stream)/.test(r.headers.get('content-type'))){await r.body?.cancel();continue}
    const fd=fs.openSync(file,'w'),start=Date.now();
    let got=0,last=0;
    try{
      for await(const bytes of r.body){
        fs.writeFileSync(fd,bytes);got+=bytes.length;
        if(Date.now()-last>200){
          last=Date.now();
          console.log('SD_PROGRESS '+Math.min(99,100*got/total).toFixed(1)+'% '+(got/1048576*1000/Math.max(1,last-start)).toFixed(2)+'MiB/s');
        }
      }
    }catch(e){if(e.code)throw e;continue}finally{fs.closeSync(fd)}
    if(got!==total)continue;
    console.log('SD_DURATION '+s.duration/1000);
    return;
  }
  throw Error('Không tải đủ dữ liệu từ các luồng MP4 công khai của Xiaohongshu.');
}
async function run([action,text,category,limit,skip]){
  const download=action==='download',feed=text==='-';
  if(!download&&/^notes:[a-f0-9]{24}(,[a-f0-9]{24})*$/.test(text)){
    const ids=text.slice(6).split(','),part=ids.slice(+skip,+skip + +limit);
    const b=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:12000});
    try{
      const series=[];
      async function read(id){
        const p=await b.newPage({serviceWorkers:'block',acceptDownloads:false});
        try{
          await p.route('**/*',r=>['media','image','font'].includes(r.request().resourceType())?r.abort():r.continue());
          await p.goto(address(id),{waitUntil:'domcontentloaded',timeout:9500});
          await p.waitForFunction(k=>window.__INITIAL_STATE__?.note?.noteDetailMap?.[k]?.note?.type,id,{timeout:3500});
          return card(id,await p.evaluate(k=>window.__INITIAL_STATE__.note.noteDetailMap[k].note,id));
        }finally{await p.close()}
      }
      for(let i=0;i<part.length;i+=4){
        const results=await Promise.allSettled(part.slice(i,i+4).map(read));
        for(const r of results)if(r.value)series.push(r.value);
      }
      if(!series.length)throw Error('Danh sách chưa trả video Xiaohongshu công khai.');
      return console.log(JSON.stringify({series,missing:part.length-series.length,hasNext:+skip+part.length<ids.length}));
    }finally{await b.close()}
  }
  const channel=channels[+category];
  const u=new URL(feed?home+(channel?'?channel_id=homefeed.'+channel+'_v3':''):text);
  if(!allowed(u))throw Error('Liên kết Xiaohongshu không hợp lệ.');
  const id=u.pathname.match(notePath)?.[1];
  if(!feed&&!id&&!profilePath.test(u.pathname)&&!u.hostname.endsWith('xhslink.com'))throw Error('Hãy nhập liên kết bài đăng hoặc trang cá nhân.');
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:12000});
  try{
    const p=await browser.newPage({serviceWorkers:'block',acceptDownloads:false,viewport:{width:1550,height:980}});
    await p.route('**/*',r=>{
      const req=r.request();
      if(req.isNavigationRequest()&&req.frame()===p.mainFrame()&&!allowed(new URL(req.url())))return r.abort();
      return ['media','font','image'].includes(req.resourceType())?r.abort():r.continue();
    });
    const dest=id?address(id):profilePath.test(u.pathname)?home+u.pathname.slice(1):u.href;
    await p.goto(dest,{waitUntil:'domcontentloaded',timeout:22000});
    await p.waitForFunction(()=>window.__INITIAL_STATE__?.note?.noteDetailMap||document.querySelector('.note-item'),null,{timeout:9000}).catch(()=>{});
    const current=new URL(p.url()),key=id||current.pathname.match(notePath)?.[1];
    if(key){
      await p.waitForFunction(k=>window.__INITIAL_STATE__?.note?.noteDetailMap?.[k]?.note?.type,key,{timeout:6500}).catch(()=>{});
      const n=await p.evaluate(k=>window.__INITIAL_STATE__?.note?.noteDetailMap?.[k]?.note,key);
      const row=card(key,n);
      if(!row)throw Error('Bài đăng không có video công khai hoặc yêu cầu đăng nhập.');
      if(download)return await save(n.video.media,category,limit);
      return console.log(JSON.stringify({series:[row],hasNext:false}));
    }
    if(download||!feed&&!profilePath.test(current.pathname))throw Error('Không đọc được liên kết video Xiaohongshu.');
    await p.waitForSelector('.note-item',{timeout:11000}).catch(()=>{});
    if(feed&&channel&&await p.locator('.channel-container .active').getAttribute('id',{timeout:3500}).catch(()=>null)!=='homefeed.'+channel+'_v3')
      throw Error('Nguồn chưa trả đúng thể loại. Hãy thử lại.');
    const owner=current.pathname.match(profilePath)?.[1];
    if(!feed&&profilePath.test(u.pathname)&&owner!==u.pathname.match(profilePath)[1])
      throw Error('Xiaohongshu chuyển sang trang của người dùng khác.');
    const rows=new Map();
    for(let i=0;i<10;i++){
      const batch=await p.evaluate(owner=>{
        const state=window.__INITIAL_STATE__;
        const source=owner?state?.user?.notes:state?.feed?.feeds;
        const list=source?.value||source?._value||source;
        if(!Array.isArray(list))return [];
        const videos=list.flat().map(x=>({id:x.noteCard?.noteId||x.id||x.noteId,n:x.noteCard}))
          .filter(x=>x.n?.type==='video'&&(!owner||!x.n.user?.userId||x.n.user.userId===owner));
        if(!owner||videos.every(x=>x.id))return videos;
        // Hydrated cards may expose a permalink even when the initial state lacks noteId.
        // Never use the profile link itself, a position in the grid or a duplicate title.
        const links=new Map();
        for(const item of document.querySelectorAll('.note-item')){
          const title=item.querySelector('.title')?.innerText.trim();
          if(!title)continue;
          for(const a of item.querySelectorAll('a[href]')){
            if(a.origin!==location.origin)continue;
            const path=a.pathname;
            const id=path.match(/^\/(?:explore|discovery\/item|search_result)\/([0-9a-f]{24})\/?$/)?.[1]
              ||(path.startsWith('/user/profile/'+owner+'/')&&path.split('/')[4]);
            if(!id||id===owner||!/^[0-9a-f]{24}$/.test(id))continue;
            if(!links.has(title))links.set(title,new Set());
            links.get(title).add(id);
          }
        }
        for(const x of videos){
          const title=(x.n.displayTitle||x.n.title||'').trim();
          const matches=links.get(title);
          if(!x.id&&x.n.user?.userId===owner&&matches?.size===1&&
             videos.filter(v=>(v.n.displayTitle||v.n.title||'').trim()===title).length===1)
            x.id=[...matches][0];
        }
        return videos;
      },feed?null:owner);
      if(!feed&&batch.length&&batch.every(x=>!x.id)&&!rows.size){
        if(i===0){await p.waitForTimeout(1000);continue}
        throw Error('Trang cá nhân ẩn mã bài đăng với khách. Hãy dán danh sách link video công khai để quét.');
      }
      for(const {id,n} of batch){const c=card(id,n);if(c)rows.set(id,c)}
      if(rows.size>+skip + +limit)break;
      if(await p.locator('.login-container,.login-modal').first().isVisible())break;
      await p.mouse.move(900,720);await p.mouse.wheel(0,4800);await p.waitForTimeout(850);
    }
    if(rows.size<=+skip)throw Error('Xiaohongshu chưa trả thêm video công khai. Kiểm tra yêu cầu đăng nhập trên nguồn.');
    console.log(JSON.stringify({series:[...rows.values()].slice(+skip,+skip + +limit),hasNext:rows.size>+skip + +limit}));
  }finally{await browser.close()}
}
run(process.argv.slice(2)).catch(e=>{console.error(e.message.split('\n')[0]);process.exitCode=1});
