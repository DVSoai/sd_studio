"""Live DramaBox bridge checks. Only a locked episode is submitted to download-next."""
import tempfile,os,subprocess,json
from pathlib import Path
release=Path(__file__).resolve().parents[1]/'bin/Release'
with tempfile.TemporaryDirectory() as d:
    os.environ['SD_STUDIO_QT_VIDEO_TEST_STATE']=d
    def call(action,expect=True,**values):
        a,b=Path(d)/'request.json',Path(d)/'response.json'
        a.write_text(json.dumps(dict(values,action=action),ensure_ascii=False),'utf8')
        subprocess.run([release/'SD Studio.exe','--qt-video-query',a,b],timeout=50,check=True)
        res=json.loads(b.read_text('utf-8-sig'))
        assert res['ok']==expect,(action,res.get('error'))
        return res
    page=call('dramabox-page',page=1,category=0)
    topic=page['topics'][0]['slug']
    pages=[call('dramabox-page',page=i,topic=topic,category=0)['series'] for i in (1,2)]
    print('topic',topic,[len(x) for x in pages])
    assert not set(x['id'] for x in pages[0]).intersection(x['id'] for x in pages[1])
    card=call('dramabox-page',query='https://www.dramaboxdb.com/vi/movie/41000116609/watch')['series'][0]
    assert card['id']=='41000116609'
    assert call('favorite-toggle',**card)['added']
    assert call('favorites',source='DramaBox')['series'][0]['id']==card['id']
    assert not call('favorite-toggle',**card)['added']
    eps=call('episodes',**card)['episodes']
    locked=next(x for x in eps if x['vip'])
    print('episodes',len(eps),'vip',sum(x['vip'] for x in eps))
    call('queue-add',numbers=[1,locked['number']],**card)
    assert call('queue')['positionCount']==1
    assert call('queue-plan',**card)['planned']==2
    assert call('queue')['positionCount']==1
    result=call('download-next',False,episodeUrls=locked['address'])
    print(result['error'])
    expected="khu vực Việt Nam" if locked.get("blocked") else "VIP"
    assert expected in result['error'],(locked.get("blocked"),result["error"])
    assert not Path(result["items"][0]["path"]).exists()
    q=call('queue')
    assert q['positionCount']==1 and q['jobs'][0]['status']=='Đang chờ'
    print('PASS DramaBox favorites, pagination, links, queue isolation, denial:',expected)
