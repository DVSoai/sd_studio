"""Selection and discovery shared by the Kho dialog and scheduled Auto runs."""

CATEGORIES = {"all":"Tất cả nguồn video","original":"Video gốc","merged":"Đã ghép",
              "loose":"Video lẻ","exports":"Đã xuất"}

def category(row):
    if row["section"] == 1:
        return "merged"
    if row["section"] == 2:
        return "exports"
    if row.get("ep") or row["series"] != row["path"]:
        return "original"
    return "loose"

def match(row, query):
    return query.strip().casefold() in " ".join(map(str,(
        row["path"], row["series"].name, row["source"]))).casefold()

def groups(rows, mode, query, auto=False):
    data={}
    for row in sorted(rows,key=lambda x:-x["time"]):
        if auto and mode!="all" and category(row)!=mode:
            continue
        key=row["series"]
        group=data.setdefault(key,dict(title=key.name if key!=row["path"] else key.stem,
                                       rows=[],originals=[],merged=[],key=key))
        group["rows"].append(row)
        group["merged" if row["section"]==1 else "originals"].append(row)
    for g in sorted(data.values(),key=lambda g:g["title"].casefold()):
        g["loose"]=len(g["rows"])==1 and g["key"]==g["rows"][0]["path"] and not g["merged"]
        if not auto and ((mode=="loose" and not g["loose"]) or
                (mode=="merged" and not g["merged"]) or (mode=="unmerged" and g["merged"])):
            continue
        g["originals"].sort(key=lambda r:r.get("ep") or 0)
        g["shown"]=[r for r in g["merged"]+g["originals"] if match(r,query)]
        if g["shown"]:
            yield g

def auto_paths(rows, options):
    mode=options.get("category","all")
    series=options.get("series_key","")
    if mode and mode not in CATEGORIES:
        raise ValueError("Loại video trong Kho không hợp lệ.")
    limit=int(options.get("limit",10))
    if not 1<=limit<=10000:
        raise ValueError("Số video lấy từ Kho phải từ 1 đến 10.000.")
    query=options.get("query","").strip().casefold()
    def order(row):
        title=row["path"].stem.casefold()
        name=row["series"].name.casefold() if row["series"]!=row["path"] else "video lẻ"
        return name,row.get("ep") or 0,title
    result=[]
    for r in sorted(rows,key=order):
        if mode!="all" and (category(r)!=mode if mode else r["section"]!=0):continue
        if series and str(r["series"])!=series:continue
        name,_,title=order(r)
        if query and query not in f'{title} {name} {r["source"].casefold()}':continue
        result.append(str(r["path"]))
        if len(result)==limit:break
    return result
