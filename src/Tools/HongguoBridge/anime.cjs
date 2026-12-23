// HiAnime public listings and episode picker.
const base='https://hianime.fm';
const valid=/^[\w-]+-\d+$/;
const text=s=>String(s||'').replace(/<[^>]*>/g,'').replace(/&amp;/g,'&').replace(/&#039;|&apos;/g,"'").replace(/&quot;/g,'"').trim();
const attr=(tag,k)=>text(tag?.match(new RegExp('\\s'+k+'=["\\x27]([^"\\x27]*)'))?.[1]);
async function read(path){
  const res=await fetch(base+path,{signal:AbortSignal.timeout(12000),headers:{Referer:base+'/'}});
  if(!res.ok)throw Error('Anime HTTP '+res.status);
  return path.startsWith('/api/')?(await res.json()).html:res.text();
}
async function batch(query,page){
  const html=await read(query?'/search?keyword='+encodeURIComponent(query)+'&page='+page:'/recently-updated?page='+page);
  const cards=[];
  for(const block of html.split('id="main-sidebar"')[0].split(/<div\s+class="flw-item\b/).slice(1)){
    const tag=block.match(/<h3[^>]+class="film-name"[^>]*>\s*(<a[^>]*>)(.*?)<\/a>/s);
    if(!tag)continue;
    const id=attr(tag[1],'href').split('/').pop();
    if(!valid.test(id))continue;
    const img=block.match(/<img\b[^>]*>/)?.[0];
    const cover=attr(img,'data-src')||attr(img,'src');
    const episodes=Number(text(block.match(/tick-(?:sub|eps)"[^>]*>(.*?)<\/div>/s)?.[1]))||0;
    cards.push({id,title:attr(tag[1],'title')||text(tag[2]),address:base+'/'+id,cover,episodes});
  }
  return cards;
}
async function run([action,arg,p,topic,q]){
  if(action==='browse'){
    const input=(q||'').trim();
    const ref=input.match(/^https:\/\/hianime\.(?:fm|at)\/(?:watch\/)?([\w-]+-\d+)/);
    if(ref){
      const html=await read('/'+ref[1]);
      const meta=k=>attr(html.match(new RegExp('<meta[^>]+property="og:'+k+'"[^>]*>'))?.[0],'content');
      return {series:[{id:ref[1],title:meta('title')||ref[1],cover:meta('image'),address:base+'/'+ref[1]}],topics:[],hasNext:false};
    }
    const start=(+p-1)*16;
    const first=Math.floor(start/24)+1;
    const offset=start%24;
    let cards=await batch(input,first);
    if(cards.length>=24 && cards.length<=offset+16)cards.push(...await batch(input,first+1));
    return {series:cards.slice(offset,offset+16),hasNext:cards.length>offset+16,topics:[]};
  }
  if(action==='episodes'){
    if(!valid.test(arg))throw Error('Mã anime không hợp lệ.');
    const html=await read('/api/theme/episode/list/'+arg.split('-').pop());
    const eps=[];
    for(const [tag] of html.matchAll(/<a\b[^>]*>/g)){
      const id=attr(tag,'data-id'),num=attr(tag,'data-number');
      if(!/^\d+$/.test(id)||!/^\d+(\.\d+)?$/.test(num))continue;
      eps.push({number:eps.length+1,title:attr(tag,'title')||'Tập '+num,
        address:base+'/watch/'+arg+'?ep='+id+'&number='+num+'&mode='+(p==='dub'?'dub':'sub')});
    }
    if(!eps.length)throw Error('Nguồn Anime chưa trả danh sách tập.');
    return eps;
  }
  if(action==='player'&&/^\d+$/.test(arg)&&['sub','dub'].includes(p)){
    const html=await read('/api/theme/episode/servers?episodeId='+arg);
    for(const [tag] of html.matchAll(/<div\b[^>]*server-item[^>]*>/g)){
      if(attr(tag,'data-type')!==p||attr(tag,'data-server-name')!=='ZokoAnime')continue;
      const url=new URL(Buffer.from(attr(tag,'data-hash'),'base64').toString());
      if(url.origin==='https://zokoanime.video'){
        const playlist=require(require('node:path').resolve(__dirname,require('node:fs').existsSync(__dirname+'/Anime/public-playlist.cjs')?'Anime/public-playlist.cjs':'../../../tools/Anime/public-playlist.cjs'));
        return {url:await playlist(url.href)};
      }
    }
    return {url:''};
  }
  throw Error('Yêu cầu Anime không hợp lệ.');
}
run(process.argv.slice(2)).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e.message);process.exitCode=1});
