"""Read-only coverage monitor. No credentials, no writes to production."""
import csv
import datetime as dt
import hashlib
import io
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://hbfdelixtwkegxpmfyea.supabase.co/functions/v1/aml-api?action=sanctions_intelligence&limit=1"
SOURCES = {
    "OFAC": "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML",
    "UK": "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv",
    "UN": "https://scsanctions.un.org/resources/xml/en/consolidated.xml",
    "EU": "https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw",
    "IL_NBCTF": "https://nbctf.mod.gov.il/he/Announcements/Pages/default.aspx",
}


def fetch(url):
    return subprocess.check_output(["curl", "-fsSL", "--proto", "=https", "--compressed",
        "--max-redirs", "4", "--max-time", "240", "--retry", "1", "--retry-all-errors",
        "--max-filesize", "150000000", url], timeout=500)


def parse(code, raw):
    if code == "IL_NBCTF":
        links = set(re.findall(rb'href=["\x27]([^"\x27]+\.pdf)', raw, re.I))
        if not links:
            raise ValueError("no order links")
        return {"order_links": len(links)}
    if code == "UK":
        rows = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline=""), strict=True)
        header = next(rows)
        if "Unique ID" not in header:
            header = next(rows)
        uid, kind = header.index("Unique ID"), header.index("Name type")
        ids, primary = set(), set()
        for row in rows:
            if not row:
                continue
            if len(row) != len(header) or not row[uid].strip():
                raise ValueError("invalid UK row")
            ids.add(row[uid])
            if row[kind].lower() == "primary name":
                primary.add(row[uid])
        if ids != primary or len(ids) < 5000:
            raise ValueError("invalid UK primary coverage")
        return {"subjects":len(ids)}
    root = ET.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    if code == "OFAC":
        ids = [r.findtext("uid") for r in root.findall("sdnEntry")]
        if len(ids) != int(root.findtext("publshInformation/Record_Count","0")):
            raise ValueError("OFAC count mismatch")
    elif code == "UN":
        ids = [r.findtext("REFERENCE_NUMBER","").strip() for r in root.findall("./*/*")
               if r.tag in ("INDIVIDUAL","ENTITY")]
    else:
        ids = [r.get("logicalId") for r in root.findall("sanctionEntity")]
    if len(ids)<{"UN":800,"OFAC":15000,"EU":4500}[code] or not all(ids) or len(set(ids))!=len(ids):
        raise ValueError("incomplete or duplicate identifiers")
    result = {"subjects":len(ids)}
    if code == "OFAC":
        result["wallet_rows"] = sum((i.text or "").startswith("Digital Currency Address")
                                    for i in root.iter("idType"))
    return result


def check(code, coverage):
    row = coverage.get(code, {})
    issues = []
    result = {"issues":issues, "last_sync":row.get("last_synced_at"),
              "db_subjects":row.get("designation_count"), "db_addresses":row.get("address_count")}
    try:
        age = dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(result["last_sync"].replace("Z","+00:00"))
        if not 0 <= age.total_seconds() <= 36*3600:
            issues.append("sync_overdue_or_future")
    except (AttributeError,ValueError,TypeError):
        issues.append("missing_sync")
    try:
        raw = fetch(SOURCES[code])
        result.update(parse(code,raw))
        result["sha256"] = hashlib.sha256(raw).hexdigest()
        if code=="IL_NBCTF":
            issues.append("order_index_only")
        elif result["subjects"] != result["db_subjects"]:
            issues.append("subject_count_difference")
        if code=="OFAC" and result["wallet_rows"] != result["db_addresses"]:
            issues.append("wallet_rows_need_reconciliation")
    except Exception as exc:
        issues.append("source_"+type(exc).__name__)
        if isinstance(exc,subprocess.CalledProcessError):
            result["curl_exit"] = exc.returncode
    return result


def main():
    try:
        data = json.loads(fetch(API))
        coverage = {r["source_code"]:r for r in data["coverage"]} if data["success"] else {}
    except Exception:
        coverage = {}
    with ThreadPoolExecutor(5) as pool:
        reports = dict(zip(SOURCES,pool.map(lambda code: check(code,coverage),SOURCES)))
    output = {"checked_at":dt.datetime.now(dt.timezone.utc).isoformat(),"sources":reports}
    Path("sanctions-health.json").write_text(json.dumps(output,indent=2))
    for code, report in reports.items():
        if report["issues"]:
            print("::error title="+code+"::"+", ".join(report["issues"]))
        print(code,report)
    return int(any(r["issues"] for r in reports.values()))


if __name__=="__main__":
    sys.exit(main())
