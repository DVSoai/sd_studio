// Public iQIYI catalog. Keep opaque string IDs rather than large numeric Qipu IDs.
const base='https://www.iq.com/', apiRoot='https://pcw-api.iq.com/api/';
const channels=[2,1,4],deviceId=require('node:crypto').randomUUID().replaceAll('-','');
const labels={Youth:'Thanh xuân',Mystery:'Bí ẩn',Costume:'Cổ trang',Urban:'Đô thị',Romance:'Tình cảm',
 'Sweet Love':'Tình yêu ngọt ngào',Marriage:'Hôn nhân',Drama:'Chính kịch',Comedy:'Hài',Family:'Gia đình',
 Friendship:'Tình bạn',Fantasy:'Kỳ ảo',Crime:'Tội phạm',War:'Chiến tranh','Novel Adaptation':'Chuyển thể tiểu thuyết',
 Contemporary:'Đương đại',Ancient:'Cổ đại',Horror:'Kinh dị',Action:'Hành động',
 'Sci-fi':'Khoa học viễn tưởng',Thriller:'Giật gân',Revenge:'Báo thù',Reality:'Thực tế',Wuxia:'Kiếm hiệp',
 Adventure:'Phiêu lưu',Animation:'Hoạt hình','Police & Criminal':'Cảnh sát và tội phạm',Gangster:'Xã hội đen',
 'Martial Arts':'Võ thuật','Vitality-themed':'Nhiệt huyết',Inspiring:'Truyền cảm hứng',
 'Comics Adaptation':'Chuyển thể truyện tranh',School:'Học đường'};
const valid=id=>/^[a-z0-9]{6,24}$/.test(id||'');
async function get(url){
 const r=await fetch(url,{headers:{'User-Agent':'Mozilla/5.0',Origin:'https://www.iq.com',Referer:base},signal:AbortSignal.timeout(14000)});
 if(!r.ok)throw Error('iQIYI HTTP '+r.status);
 return r.text();
}
async function state(path){
 const html=await get(base+path);
 const match=html.match(/<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)<\/script>/s);
 if(!match)throw Error('Không đọc được trang iQIYI.');
 return JSON.parse(match[1]).props.initialState;
}
async function api(path,args){
 const params=new URLSearchParams({platformId:3,modeCode:'vn',langCode:'en_us',deviceId,pspUid:'',pspStatus:-1,...args});
 const d=JSON.parse(await get(apiRoot+path+'?'+params));
 if(String(d.code)!=='0'||!Array.isArray(d.data?.epg))throw Error('iQIYI chưa trả danh sách hợp lệ.');
 return d.data;
}
const clean=s=>String(s||'').replace(/<[^>]*>/g,'').replaceAll('&amp;','&').trim();
function cards(items){
 const mapped=new Map();
 for(const x of items){
  const id=x.qipuIdStr,title=clean(x.name);
  if(!valid(id)||!title||!channels.includes(+x.chnId))continue;
  const cover=String(x.albumPic||x.imgDTO?.img||x.albumWebpPic||'').replace(/^http:/,'https:');
  mapped.set(id,{id,title,address:base+'album/'+id,cover,story:clean(x.desc).slice(0,1200),episodes:Number(x.total||x.order)||0});
 }
 return [...mapped.values()];
}
async function browse(category,page,topic,query){
 const topics=[{slug:'',label:'Tất cả chủ đề'}];
 if(query){
  const d=await api('search2',{key:query,pn:page,ps:16,intentPn:1,intentPs:50,chnId:0,dataType:'1;should,2;should',isVip:false});
  return {topics,series:cards(d.epg),hasNext:+d.total>page*16&&d.epg.length>=16};
 }
 const ids=+category?[channels[category-1]]:channels;
 const filters=(await state('film-library?chnid='+ids[0])).filmLibrary.labelfilter;
 const groups=new Map();
 for(const id of ids){
  const group=filters.find(x=>+x.id===id)?.children.find(f=>f.classify==='Category');
  for(const option of group?.labelArr||[]){
   if(!option.type)continue;
   const name=labels[option.labelName]||option.labelName;
   if(!groups.has(name))groups.set(name,[]);
   groups.get(name).push({id,tag:option.type});
  }
 }
 for(const label of groups.keys())topics.push({slug:label,label});
 const routes=topic?groups.get(topic):[{id:ids[(page-1)%ids.length]}];
 if(!routes)throw Error('Chủ đề iQIYI không còn khả dụng.');
 const route=routes[(page-1)%routes.length],pn=1+Math.floor((page-1)/(topic?routes.length:ids.length));
 const d=await api('albumList',{chnId:route.id,pn,ps:16,tagValues:route.tag?route.tag+',s11':'s11'});
 return {topics,series:cards(d.epg),hasNext:pn*16<+d.total||page%(topic?routes.length:ids.length)!==0};
}
async function episodes(id){
 if(!valid(id))throw Error('ID iQIYI không hợp lệ.');
 const album=(await state('album/'+id)).album.videoAlbumInfo;
 const result=new Map();
 function add(x){
  if(!valid(x.qipuIdStr))return;
  result.set(x.qipuIdStr,{number:+x.order||result.size+1,title:clean(x.name),durationSeconds:+x.len||+x.duration||0,
    address:base+'play/'+x.qipuIdStr+'?r_series='+id});
 }
 if(album.videoType==='singleVideo')add({...album,qipuIdStr:id,order:1});
 else {
  if(!/^\d+$/.test(album.albumId))throw Error('Không tìm thấy bộ phim iQIYI.');
  const spans=album.totalPageRange||[];
  async function read(span){
   return (await api('episodeListSource/'+album.albumId,{startOrder:span.from,endOrder:span.to})).epg;
  }
  for(let i=0;i<spans.length;i+=4)
   for(const rows of await Promise.all(spans.slice(i,i+4).map(read)))rows.forEach(add);
 }
 if(!result.size)throw Error('iQIYI chưa trả danh sách tập.');
 return [...result.values()];
}
const [action,...args]=process.argv.slice(2);
(action==='episodes'?episodes(...args):browse(...args)).then(data=>console.log(JSON.stringify(data)))
.catch(e=>{console.error(e.message);process.exitCode=1;});
