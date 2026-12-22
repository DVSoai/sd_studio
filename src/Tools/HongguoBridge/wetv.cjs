// Public WeTV listings and playback-page metadata. Media is handled by yt-dlp.
const base = 'https://wetv.vip', play = base+'/en/play/';
const valid = s => /^[a-z0-9]{8,24}$/.test(s || '');
async function get(url) {
  const response = await fetch(url,{signal:AbortSignal.timeout(18000),headers:{'Accept-Language':'en-US,en'}});
  if (!response.ok) throw Error('WeTV HTTP '+response.status);
  return response.text();
}
function *objects(value) {
  if (!value || typeof value!=='object') return;
  yield value;
  for (const child of Object.values(value)) yield* objects(child);
}
function *metadata(html) {
  let data='';
  for (const m of html.matchAll(/self\.__next_f\.push\((\[1,.*?\])\)<\/script>/gs))
    data+=JSON.parse(m[1])[1];
  for (const line of data.split('\n')) {
    const raw=line.slice(line.indexOf(':')+1);
    if (!/^[\[{]/.test(raw)) continue;
    let o;
    try { o=JSON.parse(raw); } catch {continue;}
    yield* objects(o);
  }
}
function card(x) {
  return {id:x.id,title:x.title,address:play+x.id,story:x.description||x.subtitle||'',
    cover:x.imageUrl||x.pic||'',episodes:Math.max(0,...(x.videos||[]).map(v=>Number(v.manEpisode)||0))||x.videos?.length||0};
}
async function episodes(id,retry=true) {
  if (!valid(id)) throw Error('ID WeTV');
  const html=await get(play+id);
  const links=new Map(),seconds=new Map(),vip=new Set();
  let ids=[];
  for (const x of metadata(html)) {
    if (x.id===id && typeof x.video_ids_country==='string') {
      const list=x.video_ids_country.split(',').filter(valid);
      if(list.length>ids.length) ids=list;
    }
    if(valid(x.id) && x.isFree===false) vip.add(x.id);
    if(valid(x.id) && Number.isFinite(x.duration) && x.duration>0) seconds.set(x.id,x.duration);
    if(x.embedUrl && x.duration){
      const vid=new URL(x.embedUrl,base).searchParams.get('vid');
      const m=/PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/.exec(x.duration);
      if(m) seconds.set(vid,(+m[1]||0)*3600+(+m[2]||0)*60+(+m[3]||0));
    }
  }
  for(const m of html.matchAll(/<a\s[^>]*>/gi)) {
    const vid=m[0].match(new RegExp('/play/'+id+'/([a-z0-9]{8,24})'))?.[1];
    const label=m[0].match(/\btitle="([^"]+)"/)?.[1]||'';
    if(vid && (/^\d+$|^EP\s*\d+/i.test(label)||/-EP\d+/i.test(m[0])))links.set(vid,label);
  }
  if(!ids.length) ids=[...links.keys()];
  if(!ids.length && retry) {
    await new Promise(resolve=>setTimeout(resolve,600));
    return episodes(id,false);
  }
  if(!ids.length) throw Error('WeTV chưa trả danh sách tập.');
  return [...new Set(ids)].map((vid,i)=>({number:i+1,address:play+id+'/'+vid,
    title:/^EP/i.test(links.get(vid))?links.get(vid):'',vip:vip.has(vid),durationSeconds:seconds.get(vid)||0}));
}
async function browse(category,page,topic,query) {
  const topics=[{slug:'',label:'Tất cả chủ đề'}];
  if(query){
    const html=await get(base+'/en/search/'+encodeURIComponent(query)+'?cur='+page);
    const cards=new Map();
    for(const x of metadata(html)) if(valid(x.id)&&x.title&&x.pic&&Array.isArray(x.videos))
      cards.set(x.id,card(x));
    return {topics,series:[...cards.values()],hasNext:html.includes('?cur='+(+page+1)+'"')};
  }
  const genre='main_genre_id,sub_genre_id';
  async function listing(channel,offset,size,value) {
    const params=new URLSearchParams({pageCtx:'from='+offset+'&size='+size});
    if(channel) params.set('first_category',channel);
    if(value) params.set(genre,value);
    return JSON.parse(await get(base+'/api/explorar?'+params));
  }
  const common={'Period costumes':'Cổ trang',Fantasy:'Kỳ ảo',Action:'Hành động',Modern:'Hiện đại',Idol:'Thần tượng',Horror:'Kinh dị'};
  const tv={'Feature film':'Phim truyện',Romance:'Lãng mạn',Comedy:'Phim hài',Suspense:'Hồi hộp'};
  const film={'Feature film':'Chính kịch',Romance:'Tình cảm',Comedy:'Hài',Suspense:'Giật gân'};
  const channel=[0,2,1,3][category];
  const channels=channel?[channel]:[2,1,3];
  const sources=await Promise.all(channels.map(c=>listing(c,0,1)));
  const groups=new Map();
  sources.forEach((data,i)=>{
    const c=channels[i];
    for(const option of data.filters.find(f=>f.key===genre)?.options||[]){
      if(!option.value||option.value==='0')continue;
      const label=common[option.name]||(c===2?tv:film)[option.name]||option.name;
      if(!groups.has(label))groups.set(label,[]);
      groups.get(label).push({c,value:option.value});
    }
  });
  const routes=new Map();
  for(const [label,entries] of groups){
    const slug=entries[0].c+','+entries[0].value;
    routes.set(slug,entries);
    topics.push({label,slug});
  }
  const entries=topic?routes.get(topic):[{c:channel}];
  if(!entries)throw Error('Chủ đề WeTV không còn khả dụng.');
  const count=16/entries.length;
  const pages=await Promise.all(entries.map(({c,value})=>listing(c,(page-1)*count,count,value)));
  const items=new Map();
  for(let i=0;i<count;i++)for(const data of pages){
    const x=data.items[i];
    if(x&&valid(x.id)&&x.title)items.set(x.id,card(x));
  }
  return {topics,series:[...items.values()],hasNext:pages.some(d=>d.hasNextPage)};
}
const [action,...args]=process.argv.slice(2);
(action==='episodes'?episodes(...args):browse(...args)).then(result=>console.log(JSON.stringify(result)))
.catch(e=>{console.error(e.message);process.exitCode=1;});
