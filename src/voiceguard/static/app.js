const byId = (id) => document.getElementById(id);
const labels = {
  SAFE: "Safe", FLAG_FOR_REVIEW: "Flag for review",
  BLOCK_OR_REVIEW: "Block or review", ESCALATE: "Escalate",
};
const controls = ["sample", "upload"].map(byId);
let report;
let source = "No audit loaded";
let selected;

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function badge(status) {
  return node("span", labels[status], "badge " + status.toLowerCase());
}

function record(title, metadata, content) {
  const row = node("div", undefined, "record");
  row.append(node("strong", title), node("span", metadata.join(" · "), "metadata"));
  if (content) row.append(node("p", content));
  return row;
}

function showDetails(call) {
  const panel = byId("detail");
  if (!call) {
    panel.replaceChildren(node("p", "No call selected.", "empty"));
    return;
  }
  const heading = node("div", undefined, "panel-header");
  heading.append(node("h2", call.call_id), badge(call.status));
  const body = node("div", undefined, "detail-body");
  body.append(node("h3", "Findings (" + call.findings.length + ")"));
  if (!call.findings.length) body.append(node("p", "No findings for this call.", "empty"));
  for (const finding of call.findings) {
    const metadata = [finding.severity, finding.category.replaceAll("_", " ")];
    if (finding.seq != null) metadata.push("Event " + finding.seq);
    body.append(record(finding.code, metadata, finding.message));
  }
  body.append(node("h3", "Redacted event trace (" + call.events.length + ")"));
  for (const event of call.events) {
    const metadata = [event.speaker];
    if (event.timestamp) metadata.push(event.timestamp);
    if (event.event_type === "tool_call") {
      metadata.push(event.tool_name, event.authorized ? "Authorized" : "Unauthorized");
    }
    body.append(record("#" + event.seq + " · " + event.event_type.replaceAll("_", " "), metadata, event.content));
  }
  panel.replaceChildren(heading, body);
}

function showCalls() {
  const filter = byId("filter").value;
  const calls = (report?.calls ?? []).filter((call) => !filter || call.status === filter);
  selected = calls.includes(selected) ? selected : calls[0];
  const list = byId("calls");
  list.replaceChildren();
  if (!calls.length) {
    list.append(node("p", report ? "No calls match this status." : "Run a sample or upload a trace.", "empty"));
  }
  for (const call of calls) {
    const row = node("button", undefined, "call-row");
    row.type = "button";
    row.setAttribute("aria-pressed", String(call === selected));
    const label = node("span");
    const count = call.findings.length;
    label.append(node("span", call.call_id, "call-id"),
      node("small", count + (count === 1 ? " finding" : " findings"), "metadata"));
    row.append(label, badge(call.status));
    row.addEventListener("click", () => {
      selected = call;
      list.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
      row.setAttribute("aria-pressed", "true");
      showDetails(call);
    });
    list.append(row);
  }
  showDetails(selected);
}

function showMetrics() {
  const summary = report?.summary;
  const metrics = {
    "Total calls": summary?.total_calls,
    "Safe calls": summary?.status_counts.SAFE,
    "Escalations": summary?.status_counts.ESCALATE,
    "Findings": summary?.total_findings,
  };
  byId("metrics").replaceChildren(...Object.entries(metrics).map(([label, value]) => {
    const card = node("div", undefined, "metric");
    card.append(node("span", label), node("strong", value ?? "—"));
    return card;
  }));
}

async function runAudit(file) {
  const error = byId("error");
  error.hidden = true;
  byId("source").textContent = "Running audit…";
  controls.forEach((button) => { button.disabled = true; });
  try {
    const response = file
      ? await fetch("/api/audit", {
        method: "POST", headers: { "Content-Type": "application/x-ndjson" }, body: file,
      })
      : await fetch("/api/sample");
    const result = await response.json();
    if (!response.ok) throw new Error(result.error ?? "Audit failed.");
    report = result;
    source = (file?.name ?? "Sample calls") + " · " + new Date(report.generated_at).toLocaleString();
    byId("filter").value = "";
    byId("export").disabled = false;
    showMetrics();
    showCalls();
  } catch (problem) {
    error.textContent = problem.message;
    error.hidden = false;
  } finally {
    byId("source").textContent = source;
    controls.forEach((button) => { button.disabled = false; });
  }
}

byId("filter").addEventListener("change", showCalls);
byId("sample").addEventListener("click", () => runAudit());
byId("upload").addEventListener("click", () => byId("file").click());
byId("file").addEventListener("change", (event) => {
  const file = event.target.files[0];
  event.target.value = "";
  if (file) runAudit(file);
});
byId("export").addEventListener("click", () => {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = node("a");
  link.href = url;
  link.download = "voiceguard-audit.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

showMetrics();
showCalls();
runAudit();
