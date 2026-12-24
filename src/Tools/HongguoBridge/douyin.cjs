'use strict';
const fs=require('node:fs'),path=require('node:path');
const {chromium}=require(fs.existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
const tags=['','100000','300205','300206','300209','300215','300204','300213','300214','300216','300207','300221','300217','300220','300219','300218','300222'];
const home='https://www.douyin.com/';
function target(text){
  if(!text||text==='-')return {url:home+'jingxuan',type:'feed'};
  const link=text.match(/https?:\/\/[^\s，。！]+/i)?.[0]||text;
  const u=new URL(link);
  if(!/^https?:$/.test(u.protocol)||u.port||u.username||u.password||!/(^|\.)(ies)?douyin\.com$/.test(u.hostname))throw Error('Cần liên kết Douyin.');
  const id=u.searchParams.get('modal_id')||u.pathname.match(/^\/(?:share\/)?(?:video|note)\/(\d+)\/?$/)?.[1];
  if(/^\d{10,22}$/.test(id))return {url:home+'video/'+id,type:'video',id};
  const profile=u.pathname.match(/^\/(?:share\/)?user\/([\w-]+)\/?$/);
  if(profile)return {url:home+'user/'+profile[1],type:'user',uid:profile[1]};
  if(u.hostname==='v.douyin.com'&&/^\/[\w-]+\/?$/.test(u.pathname))return {url:'https://v.douyin.com'+u.pathname,type:'short'};
  throw Error('Hãy dán liên kết video hoặc trang cá nhân Douyin.');
}
function card(a){
  const sec=Math.round((a.duration||a.video.duration||0)/1000);
  return {id:a.aweme_id,address:home+'video/'+a.aweme_id,title:(a.desc||a.author?.nickname||'Douyin').slice(0,400),
    author:a.author?.nickname||'',cover:a.video.cover?.url_list?.find(x=>x.startsWith('https://'))||'',
    badge:!sec?"Douyin":[Math.floor(sec/60),sec%60].map(x=>String(x).padStart(2,'0')).join(':')};
}
// Public profile pages can render the author's posts without a post-list response.
// Never take links from the recommendations or the trending footer.
async function visiblePosts(p,uid){
  return p.evaluate(uid=>{
    if(location.pathname.replace(/\/$/,'')!=='/user/'+uid)return [];
    const author=document.title.replace(/的抖音\s*-.*/,'');
    return [...document.querySelectorAll('[data-e2e="user-post-list"] a[href*="/video/"]')].flatMap(a=>{
      const u=new URL(a.href),id=u.pathname.match(/^\/video\/(\d{10,22})\/?$/)?.[1];
      if(!id||u.hostname!=='www.douyin.com')return [];
      const img=a.querySelector('img');
      const title=img?.alt||a.innerText.trim().split('\n').pop()||'';
      const cover=img?.currentSrc||img?.src||img?.dataset.src||'';
      return [{aweme_id:id,author:{nickname:author},desc:title,video:{cover:{url_list:[cover]}}}];
    });
  },uid).catch(()=>[]);
}
async function scan(t,tag,limit,skip){
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:12000});
  try{
    const p=await browser.newPage({serviceWorkers:'block',acceptDownloads:false,viewport:{width:1600,height:900}});
    await p.route('**/*',r=>{
      const req=r.request();
      if(req.isNavigationRequest()&&req.frame()===p.mainFrame()&&!/(^|\.)(ies)?douyin\.com$/.test(new URL(req.url()).hostname))return r.abort();
      return ['media','image','font'].includes(req.resourceType())?r.abort():r.continue();
    });
    const list=new Map();
    let changed=0,more=false;
    p.on('response',async r=>{
      const u=new URL(r.url());
      if(!u.hostname.endsWith('.douyin.com')||!r.ok()||!r.headers()['content-type']?.includes('json'))return;
      const type=u.pathname.endsWith('/module/feed/')?'feed':u.pathname.endsWith('/aweme/detail/')?'video':u.pathname.endsWith('/aweme/post/')?'user':'';
      if(!type||type!==t.type||type==='feed'&&(u.searchParams.get('tag_id')||'')!==tag)return;
      const j=await r.json().catch(()=>null);
      if(!j)return;
      for(const a of j.aweme_list||[j.aweme_detail]){
        if(type==='user'&&(a?.author?.sec_uid||u.searchParams.get('sec_user_id'))!==t.uid)continue;
        if(!a?.video||!(a.duration||a.video.duration)||a.is_ads||a.images?.length||!/^\d{10,22}$/.test(a.aweme_id)||t.id&&t.id!==a.aweme_id)continue;
        if(!list.has(a.aweme_id))changed=Date.now();
        list.set(a.aweme_id,a);
      }
      more=!!j.has_more;
    });
    if(t.type==='short'){
      p.on('framenavigated',frame=>{
        if(frame===p.mainFrame()&&t.type==='short')try{Object.assign(t,target(frame.url()))}catch{}
      });
    }
    // The initial feed can replace a tab selected before hydration.
    const ready=tag&&t.type==='feed'?p.waitForResponse(r=>{
      const u=new URL(r.url());
      return u.hostname.endsWith('.douyin.com')&&u.pathname.endsWith('/module/feed/')&&r.ok();
    },{timeout:14000}).catch(()=>null):null;
    await p.goto(t.url,{waitUntil:'commit',timeout:16000});
    if(tag&&t.type==='feed'){
      await ready;
      try{
        await p.waitForFunction(id=>[...document.querySelectorAll('#semiTab'+id)].some(el=>{
          const r=el.getBoundingClientRect();
          return r.width&&r.height&&el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
        }),tag,{timeout:12000}).catch(()=>{});
        const tabs=p.locator('#semiTab'+tag+':visible');
        let clicked=false;
        for(const tab of await tabs.all()){
          const point=await tab.evaluate(el=>{
            const r=el.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;
            return el.contains(document.elementFromPoint(x,y))?{x,y}:null;
          }).catch(()=>null);
          if(point){await p.mouse.click(point.x,point.y);clicked=true;break}
        }
        if(!clicked)await tabs.last().click({timeout:4000});
      }catch(error){
        throw Error('Chưa chọn được chủ đề Douyin. Trang nguồn có thể đang chờ đăng nhập hoặc xác minh.');
      }
    }
    const end=Date.now()+26000;
    let scroll=0, retried=false,visible=false;
    let lastCheck=0,usedShare=false;
    while(Date.now()<end){
      await p.waitForTimeout(200);
      if(t.type==='user'&&Date.now()-lastCheck>900){
        lastCheck=Date.now();
        for(const post of await visiblePosts(p,t.uid)){
          visible=true;
          if(!list.has(post.aweme_id)){list.set(post.aweme_id,post);changed=Date.now()}
        }
        if(!list.size&&!usedShare&&Date.now()>end-14500){
          usedShare=true;
          if(!/验证码|验证中心|安全验证|captcha|verify/i.test(await p.title()+' '+p.url()))
            await p.goto('https://www.iesdouyin.com/share/user/'+t.uid+'/',{waitUntil:'commit',timeout:9000}).catch(()=>{});
        }
      }
      if(!list.size&&!retried&&tag&&t.type==='feed'&&Date.now()>end-15500){
        retried=true;
        const tab=p.locator('#semiTab'+tag+':visible').first();
        if(await tab.getAttribute('aria-selected',{timeout:1200}).catch(()=>null)==='false')
          await tab.click({timeout:2000}).catch(()=>{});
      }
      if(!list.size&&!retried&&t.type==='video'&&Date.now()>end-11000){
        retried=true;
        if(!/验证码|验证中心|安全验证|captcha|verify/i.test(await p.title()+' '+p.url()))
          await p.goto(t.url,{waitUntil:'commit',timeout:8000}).catch(()=>{});
      }
      if(list.size>=skip+limit||list.size&&t.type==='video')break;
      if(list.size&&Date.now()-changed>1300){
        if((!more&&(!visible||scroll>=1))||scroll++>=5)break;
        await p.mouse.move(720,660);
        await p.mouse.wheel(0,2200);
        changed=Date.now();
      }
    }
    if(!list.size)throw Error('Douyin chưa trả video công khai. Kiểm tra liên kết hoặc yêu cầu đăng nhập, xác minh trên trang nguồn.');
    return {rows:[...list.values()].slice(skip,skip+limit),more:list.size>skip+limit||more};
  }finally{await browser.close()}
}
async function download(a,quality,stage){
  const max=parseInt(quality)||Infinity;
  const size=x=>Math.min(x.width,x.height);
  const streams=(a.video.bit_rate||[]).filter(x=>x.format==='mp4').map(x=>x.play_addr).filter(Boolean);
  if(a.video.play_addr)streams.push(a.video.play_addr);
  streams.sort((x,y)=>Number(size(y)<=max)-Number(size(x)<=max)||(size(x)>max?1:-1)*(size(x)-size(y))||y.data_size-x.data_size);
  const file=path.join(stage,'result.mp4');
  let tries=0;
  for(const stream of streams)for(const link of stream.url_list||[]){
    const u=new URL(link);
    if(u.protocol!=='https:'||u.port||!/\.(zjcdn\.com|douyinvod\.com|douyincdn\.com|bytecdn\.cn|bytevcloud\.com)$/.test(u.hostname))continue;
    if(++tries>10)throw Error('Không tải được video Douyin. Vui lòng thử lại.');
    const response=await fetch(u,{redirect:'error',signal:AbortSignal.timeout(900000),headers:{Referer:home}}).catch(()=>null);
    if(!response?.ok)continue;
    const total=Number(response.headers.get('content-length')||stream.data_size);
    if(!total||!/(video|octet-stream)/.test(response.headers.get('content-type'))){await response.body.cancel();continue}
    const start=Date.now();
    let received=0,last=0;
    const fd=fs.openSync(file,'w');
    try{
      for await(const chunk of response.body){
        fs.writeFileSync(fd,chunk);
        received+=chunk.length;
        if(Date.now()-last>200||received===total){
          last=Date.now();
          console.log('SD_PROGRESS '+Math.min(99,100*received/total).toFixed(1)+'% '+(received/1048576*1000/Math.max(1,last-start)).toFixed(2)+'MiB/s');
        }
      }
    }catch(e){if(e.code)throw e;continue}finally{fs.closeSync(fd)}
    if(received!==total||stream.data_size&&received!==stream.data_size)continue;
    console.log('SD_DURATION '+(a.video.duration||a.duration)/1000);
    return;
  }
  throw Error('Douyin không cung cấp luồng MP4 công khai tương thích.');
}
async function run([action,text,arg,b,c]){
  const t=target(text);
  if(action==='download'){
    if(!['video','short'].includes(t.type))throw Error('Hãy chọn một video Douyin.');
    const {rows}=await scan(t,'',1,0);
    if(t.type!=='video'||!rows.length)throw Error('Liên kết chưa trỏ đến một video.');
    return download(rows[0],arg,b);
  }
  const limit=Math.min(+b,500),skip=+c;
  const {rows,more}=await scan(t,tags[+arg],limit,skip);
  console.log(JSON.stringify({series:rows.map(card),hasNext:more}));
}
run(process.argv.slice(2)).catch(e=>{console.error(e.message.split('\n')[0]);process.exitCode=1});

