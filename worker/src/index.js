const MODELS_URL = "https://opencode.ai/inference/go/v1/models";
const STATE_KEY = "state";

function priceOf(model) {
  const cost = model?.cost?.text ?? {};
  const inp = cost.input?.price;
  const out = cost.output?.price;
  if (inp === undefined || inp === null || out === undefined || out === null) {
    return null;
  }
  return [inp, out];
}

function priceText(price) {
  if (!price) {
    return "-";
  }
  return `${price[0]}/${price[1]}`;
}

function priceKey(price) {
  if (!price) {
    return [Infinity, Infinity];
  }
  return price;
}

function isFree(price) {
  return price !== null && price[0] === 0 && price[1] === 0;
}

function esc(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function buildMessage(rows) {
  const wStatus = Math.max("Изменение".length, ...rows.map((r) => r.status.length));
  const wModel = Math.max("Модель".length, ...rows.map((r) => r.mid.length));
  const wName = Math.max("Название".length, ...rows.map((r) => r.name.length));
  const wPrice = Math.max("Цена вх/вых".length, ...rows.map((r) => r.price.length));

  const header =
    `${"Изменение".padEnd(wStatus)}  ${"Модель".padEnd(wModel)}  ` +
    `${"Название".padEnd(wName)}  ${"Цена вх/вых".padEnd(wPrice)}`;
  const sep = `${"-".repeat(wStatus)}  ${"-".repeat(wModel)}  ${"-".repeat(wName)}  ${"-".repeat(wPrice)}`;
  const lines = [header, sep];
  for (const row of rows) {
    lines.push(
      `${esc(row.status).padEnd(wStatus)}  ${esc(row.mid).padEnd(wModel)}  ` +
        `${esc(row.name).padEnd(wName)}  ${esc(row.price).padEnd(wPrice)}`,
    );
  }
  return "OpenCode Go — изменения\n\n<pre>" + lines.join("\n") + "</pre>";
}

function makeState(currentIds, currentFree, currentPrices, currentNames, currentReleases) {
  const ids = [...currentIds].sort();
  return {
    ids,
    free: [...currentFree].sort(),
    prices: Object.fromEntries(ids.map((mid) => [mid, currentPrices[mid]])),
    names: Object.fromEntries(ids.map((mid) => [mid, currentNames[mid]])),
    releases: Object.fromEntries(ids.map((mid) => [mid, currentReleases[mid]])),
  };
}

async function check(env) {
  const response = await fetch(MODELS_URL, {
    headers: { "User-Agent": "opencode-go-watch/1.0" },
  });
  if (!response.ok) {
    throw new Error(`models fetch failed: ${response.status}`);
  }
  const payload = await response.json();
  const data = payload.data ?? [];

  const currentPrices = {};
  const currentNames = {};
  const currentReleases = {};
  for (const model of data) {
    const mid = model.id;
    currentPrices[mid] = priceOf(model);
    currentNames[mid] = model.name ?? mid;
    currentReleases[mid] = model.release_date ?? null;
  }

  const currentIds = new Set(Object.keys(currentPrices));
  const currentFree = new Set(
    [...currentIds].filter((mid) => isFree(currentPrices[mid])),
  );

  const old = (await env.STATE.get(STATE_KEY, { type: "json" })) ?? {};
  if (!Array.isArray(old.ids)) {
    await env.STATE.put(
      STATE_KEY,
      JSON.stringify(
        makeState(currentIds, currentFree, currentPrices, currentNames, currentReleases),
      ),
    );
    return 0;
  }

  const oldPrices = old.prices ?? {};
  const oldIds = new Set(old.ids);
  const oldFree = new Set(old.free ?? []);
  const oldNames =
    old.names && typeof old.names === "object" && !Array.isArray(old.names)
      ? old.names
      : null;
  const oldReleases =
    old.releases && typeof old.releases === "object" && !Array.isArray(old.releases)
      ? old.releases
      : {};

  const added = new Set([...currentIds].filter((mid) => !oldIds.has(mid)));
  const removed = new Set([...oldIds].filter((mid) => !currentIds.has(mid)));
  const becameFree = new Set(
    [...currentFree].filter((mid) => oldIds.has(mid) && !oldFree.has(mid)),
  );
  const stoppedFree = new Set(
    [...oldFree].filter((mid) => currentIds.has(mid) && !currentFree.has(mid)),
  );

  const priceChanged = [];
  for (const mid of currentIds) {
    if (!oldIds.has(mid)) {
      continue;
    }
    const oldPrice = oldPrices[mid];
    const newPrice = currentPrices[mid];
    if (
      Array.isArray(oldPrice) &&
      newPrice !== null &&
      (oldPrice[0] !== newPrice[0] || oldPrice[1] !== newPrice[1])
    ) {
      priceChanged.push(mid);
    }
  }

  const updated = [];
  if (oldNames !== null) {
    for (const mid of currentIds) {
      if (!oldIds.has(mid)) {
        continue;
      }
      const oldName = oldNames[mid];
      const newName = currentNames[mid];
      const oldRelease = oldReleases[mid];
      const newRelease = currentReleases[mid];
      const nameChanged = oldName !== undefined && oldName !== null && oldName !== newName;
      const releaseChanged =
        oldRelease !== undefined && oldRelease !== null && oldRelease !== newRelease;
      if (nameChanged || releaseChanged) {
        updated.push(mid);
      }
    }
  }

  const freeReplaced = {};
  for (const oldId of [...removed]) {
    if (!oldId.endsWith("-free")) {
      continue;
    }
    const base = oldId.slice(0, -"-free".length);
    if (added.has(base)) {
      freeReplaced[base] = oldId;
      added.delete(base);
      removed.delete(oldId);
    }
  }

  const rows = [];
  const addRow = (status, mid, name, price, key) => {
    rows.push({ status, mid, name, price, key });
  };

  for (const mid of added) {
    const price = currentPrices[mid];
    addRow("новая", mid, currentNames[mid], priceText(price), priceKey(price));
  }
  for (const mid of removed) {
    const price = Array.isArray(oldPrices[mid]) ? oldPrices[mid] : null;
    const name = oldNames ? (oldNames[mid] ?? "") : "";
    addRow("убрана", mid, name, priceText(price), priceKey(price));
  }
  for (const mid of becameFree) {
    const price = currentPrices[mid];
    addRow("стала бесплатной", mid, currentNames[mid], priceText(price), priceKey(price));
  }
  for (const mid of stoppedFree) {
    const price = currentPrices[mid];
    addRow(
      "перестала быть бесплатной",
      mid,
      currentNames[mid],
      priceText(price),
      priceKey(price),
    );
  }
  for (const mid of priceChanged) {
    const oldPrice = oldPrices[mid];
    const newPrice = currentPrices[mid];
    addRow(
      "цена изменилась",
      mid,
      currentNames[mid],
      `${priceText(oldPrice)} -> ${priceText(newPrice)}`,
      priceKey(newPrice),
    );
  }
  for (const mid of updated) {
    const price = currentPrices[mid];
    addRow("обновлена", mid, currentNames[mid], priceText(price), priceKey(price));
  }
  for (const mid of Object.keys(freeReplaced)) {
    const price = currentPrices[mid];
    addRow(
      "перестала быть бесплатной",
      mid,
      currentNames[mid],
      priceText(price),
      priceKey(price),
    );
  }

  rows.sort((a, b) => {
    const sumDiff = a.key[0] + a.key[1] - (b.key[0] + b.key[1]);
    if (sumDiff !== 0 && !Number.isNaN(sumDiff)) {
      return sumDiff;
    }
    const inputDiff = a.key[0] - b.key[0];
    if (inputDiff !== 0 && !Number.isNaN(inputDiff)) {
      return inputDiff;
    }
    return a.mid.localeCompare(b.mid);
  });

  if (rows.length > 0) {
    const text = buildMessage(rows);
    const telegram = await fetch(
      `https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chat_id: env.TELEGRAM_CHAT_ID,
          text,
          parse_mode: "HTML",
        }),
      },
    );
    if (!telegram.ok) {
      const body = await telegram.text();
      throw new Error(`telegram send failed: ${telegram.status} ${body}`);
    }
  }

  await env.STATE.put(
    STATE_KEY,
    JSON.stringify(
      makeState(currentIds, currentFree, currentPrices, currentNames, currentReleases),
    ),
  );
  return rows.length;
}

export default {
  async scheduled(controller, env, ctx) {
    await check(env);
  },
  async fetch(request, env, ctx) {
    return new Response("opencode-go-watch\n", { status: 200 });
  },
};
