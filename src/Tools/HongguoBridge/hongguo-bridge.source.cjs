// Source resolution and playback code bundled from jackotom/hongguo-drama 10.2.9.
// This bridge and bundled upstream code are GPL-3.0-only; see THIRD_PARTY_LICENSES.txt.
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { pipeline } = require('node:stream/promises');
const axios = require('./hongguo-drama/node_modules/axios');
const { fetchAppRacePlayUrl } = require('./hongguo-drama/src/native/app-race-source.js');
const { fetchAppEpisodeList } = require('./hongguo-drama/src/native/app-source.js');
const { webMediaRequestOptions } = require('./hongguo-drama/src/native/web-media-guard.js');
const hongguo = require('./hongguo-drama/src/native/hongguo.js');

const id = process.argv[2];
const destination = process.argv[3];
const expected = Number(process.argv[4]);
const target = Number(process.argv[5]);
const bestAvailable = target === 0;
const ffmpeg = process.env.RINACHI_FFMPEG || (fs.existsSync(path.join(__dirname,'ffmpeg.exe'))?path.join(__dirname,'ffmpeg.exe'):'ffmpeg');
const ffprobe = process.env.RINACHI_FFPROBE || (fs.existsSync(path.join(__dirname,'ffprobe.exe'))?path.join(__dirname,'ffprobe.exe'):'ffprobe');
const fail = (code, message) => { process.stdout.write(JSON.stringify({ok:false,code,message})+'\n'); process.exitCode=1; };
function probe(file) {
  const p=spawnSync(ffprobe,['-v','error','-show_entries','format=duration,size:stream=codec_name,width,height','-of','json',file],{windowsHide:true,encoding:'utf8'});
  if(p.status!==0)throw Error('Không đo được tệp đã tải.');
  const d=JSON.parse(p.stdout); const v=d.streams.find(s=>s.width>0);
  return {duration:Number(d.format.duration),size:Number(d.format.size),width:v?.width,height:v?.height,codec:v?.codec_name};
}
async function download(item, raw) {
  const network=webMediaRequestOptions(item.url);
  const res=await axios({method:'GET',url:item.url,responseType:'stream',timeout:90000,...network,
    headers:{'User-Agent':item.userAgent||hongguo.UA,'Accept-Encoding':'identity',...(item.referer?{Referer:item.referer}:{})}});
  if(![200,206].includes(res.status))throw Error(`HTTP ${res.status}`);
  const totalBytes = Number(res.headers["content-length"]);
  let receivedBytes = 0, lastReport = 0;
  const startedAt = Date.now();
  res.data.on("data", chunk => {
    receivedBytes += chunk.length;
    const now = Date.now();
    if (now-lastReport < 160 && receivedBytes !== totalBytes) return;
    lastReport = now;
    const pct = totalBytes > 0 ? Math.min(99, Math.floor(100*receivedBytes/totalBytes)) : 0;
    const rate = Math.round(receivedBytes*1000/Math.max(1,now-startedAt));
    console.log("SD_PROGRESS",pct,receivedBytes,rate);
  });
  await pipeline(res.data,fs.createWriteStream(raw));
}
function render(item, raw, out) {
  const videoArgs=!bestAvailable && item.height>target ? ['-vf',`scale=-2:${target}`,'-c:v','libx265','-preset','fast','-crf','26','-c:a','copy'] : ['-c','copy'];
  const args=['-y','-hide_banner','-loglevel','error',...(item.contentKey?['-decryption_key',item.contentKey]:[]),'-i',raw,
    '-map','0:v:0','-map','0:a?',...videoArgs,'-movflags','+faststart',out];
  const p=spawnSync(ffmpeg,args,{windowsHide:true,stdio:'ignore'});
  if(p.status!==0)throw Error(`Không xử lý được video (FFmpeg ${p.status}).`);
}
(async()=>{
  if(id==='list'){
    const seriesId=process.argv[3],out=process.argv[4];
    if(!/^\d{8,24}$/.test(seriesId)||!out)throw Error('Mã phim không hợp lệ.');
    const list=await fetchAppEpisodeList(seriesId,{signal:AbortSignal.timeout(60000)});
    fs.writeFileSync(out,JSON.stringify({title:list.series_title,total:list.total,
      episodes:list.episodes.map(e=>({index:e.vid_index,id:e.vid,title:e.title,locked:e.locked,duration:Number(e.duration)||0}))}));
    process.stdout.write(JSON.stringify({ok:true,total:list.total})+'\n');
    return;
  }
  if(!/^\d{19}$/.test(id)||!destination||!Number.isFinite(expected)||!bestAvailable && (!Number.isInteger(target)||target<360||target>2160))
    throw Error('Tham số tải không hợp lệ.');
  const parent=path.dirname(destination); fs.mkdirSync(parent,{recursive:true});
  const info=await fetchAppRacePlayUrl(id,{quality:bestAvailable ? "auto" : `${target}p`,allowLowerQuality:false,signal:AbortSignal.timeout(60000)});
  const variants = [info, ...(info.variants || [])].filter(v =>
    v.url && v.height > 0 && v.width > 0 &&
    (bestAvailable || (v.codec === "hevc" && v.height >= target && v.width >= target)));
  variants.sort((a,b) => bestAvailable
    ? b.width*b.height - a.width*a.height || (Number(b.bitrate)||0) - (Number(a.bitrate)||0)
    : a.height - b.height);
  const picks=[]; for(const v of variants)if(!picks.some(x=>x.url===v.url))picks.push(v);
  if(!picks.length)throw Error('Không có nguồn HEVC ở chất lượng yêu cầu.');
  let lastError;
  let shortHeight=0;
  for(const item of picks){
    if(!bestAvailable && item.height===shortHeight)continue;
    const raw=destination+'.partial.enc'; const output=destination+'.partial.mp4';
    try{
      await download(item,raw); render(item,raw,output);
      const meta=probe(output);
      if((!bestAvailable && meta.height!==target) || !meta.width || !meta.height||meta.duration<10||(expected>0&&Math.abs(meta.duration-expected)>1.5)){shortHeight=item.height;throw Error(`Thời lượng hoặc độ phân giải không khớp: ${meta.duration.toFixed(3)} giây.`);}
      fs.renameSync(output,destination);
      process.stdout.write(JSON.stringify({ok:true,duration:meta.duration,width:meta.width,height:meta.height,codec:meta.codec,size:meta.size,sourceHeight:item.height})+'\n');
      return;
    }catch(e){lastError=e;}
    finally{try{fs.unlinkSync(raw)}catch{} try{fs.unlinkSync(output)}catch{}}
  }
  throw lastError||Error('Không tải được nguồn phù hợp.');
})().catch(e=>fail(e.code||'DOWNLOAD_FAILED',String(e.message).slice(0,180)));
