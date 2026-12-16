const $ = (id) => document.getElementById(id);
const names = {
  "invoice-en.png": "English invoice",
  "invoice-hi.png": "Hindi invoice",
  "challan-hi-en.jpg": "Mixed challan",
  "invoice-hi-en.jpg": "English + Hindi",
  "invoice-handwritten-en.jpg": "Handwritten English"
};
let results = [],
  index = 0,
  sample = "",
  currentFile = null,
  url = null,
  scale = 1,
  jsonMode = false,
  dirty = false;
function add(root, tag, text, cls) {
  const el = document.createElement(tag);
  el.textContent = text ?? "";
  if (cls) el.className = cls;
  root.append(el);
  return el;
}
function tell(text, warn = false) {
  $("message").textContent = text;
  $("message").classList.toggle("alert", warn);
}
async function api(path, options) {
  if (window.exampleApi) return window.exampleApi(path, options);
  const response = await fetch("/api/" + path, options);
  const value = await response.json();
  if (!response.ok)
    throw new Error(
      typeof value.detail === "string"
        ? value.detail
        : "Check labels, dates and amount formats.",
    );
  return value;
}
const storageKey = "indic-invoice-parser.preset.v1";
let settings = { fields: "", include_other: false },
  updating = false;
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (typeof saved?.fields === "string") settings = saved;
} catch {
  /* Storage may be unavailable in a private browser. */
}

function setPanel(open) {
  const panel = $("presetPanel");
  panel.hidden = !open;
  if (open) panel.showModal();
  else panel.close();
  $("presetToggle").setAttribute("aria-expanded", String(open));
}
function singleField(name) {
  return (
    !settings.include_other &&
    settings.fields.trim() === name &&
    !window.exampleApi
  );
}
function showSettings() {
  $("preset").value = settings.fields;
  $("extras").checked = settings.include_other;
  const count = settings.fields.split(/[,\n]/).filter((k) => k.trim()).length;
  $("scope").disabled = !!count;
  if (count) $("scope").value = "full";
  $("scope").title = count
    ? "Reset to automatic fields to use Quick summary"
    : "Quick summary skips line items and other details";
  $("presetText").textContent = singleField("invoice_number")
    ? "Invoice number only"
    : singleField("total")
      ? "Invoice total only"
      : count
      ? count +
        (count === 1 ? " field" : " fields") +
        (settings.include_other ? " + others" : "")
      : "Automatic fields";
}
showSettings();
$("presetToggle").onclick = () => setPanel($("presetPanel").hidden);
$("headerShortcut").hidden = !!window.exampleApi;
$("headerPreset").onclick = () => {
  $("preset").value = "invoice_number";
  $("extras").checked = false;
  $("preset").focus();
};
$("totalPreset").onclick = () => {
  $("preset").value = "total";
  $("extras").checked = false;
  $("preset").focus();
};
$("template").onclick = () => {
  $("preset").value =
    "invoice_number, invoice_date, vendor_name, buyer_name, gstin, buyer_gstin, items, subtotal, cgst, sgst, igst, total";
  $("preset").focus();
};

// Restore the unselected fields and fold visible corrections back into their
// source keys. An unfilled preset placeholder never creates a new source field.
function fullDocument(row) {
  if (!row.sources || !row.document) return row.document;
  const data = { ...row.full };
  for (const [target, source] of Object.entries(row.sources)) {
    if (!Object.hasOwn(row.document, target)) delete data[source];
    else data[source] = row.document[target];
  }
  for (const [key, value] of Object.entries(row.document)) {
    if (!Object.hasOwn(row.sources, key) && value !== null) {
      if (Object.hasOwn(data, key))
        throw new Error(
          "Rename the new field to avoid replacing a hidden field: " + key,
        );
      data[key] = value;
    }
  }
  return data;
}

async function configure(next, remember = true) {
  if (updating) return false;
  updating = true;
  $("presetError").hidden = true;
  $("form").inert = true;
  $("presetPanel").inert = true;
  try {
    const documents = results.map(fullDocument);
    const response = await api("preset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...next, documents }),
    });
    settings = response.keys.length
      ? next
      : { fields: "", include_other: false };
    response.rows.forEach((view, i) => {
      if (!view) return;
      const row = results[i];
      row.full = documents[i];
      if (row.handwritten)
        view.issues.unshift(
          "Handwriting mode. Check handwritten text and digits.",
        );
      Object.assign(row, view);
    });
    showSettings();
    if (remember) {
      setPanel(false);
      try {
        if (settings.fields)
          localStorage.setItem(storageKey, JSON.stringify(settings));
        else localStorage.removeItem(storageKey);
      } catch {
        $("presetError").textContent =
          "Applied for this tab. Browser storage is unavailable.";
        $("presetError").hidden = false;
        setPanel(true);
      }
    }
    draw();
    return true;
  } catch (e) {
    $("presetError").textContent = e.message;
    $("presetError").hidden = false;
    setPanel(true);
    return false;
  } finally {
    $("form").inert = false;
    $("presetPanel").inert = false;
    updating = false;
  }
}
function applyDraft() {
  return configure({
    fields: $("preset").value.trim(),
    include_other: $("extras").checked,
  });
}
$("applyPreset").onclick = applyDraft;
$("clearPreset").onclick = () =>
  configure({ fields: "", include_other: false });

function preview() {
  if (url) URL.revokeObjectURL(url);
  const panel = $("paper");
  panel.replaceChildren();
  scale = 1;
  $("fit").textContent = "Fit";
  const f = currentFile;
  const photo = !!f && /\.(png|jpe?g|webp|tiff?)$/i.test(f.name);
  $("orientation").hidden = !photo;
  $("fileHint").hidden = photo;
  $("name").textContent = f ? f.name : sample;
  for (const key of ["plus", "minus", "fit"])
    $(key).hidden = !!(f && !/\.(png|jpe?g|webp)$/i.test(f.name));
  if (!f || /\.(png|jpe?g|webp)$/i.test(f.name)) {
    const img = add(panel, "img");
    img.src = f
      ? (url = URL.createObjectURL(f))
      : (demo ? "./examples/" : "/api/example/") + sample;
    img.alt = "Source document";
  } else if (/\.pdf$/i.test(f.name)) {
    const pdf = add(panel, "iframe");
    pdf.title = "Original PDF";
    pdf.src = url = URL.createObjectURL(f);
  } else
    add(
      panel,
      "p",
      "Open the original file in your document viewer to compare fields.",
    );
  for (const b of $("samples").children)
    b.setAttribute("aria-pressed", b.dataset.name === sample);
}
async function showRotation(angle) {
  const img = $("paper").querySelector("img");
  if (!img || !angle) return;
  try {
    await img.decode();
    if (!img.isConnected) return;
    const factor = Math.min(
      1,
      2800 / Math.max(img.naturalWidth, img.naturalHeight),
    );
    const w = Math.round(img.naturalWidth * factor);
    const h = Math.round(img.naturalHeight * factor);
    const canvas = document.createElement("canvas");
    canvas.width = Math.abs(angle) === 90 ? h : w;
    canvas.height = Math.abs(angle) === 90 ? w : h;
    const ctx = canvas.getContext("2d");
    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.rotate((-angle * Math.PI) / 180);
    ctx.drawImage(img, -w / 2, -h / 2, w, h);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve));
    if (!img.isConnected || !blob) return;
    URL.revokeObjectURL(url);
    img.src = url = URL.createObjectURL(blob);
    zoom(0);
  } catch {
    // The original preview stays usable if the browser cannot render this photo.
  }
}
$("orientation").onchange = () => {
  preview();
  const setting = $("orientation").value;
  showRotation(setting === "auto" ? results[0]?.rotation : Number(setting));
  tell(
    "Run again to read with this orientation. Current fields are unchanged.",
    true,
  );
};
function zoom(delta) {
  const img = $("paper").querySelector("img");
  if (!img) return;
  if (delta && scale === 1) img.dataset.fit = img.clientWidth;
  scale = delta ? Math.min(3, Math.max(0.5, scale + delta)) : 1;
  img.style.maxWidth = scale === 1 ? "100%" : "none";
  img.style.maxHeight = scale === 1 ? "100%" : "none";
  $("fit").textContent = scale === 1 ? "Fit" : Math.round(scale * 100) + "%";
  img.style.width =
    scale === 1 ? "auto" : scale * Number(img.dataset.fit) + "px";
}
$("plus").onclick = () => zoom(0.25);
$("minus").onclick = () => zoom(-0.25);
$("fit").onclick = () => zoom(0);
function edit() {
  results[index].pending = true;
  $("form")
    .querySelectorAll(".mismatch")
    .forEach((node) => {
      node.classList.remove("mismatch");
      node.removeAttribute("title");
    });
  dirty = true;
  tell("Edited locally. Check the fields before downloading.", true);
}
function action(root, text, title, fn) {
  const b = add(root, "button", text, "small-action");
  b.title = title;
  b.setAttribute("aria-label", title);
  b.onclick = () => {
    fn();
    edit();
    draw();
  };
  return b;
}
function nextName(keys, base) {
  let name = base;
  for (let n = 2; keys.includes(name); n++) name = base + "_" + n;
  return name;
}
function rename(obj, before, after) {
  const entries = Object.entries(obj).map(([k, v]) => [
    k === before ? after : k,
    v,
  ]);
  for (const key of Object.keys(obj)) delete obj[key];
  for (const [key, value] of entries)
    Object.defineProperty(obj, key, {
      value,
      enumerable: true,
      writable: true,
      configurable: true,
    });
}
function nameBox(root, key, keys, targets, kind) {
  const el = add(root, "input", "", "name-input");
  el.value = key;
  el.title = "Rename " + kind;
  el.setAttribute("aria-label", "Rename " + kind + " " + key);
  el.onchange = () => {
    const name = el.value
      .trim()
      .normalize("NFC")
      .replace(/([A-Z]+)([A-Z][a-z])/g, "$1_$2")
      .replace(/([a-z0-9])([A-Z])/g, "$1_$2")
      .toLowerCase()
      .replace(/[^\p{L}\p{N}\p{M}]+/gu, "_")
      .replace(/^_|_$/g, "");
    el.value = name;
    if (name === key) return;
    if (
      !name ||
      keys.includes(name) ||
      name === "__proto__" ||
      name.length > 512
    ) {
      el.value = key;
      tell("Use a unique, non-empty label of up to 512 characters.", true);
      return;
    }
    for (const target of targets) rename(target, key, name);
    edit();
    draw();
  };
  el.onkeydown = (e) => {
    if (e.key === "Enter") el.blur();
  };
  return el;
}
function valueBox(root, record, key, label) {
  const v = Object.hasOwn(record, key) ? record[key] : null;
  const el = add(
    root,
    typeof v === "string" && v.length > 45 ? "textarea" : "input",
  );
  el.value = v ?? "";
  el.placeholder = "Unclear or blank";
  el.setAttribute("aria-label", label);
  if (el.tagName === "TEXTAREA")
    el.rows = Math.min(6, Math.ceil(v.length / 38) + 1);
  el.oninput = () => {
    const text = el.value;
    const num =
      typeof v === "number" &&
      /^-?(0|[1-9]\d*)(\.\d+)?$/.test(text) &&
      Number.isFinite(Number(text));
    Object.defineProperty(record, key, {
      value: text === "" ? null : num ? Number(text) : text,
      writable: true,
      enumerable: true,
      configurable: true,
    });
    edit();
  };
}
function controls(form, doc) {
  const bar = add(form, "div", "", "row toolbar");
  const title = add(bar, "h2", "Extracted fields");
  add(title, "span", Object.keys(doc).length, "count");
  const actions = add(bar, "div", "", "tabs");
  action(actions, "+ Field", "Add field", () => {
    const k = nextName(Object.keys(doc), "new_field");
    doc[k] = null;
  });
  action(actions, "+ Table", "Add table", () => {
    doc[nextName(Object.keys(doc), "new_table")] = [{ column_1: null }];
  });
  const report = results[index];
  const changed = new Set(
    sample && !dirty && !report.edited && !settings.fields
      ? report.mismatches
      : [],
  );
  const mark = (node, key) => {
    if (changed.has(key)) {
      node.classList.add("mismatch");
      node.title =
        "Key or value differs from the exact reference. Check formatting and content.";
    }
  };
  const detail = add(form, "div", "", "grid");
  const keys = Object.keys(doc);
  for (const [key, value] of Object.entries(doc)) {
    if (Array.isArray(value)) continue;
    const root = add(detail, "div", "", "field");
    if (typeof value === "string" && value.length > 45)
      root.classList.add("wide");
    const top = add(root, "div", "", "label-row");
    nameBox(top, key, keys, [doc], "field");
    action(top, "×", "Remove " + key, () => delete doc[key]);
    valueBox(root, doc, key, key);
    mark(root, key);
  }
  for (const [title, rows] of Object.entries(doc)) {
    if (!Array.isArray(rows)) continue;
    const line = add(form, "div", "", "label-row table-title");
    nameBox(line, title, keys, [doc], "table");
    action(line, "×", "Remove table " + title, () => delete doc[title]);
    const columns = [...new Set(rows.flatMap((row) => Object.keys(row)))];
    const wrap = add(form, "div", "", "table-wrap");
    const table = add(wrap, "table");
    const header = add(add(table, "thead"), "tr");
    for (const name of columns) {
      const cell = add(header, "th");
      const head = add(cell, "div", "", "label-row");
      nameBox(head, name, columns, rows, "column");
      action(head, "×", "Remove column " + name, () =>
        rows.forEach((row) => delete row[name]),
      );
    }
    add(header, "th");
    const body = add(table, "tbody");
    rows.forEach((record, i) => {
      const tr = add(body, "tr");
      for (const col of columns) {
        const cell = add(tr, "td");
        valueBox(cell, record, col, title + " " + (i + 1) + " " + col);
        mark(cell, title + "[" + i + "]." + col);
      }
      action(add(tr, "td"), "×", "Remove row " + (i + 1), () =>
        rows.splice(i, 1),
      );
    });
    const tools = add(form, "div", "", "tabs");
    action(tools, "+ Row", "Add row to " + title, () =>
      rows.push(
        Object.fromEntries(
          (columns.length ? columns : ["column_1"]).map((k) => [k, null]),
        ),
      ),
    );
    action(tools, "+ Column", "Add column to " + title, () => {
      if (!rows.length) rows.push({});
      const name = nextName(columns, "new_column");
      for (const row of rows) row[name] = null;
    });
  }
}
function draw() {
  const r = results[index],
    doc = r?.document;
  $("openArea").hidden =
    !doc ||
    demo ||
    !currentFile ||
    !/\.(png|jpe?g|webp)$/i.test(currentFile.name);
  $("form").replaceChildren();
  $("raw").textContent = "";
  $("timing").textContent = "";
  $("csv").disabled = $("verify").disabled = $("save").disabled = !doc;
  $("form").hidden = jsonMode || !doc;
  $("raw").hidden = !jsonMode && !!doc;
  $("fields").setAttribute("aria-pressed", !jsonMode);
  $("json").setAttribute("aria-pressed", jsonMode);
  $("label").disabled =
    !doc ||
    !!(currentFile && !/\.(png|jpe?g|webp|tiff?)$/i.test(currentFile.name));
  if (!r) {
    tell("");
    return;
  }
  $("timing").textContent =
    r.seconds +
    "s  ·  " +
    (sample ? "Saved example" : r.summary ? "Quick summary" : "Live run") +
    (r.edited ? " · Edited" : "");
  const diff =
    !settings.fields &&
    !r.edited &&
    r.expected &&
    r.matching_values !== undefined
      ? r.matching_values +
        " of " +
        r.expected +
        (demo
          ? (r.mismatches?.length ? " values found. Check highlighted differences against the original." : " values match the reference.")
          : " reference values found. Verify the field names.")
      : "";
  const conflict = r.total_check?.message;
  const warnings = [
    ...new Set(
      [conflict, r.identifier_warning, ...r.issues, diff].filter(Boolean),
    ),
  ];
  if (r.summary)
    warnings.unshift("Summary only. Select Full document and run again for line items and other details.");
  if (
    r.orientation_uncertain &&
    !warnings.some((w) => w.includes("orientation"))
  )
    warnings.unshift("Check photo orientation and run again if needed.");
  if (r.repaired_id && !warnings.some((s) => s.includes("leading-zero")))
    warnings.unshift("Recovered a leading-zero identifier. Verify its digits.");
  else if (r.partial_table) {
    if (!warnings.some((s) => s.includes("Partial table")))
      warnings.unshift(
        "Partial table recovered. More rows or totals may be missing. Check the original before exporting.",
      );
  } else if (
    r.recovered &&
    !r.repaired_id &&
    !warnings.some((s) => s.includes("closing brace"))
  )
    warnings.unshift(
      "Partial model output recovered. Verify every field before export.",
    );
  tell(
    dirty
      ? "Unsaved changes. Check edits before exporting."
      : warnings.join("\n") ||
          "No consistency issues found. Verify the text against the original.",
    dirty ||
      !!r.recovered ||
      !!conflict ||
      !!r.identifier_warning ||
      !!r.orientation_uncertain ||
      r.issues.length > 0 ||
      !!(sample && diff && r.mismatches?.length),
  );
  $("raw").textContent = doc ? JSON.stringify(doc, null, 2) : r.raw;
  if (!doc && !jsonMode) {
    $("form").hidden = false;
    const start = add($("form"), "button", "Enter fields manually");
    start.onclick = () => {
      r.document = { new_field: null };
      edit();
      draw();
    };
    return;
  }
  if (jsonMode) return;
  controls($("form"), doc);
}
async function display(rows) {
  $("results").scrollTop = 0;
  results = structuredClone(rows);
  index = 0;
  dirty = false;
  $("page").hidden = rows.length <= 1;
  $("page").replaceChildren();
  rows.forEach(
    (_, i) => (add($("page"), "option", "Page " + (i + 1)).value = i),
  );
  if (rows.length && settings.fields) {
    if (await configure(settings, false)) return;
    $("form").replaceChildren();
    $("raw").textContent = "";
    for (const id of ["save", "label", "verify", "csv"]) $(id).disabled = true;
    tell("Could not apply the preset. Check the field settings.", true);
    return;
  }
  draw();
}
$("page").onchange = () => {
  index = Number($("page").value);
  dirty = !!results[index].pending;
  draw();
};
$("fields").onclick = () => {
  jsonMode = false;
  draw();
};
$("json").onclick = () => {
  jsonMode = true;
  draw();
};
async function validate() {
  const r = results[index];
  try {
    if (!Object.keys(r.document).length)
      throw new Error("Add at least one field or table.");
    const check = await api("check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(r.document),
    });
    Object.assign(r, check);
    r.edited = r.edited || dirty;
    r.pending = dirty = false;
    draw();
    return check.document;
  } catch (e) {
    tell(e.message, true);
  }
}

$("verify").onclick = validate;
function csv(doc) {
  const rows = [["Section", "Row", "Field", "Value"]];
  for (const [name, v] of Object.entries(doc)) {
    if (Array.isArray(v))
      v.forEach((record, i) =>
        Object.entries(record).forEach(([k, value]) =>
          rows.push([name, i + 1, k, value]),
        ),
      );
    else rows.push(["", "", name, v]);
  }
  const quote = (value) => {
    let text = String(value ?? "");
    if (typeof value === "string" && /^[\s]*[=+@-]/.test(text))
      text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  };
  return "\ufeff" + rows.map((row) => row.map(quote).join(",")).join("\r\n");
}
$("label").onclick = () => download("jsonl");
$("save").onclick = () => download("json");
$("csv").onclick = () => download("csv");
async function download(type) {
  const doc = await validate();
  if (!doc) return;
  const a = document.createElement("a");
  a.download =
    type === "jsonl"
      ? (currentFile?.name ?? sample) + ".jsonl"
      : "indic-invoice-parser-page-" + (index + 1) + "." + type;
  a.href = URL.createObjectURL(
    new Blob(
      [
        type === "csv"
          ? csv(doc)
          : type === "jsonl"
            ? JSON.stringify({
                image: currentFile?.name ?? sample,
                label: doc,
                handwritten: results[index].handwritten ?? false,
              }) + "\n"
            : JSON.stringify(doc, null, 2),
      ],
      {
        type:
          type === "csv"
            ? "text/csv"
            : type === "jsonl"
              ? "application/jsonl"
              : "application/json",
      },
    ),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
let running = false,
  demo = Boolean(window.exampleApi);
async function run(file) {
  if (demo || running || updating || !file) return;
  $("modelName").hidden = $("comparison").hidden = true;
  if (!$("presetPanel").hidden && !(await applyDraft())) return;
  if (file.size > 15 * 1024 * 1024) {
    tell("Use a file under 15 MiB.", true);
    return;
  }
  running = true;
  $("right").setAttribute("aria-busy", "true");
  $("scope").disabled = $("pageLanguage").disabled = true;
  $("handwriting").disabled = true;
  $("orientation").disabled = true;
  if (currentFile !== file) {
    $("orientation").value = "auto";
    $("orientation").options[0].text = "Auto rotate";
  }
  $("presetToggle").disabled = true;
  sample = "";
  currentFile = file;
  preview();
  display([]);
  $("rerun").disabled = $("upload").disabled = true;
  tell(
    "Reading document locally… The first run may need to download model weights.",
  );
  try {
    const body = new FormData();
    body.append("file", file);
    if (singleField("invoice_number")) body.append("fields", "invoice_number");
    if (singleField("total")) body.append("fields", "total");
    const handwritten = $("handwriting").checked;
    const options = new URLSearchParams({
      handwritten,
      orientation: $("orientation").value,
      invoice_total_only: singleField("total"),
      summary: $("scope").value === "summary" && !settings.fields.trim(),
      language: $("pageLanguage").value,
    });
    const records = await api("extract?" + options, {
      method: "POST",
      body,
    });
    const angle = records[0]?.rotation || 0;
    $("orientation").options[0].text =
      $("orientation").value === "auto" && angle
        ? "Auto · " +
          (angle === 180 ? "180°" : angle === 90 ? "90° left" : "90° right")
        : "Auto rotate";
    await showRotation(angle);
    await display(records.map((r) => ({ ...r, handwritten })));
  } catch (e) {
    tell(e.message, true);
  } finally {
    running = false;
    $("right").removeAttribute("aria-busy");
    $("scope").disabled = !!settings.fields.trim();
    $("pageLanguage").disabled = false;
    $("handwriting").disabled = false;
    $("orientation").disabled = false;
    $("presetToggle").disabled = false;
    $("rerun").disabled = $("upload").disabled = false;
  }
}
$("upload").onclick = () => $("file").click();
$("file").onchange = () => {
  run($("file").files[0]);
  $("file").value = "";
};
$("left").ondragover = (e) => e.preventDefault();
$("left").ondrop = (e) => {
  e.preventDefault();
  run(e.dataTransfer.files[0]);
};
$("rerun").onclick = async () => {
  if (currentFile) return run(currentFile);
  const r = await fetch("/api/example/" + sample);
  run(new File([await r.blob()], sample));
};
display([]);
api("examples")
  .then((data) => {
    demo = Boolean(data.demo);
    for (const [code, name] of Object.entries(data.region_languages ?? {}).sort(
      (a, b) => a[1].localeCompare(b[1]),
    ))
      for (const id of ["areaLanguage", "pageLanguage"])
        add($(id), "option", name).value = code;
    if (demo) {
      for (const id of ["upload", "file", "rerun", "label"])
        $(id).hidden = true;
      $("scope").hidden = $("pageLanguage").hidden = true;
      $("handwriting").parentElement.hidden = true;
      $("runtime").title = "Public demo with saved predictions";
      document.querySelector(".intro p").textContent =
        "Explore saved predictions on synthetic invoices and a delivery challan.";
      document.querySelector("#left .foot span").textContent =
        "Synthetic document · Saved model output";
      document.querySelector(".hint").textContent =
        "Saved predictions only. Edits and exports stay in your browser. Check every value before use.";
    }
    $("runtime").textContent = data.runtime;
    let tuned = false;
    if (data.alternative) {

      const switchModel = (next) => {
        if (updating || running || tuned === next) return;
        if (dirty && !confirm("Discard unsaved edits and switch predictions?"))
          return;
        dirty = false;
        tuned = next;
        $("baseView").setAttribute("aria-pressed", !tuned);
        $("tunedView").setAttribute("aria-pressed", tuned);
        [...$("samples").children]
          .find((btn) => btn.dataset.name === sample)
          ?.click();
      };
      $("baseView").onclick = () => switchModel(false);
      $("tunedView").onclick = () => switchModel(true);
    }
    for (const row of data.rows) {
      const b = add($("samples"), "button", names[row.image] || row.image);
      b.dataset.name = row.image;
      b.onclick = () => {
        if (running || updating) return;
        if (dirty && !confirm("Discard unsaved edits and switch documents?")) return;
        currentFile = null;
        $("handwriting").checked = Boolean(row.handwritten);
        $("pageLanguage").value = "";
        sample = row.image;
        preview();
        const other = data.alternative?.find((r) => r.image === sample);
        $("comparison").hidden = !other;
        $("modelName").hidden = !!other;
        $("modelName").textContent = row.model || "";
        const chosen = tuned && other ? other : row;
        display([chosen]);
        $("rerun").disabled = false;
      };
    }
    if (!currentFile) $("samples").firstChild?.click();
  })
  .catch((e) => tell(e.message, true));

const paths = {
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  chart: "M4 4v16h17M9 15v-4m5 4V5m5 10V8",
  upload: "M12 16V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5",
  download: "M12 3v13m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4",
  external: "M6 18 18 6M7 6h11v11",
  chevron: "M6 9l6 6 6-6",
  file: "M5 2h9l5 5v15H5z M13 2v6h6M9 12h6m-6 4h4",
  sliders: "M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zm6 10h4v4h-4z",
  expand: "M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5",
  minus: "M5 12h14",
  plus: "M5 12h14M12 5v14",
  close: "M5 5l14 14M5 19 19 5",
  code: "M8 6l-6 6 6 6m8-12 6 6-6 6M14 3l-4 18",
  list: "M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1",
  refresh: "M20 9A8.5 8.5 0 1 0 20 16M20 3v6h-6",
  check: "M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9M8 12l3 3 5-6",
  info: "M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9M12 11v5M12 8h.01",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m4 5v2",
};
document.querySelectorAll("[data-icon]").forEach((el) => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[el.dataset.icon]);
  svg.append(path);
  el.replaceWith(svg);
});
$("closePreset").onclick = () => setPanel(false);
$("presetPanel").oncancel = () => setPanel(false);
$("expand").onclick = () => {
  const expanded = $("left").classList.toggle("expanded");
  $("expand").setAttribute(
    "aria-label",
    expanded ? "Exit expanded view" : "Expand document",
  );
  zoom(0);
};
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && $("left").classList.contains("expanded"))
    $("expand").click();
});
$("left").addEventListener("dragover", () => $("left").classList.add("drag"));
for (const event of ["dragleave", "drop"])
  $("left").addEventListener(event, () => $("left").classList.remove("drag"));

function viewReport(show) {
  $("reviewNav").setAttribute("aria-pressed", !show);
  $("reportNav").setAttribute("aria-pressed", show);
  $("workspace").hidden = show;
  $("benchmarks").hidden = !show;
}
$("reviewNav").onclick = $("back").onclick = () => viewReport(false);
$("reportNav").onclick = () => viewReport(true);

async function report() {
  try {
    const response = await fetch("./assets/metrics.json");
    if (!response.ok) throw new Error();
    const data = await response.json();
    $("cohort").textContent = "Qwen3-VL 2B · Automatic fields · NVIDIA A10G";
    data.groups.forEach((group, i) => {
      add(
        $("cohortSelect"),
        "option",
        group.cohort + " · " + group.pages + " pages",
      ).value = i;
    });
    function renderGroup() {
      const group = data.groups[$("cohortSelect").value];
      $("metrics").replaceChildren();
      $("quality").replaceChildren();
      for (const run of group.runs) {
        const line = add($("quality"), "div", "", "row");
        add(line, "strong", run.name);
        add(line, "span", run.valid + " / " + group.pages + " usable");
        add(line, "span", run.median_seconds.toFixed(2) + " s median");
      }
      $("limitations").textContent = data.limitations;
      for (const [key, title] of Object.entries({
        normalized_field_f1: "Normalized field F1",
        micro_f1: "Strict field F1",
        value_recall: "Value recall",
      })) {
        const card = add($("metrics"), "section", "", "report");
        add(card, "h2", title);
        for (const run of group.runs) {
          const row = add(card, "div", "", "row");
          add(row, "span", run.name);
          const pct = (100 * run[key]).toFixed(2) + "%";
          add(row, "strong", pct);
          const meter = add(card, "div", "", "meter");
          add(meter, "div").style.width = pct;
        }
      }
    }
    $("cohortSelect").onchange = renderGroup;
    renderGroup();
  } catch {
    $("cohort").textContent = "Benchmark report unavailable.";
  }
}
report();

// Only the selected pixels go to the local reader. Never send the existing value.
function areaReader() {
  const dialog = $("regionPanel"),
    canvas = $("areaCanvas"),
    target = $("areaTarget"),
    language = $("areaLanguage"),
    mode = $("areaMode"),
    read = $("areaRead"),
    notice = $("areaNotice");
  const ctx = canvas.getContext("2d");
  let image, start, rect, destinations, pending, owner;
  function resetSuggestion() {
    $("areaResult").hidden = true;
    $("areaValue").value = "";
    notice.textContent = "";
    read.disabled = !rect || !destinations.length;
  }
  function paint() {
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    if (!rect) return;
    ctx.fillStyle = "#19183a66";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(image, ...rect, ...rect);
    ctx.strokeStyle = "#6045ff";
    ctx.lineWidth = (2 * canvas.width) / canvas.getBoundingClientRect().width;
    ctx.strokeRect(...rect);
  }
  function point(e) {
    const bounds = canvas.getBoundingClientRect();
    return [
      [e.clientX - bounds.left, bounds.width, canvas.width],
      [e.clientY - bounds.top, bounds.height, canvas.height],
    ].map(([pos, size, n]) =>
      Math.round(Math.min(1, Math.max(0, pos / size)) * n),
    );
  }
  $("openArea").onclick = async () => {
    image = $("paper").querySelector("img");
    owner = results[index];
    if (!owner?.document || !image || running || updating) return;
    try {
      await image.decode();
    } catch {
      tell("Unable to open the photo.", true);
      return;
    }
    if (!image.isConnected || owner !== results[index]) return;
    destinations = [];
    target.replaceChildren();
    const insert = (obj, key, label) => {
      const option = add(target, "option", label);
      option.value = String(destinations.length);
      destinations.push([obj, key]);
    };
    for (const [key, value] of Object.entries(owner.document)) {
      if (Array.isArray(value))
        value.forEach((row, i) =>
          Object.keys(row).forEach((col) =>
            insert(row, col, key + " · " + (i + 1) + " · " + col),
          ),
        );
      else insert(owner.document, key, key);
    }
    if (!destinations.length) {
      tell("Add a field first.", true);
      return;
    }
    language.value = $("pageLanguage").value;
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    start = rect = null;
    target.onchange();
    dialog.showModal();
    paint();
  };
  target.onchange = () => {
    const [record, key] = destinations[Number(target.value)];
    const modes = {
      invoice_number: "identifier",
      bill_number: "identifier",
      serial_no: "digits",
      quantity: "quantity",
      qty: "quantity",
      rate: "unit_price",
      unit_price: "unit_price",
    };
    mode.value = Object.hasOwn(modes, key)
      ? modes[key]
      : /total|amount/.test(key)
        ? "amount"
        : /quantity|count/.test(key)
          ? "digits"
          : owner.handwritten
            ? "word"
            : "text";
    resetSuggestion();
    notice.textContent = "Current value · " + (record[key] ?? "Blank");
  };
  language.onchange = mode.onchange = resetSuggestion;
  canvas.onpointerdown = (e) => {
    if (pending || !e.isPrimary || e.button !== 0) return;
    canvas.setPointerCapture(e.pointerId);
    start = point(e);
    rect = null;
    resetSuggestion();
    paint();
  };
  canvas.onpointermove = (e) => {
    if (!start || !e.isPrimary) return;
    const [x, y] = point(e),
      [a, b] = start;
    rect = [Math.min(a, x), Math.min(b, y), Math.abs(x - a), Math.abs(y - b)];
    paint();
  };
  canvas.onpointerup = (e) => {
    if (!start || !e.isPrimary) return;
    canvas.onpointermove(e);
    start = null;
    if (rect[2] < 6 || rect[3] < 6) rect = null;
    resetSuggestion();
    paint();
    if (!rect) notice.textContent = "Drag to select a larger area.";
  };
  canvas.onpointercancel = () => {
    start = rect = null;
    resetSuggestion();
    paint();
  };
  $("closeArea").onclick = () => dialog.close();
  dialog.onclose = () => {
    pending?.abort();
    pending = null;
    target.disabled = mode.disabled = language.disabled = false;
    language.value = "";
    canvas.width = canvas.height = 1;
    image = owner = null;
    destinations = [];
    target.replaceChildren();
    resetSuggestion();
  };
  read.onclick = async () => {
    if (!rect || pending) return;
    const job = (pending = new AbortController());
    const patch = document.createElement("canvas");
    patch.width = rect[2];
    patch.height = rect[3];
    patch
      .getContext("2d")
      .drawImage(image, ...rect, 0, 0, patch.width, patch.height);
    resetSuggestion();
    read.disabled = target.disabled = mode.disabled = language.disabled = true;
    notice.textContent = "Reading selection locally…";
    try {
      const blob = await new Promise((resolve) => patch.toBlob(resolve));
      if (!blob) throw new Error("Select a smaller area.");
      const body = new FormData();
      body.append("file", blob, "selection.png");
      const params = new URLSearchParams({
        mode: mode.value,
        language: language.value,
      });
      const result = await api("region?" + params, {
        method: "POST",
        body,
        signal: job.signal,
      });
      if (pending !== job) return;
      if (!result.value) {
        notice.textContent =
          "Unclear value. Try a tighter selection or enter it manually.";
        return;
      }
      $("areaValue").value = result.value;
      $("areaResult").hidden = false;
      notice.textContent = result.script_mismatch
        ? "The suggested word uses a different script. Check the language hint or type the word manually."
        : result.script_retry
          ? "The first read missed the requested script. Check this second reading carefully."
          : "Compare this suggestion with the original before applying it.";
    } catch (err) {
      if (pending === job) notice.textContent = err.message;
    } finally {
      if (pending === job) {
        pending = null;
        read.disabled =
          target.disabled =
          mode.disabled =
          language.disabled =
            false;
      }
    }
  };
  $("areaApply").onclick = () => {
    if (owner !== results[index] || pending || $("areaResult").hidden) return;
    const [record, key] = destinations[Number(target.value)];
    const value = $("areaValue").value.trim();
    if (!value) return;
    record[key] = value;
    dialog.close();
    edit();
    draw();
  };
}
if ($("regionPanel")) areaReader();
