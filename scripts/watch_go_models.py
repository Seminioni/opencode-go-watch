import json
import os
import urllib.request

URL = "https://opencode.ai/inference/go/v1/models"
STATE = "state/go-models.json"
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]


def price_of(model):
    cost = model.get("cost", {}).get("text", {})
    inp = cost.get("input", {}).get("price")
    out = cost.get("output", {}).get("price")
    if inp is None or out is None:
        return None
    return (inp, out)


def price_text(price):
    if price is None:
        return "-"
    return f"{price[0]}/{price[1]}"


def is_free(price):
    return price is not None and price[0] == 0 and price[1] == 0


req = urllib.request.Request(URL, headers={"User-Agent": "opencode-go-watch/1.0"})
with urllib.request.urlopen(req) as response:
    data = json.load(response)["data"]

current = {}
for m in data:
    current[m["id"]] = price_of(m)

old = {}
if os.path.exists(STATE):
    with open(STATE, encoding="utf-8") as f:
        old = json.load(f)

old_prices = old.get("prices", {})
old_ids = set(old.get("ids", []))
old_free = set(old.get("free", []))

current_ids = set(current)
current_free = {mid for mid, p in current.items() if is_free(p)}

added = current_ids - old_ids
removed = old_ids - current_ids
became_free = current_free - old_free
stopped_free = old_free - current_free

price_changed = []
for mid in current_ids & old_ids:
    old_p = old_prices.get(mid)
    new_p = current[mid]
    if old_p is not None and new_p is not None and tuple(old_p) != tuple(new_p):
        price_changed.append(mid)

rows = []
for mid in added:
    p = current[mid]
    rows.append(("новая", mid, price_text(p), p if p is not None else (float("inf"), float("inf"))))
for mid in removed:
    p = tuple(old_prices[mid]) if mid in old_prices else None
    rows.append(("убрана", mid, price_text(p) if p is not None else "-", p if p is not None else (float("inf"), float("inf"))))
for mid in became_free:
    p = current[mid]
    rows.append(("стала бесплатной", mid, price_text(p), p if p is not None else (float("inf"), float("inf"))))
for mid in stopped_free:
    p = current[mid]
    rows.append(("перестала быть бесплатной", mid, price_text(p), p if p is not None else (float("inf"), float("inf"))))
for mid in price_changed:
    old_p = tuple(old_prices[mid])
    new_p = current[mid]
    rows.append(
        (
            "цена изменилась",
            mid,
            f"{price_text(old_p)} -> {price_text(new_p)}",
            new_p if new_p is not None else (float("inf"), float("inf")),
        )
    )

rows.sort(key=lambda r: (r[3][0] + r[3][1], r[3][0], r[1]))

if rows:
    def esc(value):
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    w_status = max(len(r[0]) for r in rows)
    w_model = max(len(r[1]) for r in rows)
    w_price = max(len(r[2]) for r in rows)

    header = f"{'Изменение':<{w_status}}  {'Модель':<{w_model}}  {'Цена вх/вых':<{w_price}}"
    sep = f"{'-' * w_status}  {'-' * w_model}  {'-' * w_price}"
    lines = [header, sep]
    for status, mid, price, _ in rows:
        lines.append(f"{esc(status):<{w_status}}  {esc(mid):<{w_model}}  {esc(price):<{w_price}}")

    text = "OpenCode Go — изменения\n\n<pre>" + "\n".join(lines) + "</pre>"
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
        {
            "ids": sorted(current_ids),
            "free": sorted(current_free),
            "prices": {mid: list(p) if p is not None else None for mid, p in current.items()},
        },
        f,
        indent=2,
        ensure_ascii=False,
    )
    f.write("\n")
