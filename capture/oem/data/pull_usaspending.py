import json,urllib.request,ssl,sys,time
CTX=ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
def q(fy0,fy1,setaside=None):
    out={};page=1
    while True:
        f={"time_period":[{"start_date":fy0,"end_date":fy1}],"award_type_codes":["A","B","C","D"]}
        if setaside: f["set_aside_type_codes"]=setaside
        body={"filters":f,"limit":100,"page":page}
        for a in range(4):
            try:
                r=json.load(urllib.request.urlopen(urllib.request.Request("https://api.usaspending.gov/api/v2/search/spending_by_category/psc/",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"}),timeout=120,context=CTX));break
            except Exception as e: time.sleep(3*(a+1)); err=e
        else: raise err
        for x in r["results"]: out[x["code"]]=(x["name"],x["amount"])
        if not r["page_metadata"]["hasNext"] or page>40: break
        page+=1
    return out
name=sys.argv[1]; a=sys.argv[2:]
fy0,fy1=a[0],a[1]; sa=a[2].split(",") if len(a)>2 else None
json.dump(q(fy0,fy1,sa),open(name+".json","w"))
print(name,"done")
