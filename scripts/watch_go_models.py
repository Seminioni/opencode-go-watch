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


def price_key(price):
    if price is None:
        return (float("inf"), float("inf"))
    return price


def is_free(price):
    return price is not None and price[0] == 0 and price[1] == 0


req = urllib.request.Request(URL, headers={"User-Agent": "opencode-go-watch/1.0"})
with urllib.request.urlopen(req) as response:
    data = json.load(response)["data"]

current_prices = {}
current_names = {}
current_releases = {}
for m in data:
    mid = m["id"]
    current_prices[mid] = price_of(m)
    current_names[mid] = m.get("name", mid)
    current_releases[mid] = m.get("release_date")

old = {}
if os.path.exists(STATE):
    with open(STATE, encoding="utf-8") as f:
        old = json.load(f)

old_prices = old.get("prices", {})
old_ids = set(old.get("ids", []))
old_free = set(old.get("free", []))

old_names = old.get("names")
if not isinstance(old_names, dict):
    old_names = None
old_releases = old.get("releases")
if not isinstance(old_releases, dict):
    old_releases = {}

current_ids = set(current_prices)
current_free = {mid for mid, p in current_prices.items() if is_free(p)}

added = current_ids - old_ids
removed = old_ids - current_ids
became_free = (current_free & old_ids) - old_free
stopped_free = (old_free & current_ids) - current_free

price_changed = []
for mid in current_ids & old_ids:
    old_p = old_prices.get(mid)
    new_p = current_prices[mid]
    if old_p is not None and new_p is not None and tuple(old_p) != tuple(new_p):
        price_changed.append(mid)

updated = []
if old_names is not None:
    for mid in current_ids & old_ids:
        old_name = old_names.get(mid)
        new_name = current_names[mid]
        old_release = old_releases.get(mid)
        new_release = current_releases[mid]
        name_changed = old_name is not None and old_name != new_name
        release_changed = old_release is not None and old_release != new_release
        if name_changed or release_changed:
            updated.append(mid)

free_replaced = {}
for old_id in list(removed):
    if not old_id.endswith("-free"):
        continue
    base = old_id[: -len("-free")]
    if base in added:
        free_replaced[base] = old_id
        added.discard(base)
        removed.discard(old_id)

rows = []
for mid in added:
    p = current_prices[mid]
    rows.append(("новая", mid, current_names[mid], price_text(p), price_key(p)))
for mid in removed:
    p = tuple(old_prices[mid]) if mid in old_prices else None
    name = old_names.get(mid, "") if old_names is not None else ""
    rows.append(("убрана", mid, name, price_text(p), price_key(p)))
for mid in became_free:
    p = current_prices[mid]
    rows.append(("стала бесплатной", mid, current_names[mid], price_text(p), price_key(p)))
for mid in stopped_free:
    p = current_prices[mid]
    rows.append(("перестала быть бесплатной", mid, current_names[mid], price_text(p), price_key(p)))
for mid in price_changed:
    old_p = tuple(old_prices[mid])
    new_p = current_prices[mid]
    rows.append(
        (
            "цена изменилась",
            mid,
            current_names[mid],
            f"{price_text(old_p)} -> {price_text(new_p)}",
            price_key(new_p),
        )
    )
for mid in updated:
    p = current_prices[mid]
    rows.append(("обновлена", mid, current_names[mid], price_text(p), price_key(p)))
for mid in free_replaced:
    p = current_prices[mid]
    rows.append(("перестала быть бесплатной", mid, current_names[mid], price_text(p), price_key(p)))

rows.sort(key=lambda r: (r[4][0] + r[4][1], r[4][0], r[1]))

if rows:
    def esc(value):
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    w_status = max(len("Изменение"), max(len(r[0]) for r in rows))
    w_model = max(len("Модель"), max(len(r[1]) for r in rows))
    w_name = max(len("Название"), max(len(r[2]) for r in rows))
    w_price = max(len("Цена вх/вых"), max(len(r[3]) for r in rows))

    header = (
        f"{'Изменение':<{w_status}}  {'Модель':<{w_model}}  "
        f"{'Название':<{w_name}}  {'Цена вх/вых':<{w_price}}"
    )
    sep = f"{'-' * w_status}  {'-' * w_model}  {'-' * w_name}  {'-' * w_price}"
    lines = [header, sep]
    for status, mid, name, price, _ in rows:
        lines.append(
            f"{esc(status):<{w_status}}  {esc(mid):<{w_model}}  "
            f"{esc(name):<{w_name}}  {esc(price):<{w_price}}"
        )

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
            "prices": {
                mid: list(current_prices[mid]) if current_prices[mid] is not None else None
                for mid in sorted(current_ids)
            },
            "names": {mid: current_names[mid] for mid in sorted(current_ids)},
            "releases": {mid: current_releases[mid] for mid in sorted(current_ids)},
        },
        f,
        indent=2,
        ensure_ascii=False,
    )
    f.write("\n")
