"""TVmaze isolated bridge integration tests."""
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

    card=call('tv-page',query='Bluey')['series'][0]
    print(card['id'],card['title'],card['episodes'])
    assert card['id']=='41821'
    eps=call('episodes',**card)['episodes']
    assert eps[0]['title']=='Magic Xylophone' and eps[52]['title']=='Dance Mode'
    assert call('favorite-toggle',**card)['added']
    assert call('favorites',source=card['source'])['series'][0]['id']==card['id']
    assert not call('favorite-toggle',**card)['added']
    call('queue-add',numbers=[1,53],**card)
    assert call('queue')['positionCount']==1
    assert call('queue-plan',**card)['planned']==2
    jobs=call('queue')['jobs']
    assert len(jobs)==2 and jobs[1]['url'].endswith('season=2&episode=1')
    print('Queue OK',jobs[0]['groupTitle'])
    assert call('tv-page',query=card['address'])['series'][0]['id']==card['id']
    pages=[call('tv-page',page=i)['series'] for i in [1,2]]
    assert len({x['id'] for page in pages for x in page})==32
    print('PASS TV')
