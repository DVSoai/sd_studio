// Public Vietnamese DramaBox catalog. Resolve media again at download time.
const base='https://www.dramaboxdb.com', vi=base+'/vi';
const headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36','Accept-Language':'vi-VN,vi;q=0.9,en;q=0.7',Referer:base+'/'};
async function load(path){
  const res=await fetch(base+path,{headers,signal:AbortSignal.timeout(14000)});
  if(!res.ok) throw Error('DramaBox HTTP '+res.status+(res.status===404?' · Phim đã chuyển hoặc gỡ.':''));
  const raw=(await res.text()).match(/id="__NEXT_DATA__"[^>]*>(.*?)<\/script>/s);
  if(!raw) throw Error('Không đọc được trang DramaBox.');
  return JSON.parse(raw[1]).props.pageProps;
}
function books(obj,out=new Map()){
  if(obj && typeof obj==='object'){
    if(obj.bookName && /^\d+$/.test(obj.bookId)){
      const id=String(obj.bookId);
      if(!out.has(id)) out.set(id,{id,blocked:!!obj.vnBlocked,title:obj.bookName.trim(),story:obj.introduction||'',episodes:+obj.chapterCount||+obj.totalChapterNum||0,
        cover:(obj.cover||obj.coverWap||'').replace(/^http:/,'https:'),address:vi+'/movie/'+id+'/watch'});
    } else for(const child of Object.values(obj)) books(child,out);
  }
  return [...out.values()];
}
const genres=()=>load('/vi/genres');
async function browse(kind,page,topic,q){
  const start=(page-1)*16;
  let data=[],more=false;
  const filters=await genres().catch(()=>({types:[],pages:2}));
  const topics=(filters.types||[]).filter(t=>+t.id>0).map(t=>({slug:String(t.id),label:t.name}));
  const link=q.match(/^https?:\/\/(?:(?:www|m)\.)?dramaboxdb\.com\/(?:[a-z]{2}\/)?(?:movie|ep)\/(\d+)(?:[_/?#]|$)/);
  if(link||/^\d{6,20}$/.test(q)){
    const film=await load('/vi/movie/'+(link?link[1]:q)+'/watch');
    data=books(film.bookInfo);
  } else if(q){
    const path='/search?searchValue='+encodeURIComponent(q);
    let result=await load('/vi'+path);
    data=books(result);
    if(!data.length) data=books(await load(path));
    more=data.length>start+16;
    data=data.slice(start,start+16);
  } else if(kind===4){
    const first=(page-1)*3+1;
    const lists=await Promise.all([first,first+1,first+2].map(i=>load('/vi/genres/'+(topic||0)+'/'+i)));
    data=books(lists.map(x=>x.bookList)).filter(x=>/lồng tiếng|long tieng/i.test(x.title)).slice(0,16);
    more=first+2<+lists[0].pages;
  } else if(!topic && (kind || page===1)){
    const home=await load('/vi');
    const section=(home.smallData||[]).find(x=>+x.id===1271+kind);
    data=books(kind ? (kind===1?[home.bigList,section?.items]:section?.items) : home);
    more=kind ? data.length>start+16 : filters.pages>1;
    data=data.slice(start,start+16);
  } else {
    // Source pages are smaller than a Qt grid. Continue at the first unseen book.
    const perPage=filters.bookList?.length||12;
    const offset=topic?start:(page-2)*16+perPage;
    const first=1+Math.floor(offset/perPage);
    const skip=offset%perPage;
    const get=n=>load('/vi/genres/'+(topic||0)+'/'+n);
    const result=await get(first);
    const lists=[result.bookList];
    let last=first;
    while(last<+result.pages && books(lists).length<skip+16 && last<first+2){
      lists.push((await get(++last)).bookList);
    }
    const all=books(lists);
    data=all.slice(skip,skip+16);
    more=last<+result.pages || all.length>skip+16;
  }
  return {series:data,hasNext:more,topics};
}
async function main([action,a,b,c,d]){
  if(action==='browse') return browse(+a,+b,c,d||'');
  if(!/^\d{1,20}$/.test(a)) throw Error('Mã phim không hợp lệ.');
  const film=await load('/vi/movie/'+a+'/watch');
  if(action==='cover')return books(film.bookInfo)[0]||{};
  const blocked=!!film.bookInfo?.vnBlocked;
  const rows=film.chapterList||film.bookInfo?.chapterList;
  if(!rows?.length) throw Error('DramaBox chưa trả danh sách tập.');
  const locked=x=>!x.unlock||!(x.mp4||x.m3u8Url);
  if(action==='episodes') return rows.map((x,i)=>{
    const number=Number(x.index??i)+1;
    return {number,address:vi+'/ep/'+a+'_watch/'+x.id+'_Episode-'+number,title:'Tập '+number+' · '+film.bookInfo.bookName,
      durationSeconds:Number(x.duration||0)/1000,vip:!x.unlock,blocked:blocked&&locked(x),noStream:!!x.unlock&&locked(x)};
  });
  if(action!=='media') throw Error('Yêu cầu không hợp lệ.');
  const x=rows.find(x=>String(x.id)===b);
  if(!x)throw Error('Không tìm thấy tập trên DramaBox.');
  if(locked(x))return {vip:!x.unlock,blocked,noStream:!!x.unlock};
  const url=new URL(x.mp4||x.m3u8Url);
  if(url.protocol!=='https:'||url.port||url.username||url.password||!url.hostname.endsWith('.dramaboxdb.com'))throw Error('Địa chỉ video không hợp lệ.');
  return {url:url.href,duration:Number(x.duration||0)/1000};
}
main(process.argv.slice(2)).then(x=>console.log(JSON.stringify(x))).catch(e=>{console.error(e.message);process.exitCode=1});

