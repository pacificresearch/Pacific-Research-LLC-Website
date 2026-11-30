import json,urllib.request,ssl,time,sys
CTX=ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
def post(url,body):
    for a in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"}),timeout=120,context=CTX))
        except Exception as e: err=e; time.sleep(3*(a+1))
    return {"error":str(err)}
rows=json.load(open("psc_rows.json"))
rows=[r for r in rows if r[4]+r[5]>1.5e6][:45]
out={}
for r in rows:
    c=r[0]
    f={"time_period":[{"start_date":"2023-10-01","end_date":"2025-09-30"}],"award_type_codes":["A","B","C","D"],"psc_codes":{"require":[[c[:2] if False else c]]} ,"set_aside_type_codes":["SDVOSBC","SDVOSBS"]}
    f["psc_codes"]=[c]
    rec=post("https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/",{"filters":f,"limit":100,"page":1})
    cnt=post("https://api.usaspending.gov/api/v2/search/spending_by_award_count/",{"filters":f})
    res=rec.get("results",[])
    tot=sum(x["amount"] or 0 for x in res) or 1
    top=sorted(res,key=lambda x:-(x["amount"] or 0))[:3]
    out[c]={"recips":len(res),"more":rec.get("page_metadata",{}).get("hasNext"),"top1share":(top[0]["amount"]/tot if top else 0),"top":[(t["name"],round((t["amount"] or 0)/1e6,2)) for t in top],"counts":cnt.get("results",cnt)}
    print(c,r[1][:30],out[c]["recips"],"+" if out[c]["more"] else "",round(out[c]["top1share"],2),out[c]["counts"],out[c]["top"][:2],flush=True)
json.dump(out,open("comp.json","w"))
