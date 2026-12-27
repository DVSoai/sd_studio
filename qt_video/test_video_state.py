"""Read a legacy-format state snapshot without fetching episodes or touching user data."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
from video_worker import lease

exe=Path(__file__).resolve().parents[1]/"bin/Release/SD Studio.exe"


def main():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        def write(name,rows):
            (root/name).write_text(json.dumps(rows,ensure_ascii=False),"utf-8-sig")
        def call(action,**kw):
            write("query.json",dict(action=action,**kw))
            reply=root/"response.json"
            reply.unlink(missing_ok=True)
            subprocess.run([exe,"--qt-video-query",root/"query.json",reply],check=True,timeout=40,
                           env=dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=str(root)))
            result=json.loads(reply.read_text("utf8"))
            assert result["ok"],result
            return result
        write("closed.json",dict(action="download-settings"))
        subprocess.run([exe,"--qt-video-query",root/"closed.json",root/"closed"/"response.json"],
                       check=True,timeout=20,env=dict(os.environ,SD_STUDIO_QT_VIDEO_TEST_STATE=str(root)))
        assert not (root/"closed").exists()
        id="7717682679008742424"
        series=dict(SeriesId=id,Title="Phim kiểm thử",Cover="",Source=None,Numbers=[1,2],
                    Address="https://hongguoduanju.com/detail?series_id="+id)
        write("hongguo-series-queue.json",[series])
        write("hongguo-favorites.json",[dict(series,Followed=638282717000000000,Episodes=191)])
        dest=root/"Hoàn tất.mp4"
        dest.write_bytes(b"existing file")
        job=dict(Url="https://example.org/live.mp4",Path=str(root/"live.mp4"),Quality="720",
                 Status="Đang tải",GroupKey="Video:trial",Error="",RequireFull=False,ExpectedSeconds=0)
        write("film-queue.json",[job,dict(job,Url="https://example.org/finished.mp4",Path=str(dest))])
        with lease(root,False):
            result=call("queue")
            assert all(j["status"]=="Đang tải" for j in result["jobs"])
        result=call("queue")
        assert [j["status"] for j in result["jobs"]]==["Đã dừng","Hoàn tất"]
        assert result["positionCount"]==2
        assert call("favorites",source="Hongguo")["series"][0]["id"]==id
        call("queue-add",source="Hongguo",id=id,title=series["Title"],address=series["Address"],direct=True,numbers=[2,4])
        assert call("queue")["series"][0]["numbers"]==[1,2,4]
        assert call("links-plan",text="https://example.org/finished.mp4")["added"]==0
        assert dest.read_bytes()==b"existing file"
        print("PASS legacy BOM, lock, recovery, favorites, union, download skip")


if __name__=="__main__":
    main()
