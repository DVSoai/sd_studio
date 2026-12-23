"""Opt-in public link checks. Each source uses a separate test output folder."""
import concurrent.futures, json, os, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'bin'
exe=root/'Release/SD Studio.exe'
cases={
'Facebook':('https://www.facebook.com/cnn/videos/10155529876156509/','https://www.facebook.com/facebook/videos/'),
'YouTube':('https://www.youtube.com/watch?v=qAyZIVQrC_Y','https://www.youtube.com/@youtube/videos'),
'TikTok':('https://www.tiktok.com/@street_food619/video/7692898768588541207','https://www.tiktok.com/@street_food619'),
'Hongguo':('https://hongguoduanju.com/player/7717682679008742424/7717682688408177688','https://hongguoduanju.com/detail?series_id=7717682679008742424','7717682679008742424'),
'Huolong':('https://v.qq.com/x/cover/mzc003ihfxlx0oz/d3521p5sop8.html','https://v.qq.com/x/cover/mzc003ihfxlx0oz/d3521p5sop8.html','mzc003ihfxlx0oz'),
'MangoTV':('https://www.mgtv.com/b/912602/24840147.html','https://www.mgtv.com/b/912602/24871825.html','912602'),
'WeTV':('https://wetv.vip/en/play/mzwnvdwrdjm05df/e00461c7hkv','https://wetv.vip/en/play/mzwnvdwrdjm05df','mzwnvdwrdjm05df'),
'iQIYI':('https://www.iq.com/play/19rrk2ca5w?r_series=19rrk2kkw5','https://www.iq.com/album/19rrk2kkw5','19rrk2kkw5'),
'DramaBox':('https://www.dramaboxdb.com/vi/ep/41000116609_watch/594170292_Episode-1','https://www.dramaboxdb.com/vi/movie/41000116609/watch','41000116609'),
'Douyin':('https://www.douyin.com/video/7721169081240215461','https://www.douyin.com/user/MS4wLjABAAAAQg2r8OJ-mdJAzO4fJNynuDmAKjpPh3SO3CXfJLblyNg'),
'BiliBili':('https://www.bilibili.com/video/BV1qL4y1e7yM','https://space.bilibili.com/2'),
'Xiaohongshu':('https://www.rednote.com/discovery/item/69fffd03000000000f03ac00','https://www.xiaohongshu.com/user/profile/60f59b14000000002002eb65')}
def check(name):
    video,channel,*ids=cases[name]
    st=Path(tempfile.mkdtemp(prefix='check-profiles-'+name+'-',dir=root))
    def run(action,**kw):
        req,out=st/(action+'.json'),st/(action+'-out.json')
        req.write_text(json.dumps(dict(action=action,**kw)))
        subprocess.run([exe,'--qt-video-query',req,out],env=dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=str(st)),timeout=300)
        r=json.loads(out.read_text('utf-8-sig'))
        if not r.get('ok'):raise ValueError(r.get('error'))
        return r
    print(f'{name} {st.name}',flush=True)
    try:
        if ids:
            rows=run('episodes',id=ids[0],source=name,address=channel,title=name)['episodes']
        else:
            action={'Douyin':'douyin-page','BiliBili':'bili-page','Xiaohongshu':'xhs-page'}.get(name,'link-page')
            rows=run(action,query=channel,scan=True,page=1)['series']
        print(f'{name} scan {len(rows)}',flush=True)
    except Exception as e:print(name,'scan error',str(e)[:200],flush=True)
    try:
        plan=run('links-plan',text=video)
        run('download-next',directLinks=True,batch=True,episodeUrls=video)
        j=json.loads((st/'direct-links.json').read_text('utf-8-sig'))[0]
        if j['Status']!='Hoàn tất':raise ValueError(j['Error'])
        result=subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height:format=duration','-of','csv=p=0',j['Path']])
        print(name,'file',result.decode().splitlines(),flush=True)
    except Exception as e:print(name,'download error',str(e)[:230],flush=True)
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(check,sys.argv[1:] or cases))

