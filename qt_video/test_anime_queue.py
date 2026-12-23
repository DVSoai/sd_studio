"""Live Anime bridge checks with isolated user data."""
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

    pages=[call('anime-page',page=i,query='One Piece')['series'] for i in (1,2)]
    print([len(x) for x in pages],pages[0][0]['id'])
    assert len({c['id'] for p in pages for c in p})==32
    card=pages[0][0]
    assert card['id']=='one-piece-1'
    assert call('anime-page',query=card['address'])['series'][0]['id']==card['id']
    assert call('favorite-toggle',**card)['added']
    assert call('favorites',source='Anime')['series'][0]['id']==card['id']
    assert not call('favorite-toggle',**card)['added']
    for mode in ('sub','dub'):
        card['address']=card['address'].split('?')[0]+('?mode=dub' if mode=='dub' else '')
        eps=call('episodes',**card)['episodes']
        print(mode,len(eps))
        assert len(eps)>1000 and all(x['address'].endswith('mode='+mode) for x in eps)
    call('queue-add',numbers=[1,2],**card)
    assert call('queue')['positionCount']==1
    assert call('queue-plan',**card)['planned']==2
    assert call('queue')['positionCount']==1
    print('PASS Anime')
