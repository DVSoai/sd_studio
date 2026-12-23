// TVmaze show identifiers are stable. Resolve the public player only at download time.
const site='https://www.tvmaze.com/shows/';
const valid=id=>/^[1-9]\d{0,8}$/.test(id);
async function api(path,optional=false){
  const res=await fetch('https://api.tvmaze.com/'+path,{signal:AbortSignal.timeout(12000)});
  if(optional&&res.status===404)return [];
  if(!res.ok)throw Error('TVmaze HTTP '+res.status);
  return res.json();
}
async function episodes(id){
  const rows=await api('shows/'+id+'/episodes');
  return rows.filter(e=>e.season>0&&e.number>0).map((e,i)=>({
    number:i+1,season:e.season,episode:e.number,title:e.name||'Tập '+e.number,
    durationSeconds:(e.runtime||0)*60,address:site+id+'?season='+e.season+'&episode='+e.number
  }));
}
async function catalog(q,page){
  const start=(page-1)*16;
  const ref=q.match(/^https:\/\/(?:www\.)?tvmaze\.com\/shows\/([1-9]\d{0,8})(?:[/?#]|$)/i);
  let shows;
  if(ref)shows=[await api('shows/'+ref[1])];
  else if(q)shows=(await api('search/shows?q='+encodeURIComponent(q))).map(row=>row.show);
  else{
    shows=[];
    // The TVmaze index has gaps. Count actual cards before slicing across batches.
    for(let n=0;shows.length<=start+16;n++){
      const batch=await api('shows?page='+n,true);
      if(!batch.length)break;
      shows.push(...batch);
    }
  }
  const cards=shows.slice(start,start+16);
  const series=[];
  for(let i=0;i<cards.length;i+=5){
    series.push(...await Promise.all(cards.slice(i,i+5).map(async s=>{
      let count=0;
      try{count=(await episodes(s.id)).length}catch{}
      return {id:String(s.id),address:site+s.id,title:s.name,cover:s.image?.medium||'',
        story:(s.summary||'').replace(/<[^>]+>/g,' ').replace(/&amp;/g,'&').replace(/\s+/g,' ').trim(),episodes:count};
    })));
  }
  return {series,hasNext:shows.length>start+16,topics:[]};
}
async function run([action,id,p,ep,q,stage]){
  if(action==='browse')return catalog(q||'',Number(p));
  if(!valid(id))throw Error('Mã phim không hợp lệ.');
  if(action==='episodes')return episodes(id);
  if(action!=='download'||!stage||!valid(p)||!valid(ep))throw Error('Tập phim không hợp lệ.');
  const imdb=(await api('shows/'+id)).externals?.imdb;
  if(!/^tt\d+$/.test(imdb))throw Error('Nguồn chưa có mã IMDb để tìm luồng phát cho phim này.');
  const routes=process.env.SD_TV_TEST_ROUTE==='supervideo'?['supervideo']:['dropload','supervideo'];
  for(const route of routes){
    try{return await transfer(imdb,p,ep,q,stage,route)}
    catch(error){
      if(route===routes.at(-1)||error.message!=='Các tuyến phim chưa trả luồng tải cho tập này. Hãy thử lại sau.')throw error;
    }
  }
}
async function transfer(imdb,p,ep,q,stage,route){
  const alternate=route==='supervideo';
  const {chromium}=require(require('node:fs').existsSync(__dirname+'/Anime/node_modules/playwright-core')?'./Anime/node_modules/playwright-core':'../../../tools/Anime/node_modules/playwright-core');
  const browser=await chromium.launch({channel:'msedge',chromiumSandbox:true,timeout:10000});
  let failure='Các tuyến phim chưa trả luồng tải cho tập này. Hãy thử lại sau.';
  try{
    const page=await browser.newPage({serviceWorkers:'block',acceptDownloads:false});
    const allowed=u=>u.protocol==='https:'&&!u.port&&!u.username&&!u.password;
    const cdn=u=>allowed(u)&&(alternate?/^[a-z0-9-]+\.supercdn\.ws$/:/^[a-z0-9-]+\.dropcdn\.io$/).test(u.hostname);
    await page.context().route('**/*',route=>{
      const u=new URL(route.request().url());
      return cdn(u)||allowed(u)&&['devideosrc.co','dr0pstream.com','superplayer.ws'].includes(u.hostname)?route.continue():route.abort();
    });
    const [response]=await Promise.all([
      page.waitForResponse(r=>{const u=new URL(r.url());return r.ok()&&cdn(u)&&u.pathname.endsWith('.m3u8')},{timeout:24000}),
      (async()=>{
        await page.goto('https://devideosrc.co/custom/serial/'+imdb+'/'+p+'/'+ep,{waitUntil:'domcontentloaded',timeout:20000});
        if(alternate){
          await page.locator('.source-toggle').click({timeout:10000});
          await page.locator('button[title="supervideo.tv"]').click({timeout:5000});
        }
      })()
    ]);
        // Read the unencrypted VOD through the same guest player. No cookies or saved media URLs.
    const frame=response.frame();
    const lines=(await response.text()).split(/\r?\n/);
    const variants=[];
    for(const [i,line] of lines.entries()){
      if(!line.startsWith('#EXT-X-STREAM-INF:'))continue;
      const height=Number(line.match(/RESOLUTION=\d+x(\d+)/)?.[1]||0);
      variants.push({height,url:new URL(lines[i+1],response.url())});
    }
    variants.sort((a,b)=>b.height-a.height);
    // Some public players return the media playlist directly. Otherwise try
    // alternate renditions when a manifest is missing or incomplete.
    const cap=Number(q)||Infinity;
    const candidates=variants.filter(v=>v.height<=cap);
    if(!candidates.length&&variants.length)candidates.push(variants.at(-1));
    if(!variants.length)candidates.push({url:new URL(response.url()),direct:true});
    let chunks,seconds;
    for(const candidate of candidates){
      if(!cdn(candidate.url))continue;
      try{
        const playlist=candidate.direct?lines.join('\n'):await frame.evaluate(async url=>{
          const r=await fetch(url,{credentials:'omit',signal:AbortSignal.timeout(15000)});
          if(!r.ok)throw Error();
          return r.text();
        },candidate.url.href);
        if(!playlist.startsWith('#EXTM3U')||!playlist.includes('#EXT-X-ENDLIST')||/#EXT-X-(KEY|MAP|BYTERANGE)/.test(playlist))continue;
        const urls=playlist.split(/\r?\n/).filter(x=>x&&!x.startsWith('#')).map(x=>new URL(x,candidate.url));
        if(!urls.length||!urls.every(cdn)||urls.length!==(playlist.match(/#EXTINF:/g)||[]).length)continue;
        seconds=[...playlist.matchAll(/#EXTINF:([\d.]+)/g)].reduce((total,m)=>total+Number(m[1]),0);
        if(!Number.isFinite(seconds)||seconds<=0)continue;
        chunks=urls;
        break;
      }catch{continue}
    }
    if(!chunks)throw Error();
    failure='Không tải đủ các đoạn video. Hãy thử lại tập này.';
    const fs=require('node:fs'),path=require('node:path');
    const file=path.join(stage,'stream.ts');
    let received=0;
    const start=Date.now();
    async function readChunk(u){
      for(let attempt=0;attempt<3;attempt++){
        try{
          const data=await frame.evaluate(async url=>{
            const r=await fetch(url,{credentials:'omit',signal:AbortSignal.timeout(25000)});
            if(!r.ok)throw Error();
            const blob=await r.blob();
            if(!blob.size||blob.size>64000000)throw Error();
            return new Promise((resolve,reject)=>{
              const reader=new FileReader();
              reader.onload=()=>resolve(reader.result.split(',')[1]);
              reader.onerror=reject;
              reader.readAsDataURL(blob);
            });
          },u.href);
          return Buffer.from(data,'base64');
        }catch{if(attempt===2)throw Error()}
      }
    }
    for(let i=0;i<chunks.length;i+=3){
      const part=await Promise.all(chunks.slice(i,i+3).map(readChunk));
      for(const buf of part){fs.appendFileSync(file,buf);received+=buf.length}
      const progress=Math.min(99,(i+part.length)*100/chunks.length);
      console.log('SD_PROGRESS '+progress.toFixed(1)+'% '+(received/1048576*1000/(Date.now()-start)).toFixed(2)+'MiB/s');
    }
    failure='Không thể ghép các đoạn thành tệp MP4 hoàn chỉnh.';
    const ff=require('node:child_process').spawnSync(path.join(__dirname,'ffmpeg.exe'),
      ['-v','error','-xerror','-nostdin','-f','mpegts','-i',file,'-map','0:v:0','-map','0:a:0','-c','copy',path.join(stage,'result.mp4')],{windowsHide:true,timeout:60000});
    if(ff.status!==0)throw Error();
    console.log('SD_DURATION '+seconds.toFixed(3));
    return {ok:true};
  }catch{throw Error(failure)}
  finally{await browser.close()}
}
run(process.argv.slice(2)).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e.message);process.exitCode=1});

