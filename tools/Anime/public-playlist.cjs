// Read the public playlist exposed by the embedded player, using an empty guest profile.
const {chromium}=require('playwright-core');
module.exports=async function publicPlaylist(embed){
  if(new URL(embed).origin!=='https://zokoanime.video')throw Error('Trang phát không hợp lệ.');
  const browser=await chromium.launch({channel:'msedge',headless:true,chromiumSandbox:true,timeout:8000});
  try{
    const context=await browser.newContext({serviceWorkers:'block'});
    const page=await context.newPage();
    await context.route('**/*',route=>{
      const u=new URL(route.request().url());
      return u.protocol==='https:' && ['zokoanime.video','ssl.p.jwpcdn.com','cdn.jwplayer.com','entitlements.jwplayer.com'].includes(u.hostname) ? route.continue():route.abort();
    });
    await page.goto(embed,{waitUntil:'domcontentloaded',timeout:8000});
    const file=await page.waitForFunction(()=>{
      const current=window.jwplayer?.()?.getPlaylistItem?.();
      return current?.file||current?.sources?.[0]?.file||null;
    },null,{timeout:6000});
    const u=new URL(await file.jsonValue());
    if(u.protocol!=='https:'||u.hostname!=='hls.dramahot.top'||u.username||u.password||u.port||!/\.(m3u8|mp4)$/i.test(u.pathname))throw Error('Không có luồng video công khai.');
    return u.href;
  } finally {await browser.close()}
};
