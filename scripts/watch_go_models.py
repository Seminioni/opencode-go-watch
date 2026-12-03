import json
import os
import urllib.request

URL = "https://opencode.ai/inference/go/v1/models"
STATE = "state/go-models.json"
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


def is_free(model):
    cost = model.get("cost", {}).get("text", {})
    inp = cost.get("input", {}).get("price", 1)
    out = cost.get("output", {}).get("price", 1)
    return inp == 0 and out == 0


req = urllib.request.Request(URL, headers={"User-Agent": "opencode-go-watch/1.0"})
with urllib.request.urlopen(req) as response:
    data = json.load(response)["data"]

current_ids = {m["id"] for m in data}
free_ids = {m["id"] for m in data if is_free(m)}

old = {}
if os.path.exists(STATE):
    with open(STATE, encoding="utf-8") as f:
        old = json.load(f)

old_ids = set(old.get("ids", []))
old_free = set(old.get("free", []))

added = current_ids - old_ids
removed = old_ids - current_ids
became_free = free_ids - old_free
stopped_free = old_free - free_ids

rows = []
for mid in sorted(added):
    rows.append(("новая", mid))
for mid in sorted(removed):
    rows.append(("убрана", mid))
for mid in sorted(became_free):
    rows.append(("стала бесплатной", mid))
for mid in sorted(stopped_free):
    rows.append(("перестала быть бесплатной", mid))

if rows:
    def esc(value):
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    width = max(len(status) for status, _ in rows)
    table_lines = [f"{esc(status):<{width}}  {esc(mid)}" for status, mid in rows]
    text = "OpenCode Go — изменения\n\n<pre>" + "\n".join(table_lines) + "</pre>"
    payload = json.dumps(
        {"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as r:
        r.read()

with open(STATE, "w", encoding="utf-8") as f:
    json.dump(
        {"ids": sorted(current_ids), "free": sorted(free_ids)},
        f,
        indent=2,
        ensure_ascii=False,
    )
    f.write("\n")
