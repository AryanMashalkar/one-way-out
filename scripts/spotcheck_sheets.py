import csv, io, sys, urllib.request, math
import relate
from PIL import Image, ImageDraw
def dec(s):
    out=[];i=la=lo=0
    while i<len(s):
        for k in (0,1):
            sh=r=0
            while True:
                b=ord(s[i])-63;i+=1;r|=(b&31)<<sh;sh+=5
                if b<32:break
            d=~(r>>1) if r&1 else r>>1
            if k==0: la+=d
            else: lo+=d
        out.append((la/1e5,lo/1e5))
    return out
db=relate.connect("store/berkeley.rl",read_only=True)
rows=list(csv.DictReader(open("results/berkeley_not_in_city_table.csv",encoding="utf-8")))
pick=rows[::4][:12]
import os; OUT="spotcheck/"; os.makedirs(OUT, exist_ok=True)
for n,row in enumerate(pick):
    name=row["street"]
    R=list(db.execute("MATCH ()-[r:ROAD]->() WHERE r.name=$n AND r.single_route RETURN r.geom AS g, r.homes AS h",{"n":name}))
    pts=[p for r in R for p in dec(r["g"])]
    la0,la1=min(p[0] for p in pts),max(p[0] for p in pts); lo0,lo1=min(p[1] for p in pts),max(p[1] for p in pts)
    cl,cn=(la0+la1)/2,(lo0+lo1)/2; half=max(la1-la0,(lo1-lo0)*0.79)/2+0.0022
    bb=(cn-half/0.79,cl-half,cn+half/0.79,cl+half)
    url=f"https://services.arcgisonline.com/arcgis/rest/services/World_Imagery/MapServer/export?bbox={bb[0]},{bb[1]},{bb[2]},{bb[3]}&bboxSR=4326&imageSR=4326&size=800,800&format=jpg&f=image"
    img=Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"onewayout-precision-check"})).read())).convert("RGB")
    d=ImageDraw.Draw(img)
    px=lambda p:((p[1]-bb[0])/(bb[2]-bb[0])*800,(bb[3]-p[0])/(bb[3]-bb[1])*800)
    allr=list(db.execute("MATCH ()-[r:ROAD]->() WHERE r.geom IS NOT NULL RETURN r.geom AS g, r.single_route AS s, r.name AS n"))
    for r in allr:
        g=[px(p) for p in dec(r["g"])]
        if max(x for x,_ in g)<0 or min(x for x,_ in g)>800 or max(y for _,y in g)<0 or min(y for _,y in g)>800: continue
        if r["s"] and r["n"]==name: d.line(g,fill=(255,40,40),width=5)
        elif r["s"]: d.line(g,fill=(255,170,0),width=3)
        else: d.line(g,fill=(255,255,255),width=1)
    d.rectangle((0,0,800,26),fill=(0,0,0)); d.text((6,7),f"{n+1}. {name} - {row['homes_on_single_route_segments']} homes (red = flagged, orange = other flagged, white = other roads)",fill=(255,255,255))
    img.save(f"{OUT}p{n+1}.jpg",quality=85); print(n+1,name,row["homes_on_single_route_segments"])
