"""Auto workspaces contain public labels and keyring references only."""
import re
from copy import deepcopy

TAGS = dict(id="default_hashtag_reels", name="Reels Phim & Review (Mẫu mặc định)",
            tags="#reels #phimhay #reviewphim #xuhuong #videohay")
POST = dict(id="default_post_reels", name="Bài mẫu Reels Facebook (Mặc định)",
            Title="{filename}", Description="Xem ngay diễn biến mới nhất trong tập này! Theo dõi trang để không bỏ lỡ các tập tiếp theo nhé.",
            hashtags=TAGS["tags"], connection_id="", thumbnail_path="", video="")


def normalize_hashtags(text):
    result = {}
    for tag in re.split(r"[\s,;]+", str(text or "")):
        tag = tag.lstrip("#")
        if tag:
            result.setdefault(tag.casefold(), "#" + tag)
    return " ".join(result.values())


def merge_hashtags(*values):
    return normalize_hashtags(" ".join(value or "" for value in values))


def compose_description(text, tags):
    desc = (text or "").strip()
    used = {tag.casefold() for tag in re.findall(r"#[^\s#,;]+", desc)}
    extra = " ".join(t for t in normalize_hashtags(tags).split() if t.casefold() not in used)
    return "\n\n".join(filter(None, (desc, extra)))


def setup(db):
    db.setdefault("posts", [])
    db.setdefault("hashtagSets", [])
    if "connections" not in db:
        db["connections"] = [dict(kind="youtube", id=k, name=v, channel=k, default=i==0)
                             for i,(k,v) in enumerate(db["channels"].items())]


def posts(db):
    return [db.get("builtinPost", POST), *db["posts"]]


def hashtag_sets(db):
    return [db.get("builtinTags", TAGS), *db["hashtagSets"]]


def post_mode(options):
    return options.get("compose_post_id") or (
        "manual" if options.get("Description") or options.get("hashtags") else "default")


def resolve(graph, db):
    """Hydrate a copy at preflight. Never redirect a removed account to a different one."""
    result = deepcopy(graph)
    for n in result["nodes"]:
        kind = n["kind"]
        if kind not in ("facebook","youtube","tiktok"):
            continue
        o = n["options"]
        pid = post_mode(o) if kind=="facebook" else "manual"
        if pid!="manual":
            post = db.get("builtinPost",POST) if pid=="default" else next((p for p in posts(db) if p["id"]==pid),None)
            if not post or post.get("platform","facebook")!="facebook":
                raise ValueError("Bài soạn đã bị xóa hoặc không dành cho Facebook. Hãy chọn lại.")
            for key in ("Title","Description","hashtags","thumbnail_path"):
                o[key] = post.get(key,"")
            if post.get("connection_id") and post["connection_id"]!="default":
                o["connection_id"] = post["connection_id"]
        cid = o.get("connection_id")
        if not cid and (o.get("channel") or o.get("credential") or o.get("Target")):
            continue
        connection = next((c for c in db["connections"] if c["kind"]==kind and
                           (c["id"]==cid if cid else c.get("default"))),None)
        if not connection:
            if cid or o.get("Live"):
                raise ValueError("Chọn lại kết nối nền tảng cho "+kind+".")
            continue
        for k in ("channel","credential","creator","privacy_options","Target"):
            if k in connection:
                o[k] = deepcopy(connection[k])
        if kind=="facebook":o["api_version"]=connection.get("api_version","v27.0")
        if kind=="tiktok" and connection.get("privacy_options"):
            allowed=connection["privacy_options"]
            if o.get("Privacy") not in allowed:
                o["Privacy"]=next((v for v in (connection.get("privacy"),"SELF_ONLY") if v in allowed),allowed[0])
        o["connection_id"] = connection["id"]
    return result
