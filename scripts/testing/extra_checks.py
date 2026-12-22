"""Additional legitimate operations on the isolated QA API."""

import json
import time
from concurrent.futures import ThreadPoolExecutor

from blackbox import ROOT, URL, actors, response, save


def main():
    clients, org = actors()
    account, admin, finance = (clients[name] for name in ("accountant", "admin", "finance"))
    with (ROOT/"files"/"B404.pdf").open("rb") as file:
        document = account.request("POST", org+"/documents",
                                   files={"file": ("race-fixture.pdf", file, "application/pdf")})
    base = org+"/documents/"+document["id"]

    def terminal():
        expires = time.monotonic() + 100
        while time.monotonic() < expires:
            state = account.request("GET", base+"/extraction")["status"]
            if state in {"needs_review","confirmed","approved","failed","rejected"}:
                return state
            time.sleep(1)
        return "timeout"

    results={"initial": terminal()}
    ticket=account.request("POST",base+"/versions/1/download-ticket")["ticket"]
    headers={"Authorization":"Bearer "+account.token,"X-Download-Ticket":ticket}
    download=URL+base+"/versions/1/content"
    results["valid_ticket_http"]=account.session().get(download,headers=headers,timeout=15).status_code
    started=time.monotonic()

    def reprocess(_):
        return response(account,"POST",base+"/review/reprocess")[0]

    with ThreadPoolExecutor(2) as pool:
        results["parallel_reprocess_http"]=list(pool.map(reprocess, [0,1]))
    results["state_after_reprocess"]=terminal()
    results["accountant_approve_http"]=response(
        account,"POST",base+"/review/decision",json={"action":"approve"}
    )[0]
    results["confirm_http"]=response(account,"POST",base+"/review/confirm")[0]
    if results["confirm_http"]!=200:
        results["admin_confirm_http"]=response(admin,"POST",base+"/review/confirm")[0]

    def approve(_):
        return response(finance,"POST",base+"/review/decision",json={"action":"approve"})[0]

    with ThreadPoolExecutor(2) as pool:
        results["parallel_approve_http"]=list(pool.map(approve,[0,1]))
    results["final"]=terminal()
    results["approval_count"]=sum(row["action"]=="approved" for row in
        account.request("GET",base+"/review")["history"])
    time.sleep(max(0,63-(time.monotonic()-started)))
    results["expired_ticket_http"]=account.session().get(download,headers=headers,timeout=15).status_code
    save(ROOT/"extra-checks.json",results)
    print(json.dumps(results,indent=2))

if __name__=="__main__":
    main()
