"""Daily FX for the TR site view: TCMB indicative selling rates -> rates.json.
TCMB publishes today.xml around 15:30 Istanbul on business days. No key, no cost.
Writes only when the bulletin date changes, so weekends leave Friday's rate in place
(the page counts only weekday hours, so Friday's rate stays valid until Monday's bulletin)."""
import json, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

URL = "https://www.tcmb.gov.tr/kurlar/today.xml"
req = urllib.request.Request(URL, headers={"User-Agent": "power-analytics-rates"})
root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
mdy = root.attrib["Date"]                       # MM/DD/YYYY
date = datetime.strptime(mdy, "%m/%d/%Y").strftime("%Y-%m-%d")
rates = {}
for c in root.findall("Currency"):
    code = c.attrib.get("CurrencyCode")
    if code in ("USD", "EUR"):
        rates[code] = round(float(c.findtext("ForexSelling")), 4)
if set(rates) != {"USD", "EUR"}:
    sys.exit("USD or EUR missing in TCMB bulletin")
try:
    old = json.load(open("rates.json", encoding="utf-8"))
except Exception:
    old = {}
if old.get("date") == date and old.get("usd_try") == rates["USD"] and old.get("eur_try") == rates["EUR"]:
    print("unchanged", date); sys.exit(0)
out = {
    "date": date,
    "published": date + "T15:30:00+03:00",
    "usd_try": rates["USD"],
    "eur_try": rates["EUR"],
    "source": "TCMB",
    "kind": "döviz satış (gösterge)",
    "source_url": URL,
    "fetched": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
}
json.dump(out, open("rates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", out)
