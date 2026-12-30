import os,sys,time,tempfile,subprocess,json
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtCore import Qt
from video_page import VideoPage
from video_library import Library
from followed_view import Watchlist
from follow_discovery import discover
from public_discovery import manju,search_social,BeautifulSoup
from video_worker import Worker
import rnv
from rnv_player import Player

# Only exact titles qualify. The public detail can contain duplicate editions
# and unrelated suggestions; a missing season needs its own query.
def test_detail_seasons():
    from unittest.mock import Mock
    title="凡人百世书"
    current="7700000000000000004"
    def item(i,name):
        return dict(series_id=str(int(current)-4+i),series_name=name,episode_right_text="全123集")
    rows=[item(1,title),item(8,title),item(2,title+"第二季"),item(5,title+"外传第三季")]
    response=Mock()
    response.text="<title>"+title+"第四季_高清</title>"+json.dumps({"relatedDramas":rows})
    catalog=Mock()
    def query(req):
        if req["query"]==title:raise RuntimeError("Temporary search failure")
        assert req["query"]==title+"第三季"
        sid=str(int(current)-1)
        return dict(series=[dict(id=sid,title=req["query"],address="https://hongguoduanju.com/detail?series_id="+sid)])
    catalog.query.side_effect=query
    with patch("follow_discovery.requests.get",return_value=response):
        data=discover(catalog,"Hongguo",current,{"Title":"Tiêu đề"})
        assert [x["id"] for x in data["related"]]==[str(int(current)-i) for i in (3,2,1)]
        assert data["related"][1]["episodes"]==123
        response.text='{"relatedDramas":[invalid'
        again=discover(catalog,"Hongguo",current,{"Original":data["original"],"Details":data})
        assert data["related"]==again["related"]

test_detail_seasons()
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
release=Path(__file__).resolve().parents[1]/"bin/Release"
def wait(predicate,limit=10):
    start=time.monotonic()
    while not predicate():
        app.processEvents()
        time.sleep(.012)
        assert time.monotonic()-start<limit,"Timeout"
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    os.environ["SD_STUDIO_QT_VIDEO_TEST_STATE"]=d
    w=Worker(release,root/"reply")
    page=VideoPage(release/"SD Studio.exe")
    page.loaded_once=True
    s=dict(Id="123",Title="Truyện phần 1",Original="Dream Season 1",Episodes=1,Address="https://www.mgtv.com/b/123/123.html",Followed=12)
    w.save("mango-favorites.json",[s])
    def query(c,r):
        with patch.object(c.catalog,"query",return_value=dict(episodes=[{"number":1},{"number":2}])),patch("video_sources.Catalog.fetch",return_value=dict(series=[dict(id="234",title="Dream Season 2",address="https://www.mgtv.com/b/234/234.html"),dict(id="456",title="Dreamer Season 3",address="https://www.mgtv.com/b/456/456.html")])):
            return dict(ok=True,**c.request(r))
    page.request=lambda r,fn:fn(query(w,r))
    dlg=Watchlist(page)
    dlg.setAttribute(Qt.WA_DontShowOnScreen)
    dlg.show()
    wait(lambda:dlg.status.text()=="Đã đồng bộ")
    assert len(dlg.tiles)==1 and len(dlg.tiles[0].entry["related"])==1
    dlg.finder.setText("dream")
    assert dlg.counter.text()=="1 phim"
    dlg.toggle()
    assert dlg.tiles[0].tick.isVisible()
    dlg.toggle()
    dlg.grab()
    from PySide6.QtWidgets import QPushButton
    tile=dlg.tiles[0]
    tile.entry.update(part=11,related=[dict(id=str(i),title=str(i),part=i) for i in range(1,11)])
    dlg.update_tile(tile)
    def visible_parts():
        return {b.text():b for b in tile.strip.findChildren(QPushButton) if b.isVisible()}
    assert set(visible_parts())=={"‹","P9","P10","P11","›"}
    visible_parts()["‹"].click()
    assert "P8" in visible_parts()
    dlg.toggle()
    assert not tile.strip.isEnabled()
    dlg.toggle()
    with patch.object(page,"show_episodes") as opened:
        visible_parts()["P8"].click()
        assert opened.call_args.args[0]["id"]=="8"
    dlg.reject()
    print("PASS watchlist, sync, original title, related seasons, select mode")
    for name,html in [("Facebook",'<a href="/reel/1111">Demo</a>'),("TikTok",'<a href="/@demo/video/1111">Demo</a>')]:
        with patch("public_discovery.read_page",return_value=(BeautifulSoup(html,"html.parser"),"https://www."+name.lower()+".com/")):
            assert len(search_social(name,"demo",10)["series"])==1
    share="https://share.hainanyuyue.com/foo"
    html='<script>{"series_data":{"series_id":"123","play_url":"https://cdn.hainanyuyue.com/clip.mp4"}}</script>'
    with patch("public_discovery.read_page",return_value=(BeautifulSoup(html,"html.parser"),share)):
        assert manju(share)[0].endswith("/clip.mp4")
    def resolve_fixture(body):
        with patch("public_discovery.read_page",return_value=(BeautifulSoup("<script>"+body+"</script>","html.parser"),share)):
            return manju(share)[0]
    for state in ["_ROUTER_DATA","window._SSR_HYDRATED_DATA","__INITIAL_STATE__"]:
        assert resolve_fixture(state+' = {"x":undefined,"series_data":{"used_chapter_id":1},"play_url":"//cdn.hainanyuyue.com/undefined.mp4"}; init();')=="https://cdn.hainanyuyue.com/undefined.mp4"
    for extra in [{},{"used_chapter_id":1,"locked":True},{"used_chapter_id":1,"BaseResp":{"StatusCode":1}},{"used_chapter_id":1,"play_url":"https://cdn.hainanyuyue.com.invalid/clip"}]:
        try:resolve_fixture(json.dumps(dict(series_data=dict(play_url="//cdn.hainanyuyue.com/clip"),**extra)))
        except ValueError:pass
        else:raise AssertionError(extra)
    print("PASS public parser fixtures")
    p=root/"Output"
    p.mkdir()
    files=[]
    for name in ["red","blue"]:
        file=p/(name+".mp4")
        subprocess.run([release/"HongguoBridge/ffmpeg.exe","-v","error","-f","lavfi","-i",f"color={name}:s=320x180:r=15","-t","1.6","-c:v","libx264",file],check=True)
        files.append(str(file))
    dest=root/"test.rnv"
    rnv.create(dest,files)
    lib=Library(page,release)
    lib.setAttribute(Qt.WA_DontShowOnScreen)
    lib.show()
    wait(lambda:not lib.loading)
    for mode in ["merge","delete","project"]:
        lib.operation(mode)
        assert lib.mode==mode
        lib.cancel_mode.click()
        assert not lib.mode
    lib.reject()
    lib.pool.waitForDone()
    print("PASS 3 shelf modes")
    from PySide6.QtGui import QImage
    import wave
    img=QImage(12,12,QImage.Format_RGB32)
    img.fill(Qt.red)
    assert img.save(str(p/"picker.png"))
    with wave.open(str(p/"picker.wav"),"wb") as wav:
        wav.setparams((1,2,16000,16000,"NONE","not compressed"))
        wav.writeframes(bytes(32000))
    picker=Library(page,release,(0,1,2),picker=True)
    picker.setAttribute(Qt.WA_DontShowOnScreen)
    picker.show()
    wait(lambda:not picker.loading)
    assert picker.media_tabs.button(3).isHidden()
    for i,ext in ((1,".wav"),(2,".png"),(0,".mp4")):
        picker.media_tabs.button(i).click()
        wait(lambda:not picker.loading)
        assert any(x["path"].suffix==ext for x in picker.rows),picker.rows
    picker.reject()
    picker.pool.waitForDone()
    print("PASS real video/audio/image picker")
    player=Player(rnv.load(dest))
    player.setAttribute(Qt.WA_DontShowOnScreen)
    player.show()
    wait(lambda:player.staged and player.staged.mediaStatus() in (player.staged.MediaStatus.LoadedMedia,player.staged.MediaStatus.BufferedMedia))
    next_player=player.staged
    player.volume.setValue(35)
    player.rate.setCurrentIndex(3)
    wait(lambda:player.index==1 and player.position>1800)
    assert player.player is next_player and player.player.playbackRate()==1.25
    assert abs(player.audio.volume()-.35)<.01
    player.seek(200)
    wait(lambda:player.index==0 and player.pending is None)
    player.pause_resume()
    player.jump(1)
    wait(lambda:player.index==1 and player.pending is None)
    player.jump(-1)
    wait(lambda:player.index==0 and player.pending is None)
    from PySide6.QtTest import QTest
    player.activateWindow()
    app.processEvents()
    for key,index in [(Qt.Key_PageDown,1),(Qt.Key_PageUp,0),(Qt.Key_End,1),(Qt.Key_Home,0)]:
        QTest.keyClick(player,key)
        wait(lambda:player.index==index and player.pending is None)
    print("PASS RNV PgDown/PgUp/End/Home")
    QTest.keyClick(player,Qt.Key_Down)
    assert player.volume.value()==30,player.volume.value()
    player.toggle_mute()
    wait(lambda:player.audio.isMuted() and player.active.ready)
    player.toggle_mute()
    assert not player.audio.isMuted()
    player.close()
    assert player.player is None and player.staged is None
    app.processEvents()
    print("PASS real Qt RNV preload, switch, rate, volume, seek back")
