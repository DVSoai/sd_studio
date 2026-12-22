// SD Studio search adapter for hongguo-downloader 10.0.6 (GPL-3.0-only).
// Build with esbuild --bundle --platform=node --target=node20 and the upstream
// hongguo-drama source directory next to this file.
const {searchApp} = require('./hongguo-drama/src/native/hongguo-app-search.js');
const fs = require('node:fs');
const path = require('node:path');
const key = s => s.normalize('NFKC').toLowerCase().trim();
async function search(query, page, file) {
  const term = key(query);
  if (!/[\p{L}\p{N}]/u.test(term)) return {rows:[],more:false};
  const cache = path.join(path.dirname(file),'hongguo-search-cache.json');
  let state = {version:2,query, rows:[], page:0, cursor:null, more:true, time:Date.now()};
  try {
    const saved = JSON.parse(fs.readFileSync(cache,'utf8'));
    if (saved.version===2 && saved.query===query && Date.now()-saved.time<300000 && Array.isArray(saved.rows))
      state=saved;
  } catch {}
  const seen = new Set(state.rows.map(r=>r.id));
  const end = page*16;
  const deadline = Date.now()+45000;
  while (state.more && state.rows.length<=end && state.page<50) {
    const r = await searchApp(query,{page:state.page+1, cursor:state.cursor, deadline});
    const before=state.rows.length;
    for(const item of r.results) {
      if(!key(item.series_title).includes(term) || seen.has(item.series_id)) continue;
      seen.add(item.series_id);
      state.rows.push({id:item.series_id,title:item.series_title,cover:item.cover,count:item.episode_count||0});
    }
    state.page++;
    // Stop at a page with no new title matches instead of pulling distant suggestions.
    state.more=!!(r.hasMore && r.cursor && state.rows.length>before && state.page<50);
    state.cursor=r.cursor;
  }
  const temp=cache+'.'+process.pid;
  try {
    fs.writeFileSync(temp,JSON.stringify(state));
    fs.renameSync(temp,cache);
  } catch {fs.rmSync(temp,{force:true});}
  return {rows:state.rows.slice(end-16,end),more:state.rows.length>end};
}
const [input,number,output] = process.argv.slice(2);
search(Buffer.from(input,'base64').toString('utf8'),Number(number),output)
  .then(data=>fs.writeFileSync(output,JSON.stringify(data)))
  .catch(err=>{console.error(err.code || 'SEARCH_FAILED');process.exitCode=1;});

