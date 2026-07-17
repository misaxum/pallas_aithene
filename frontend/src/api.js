async function handle(resp) {
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = await resp.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return resp.json();
}

export function getHealth() {
  return fetch("/api/health").then(handle);
}

export function getFacets(body, signal) {
  return fetch("/api/facets", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body || {}),
    signal,
  }).then(handle);
}

export function search(body, signal) {
  return fetch("/api/search", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    signal,
  }).then(handle);
}

export function suggestText(q, signal) {
  return fetch(`/api/suggest?q=${encodeURIComponent(q)}`, { signal }).then(handle);
}

export function triggerReindex(options) {
  return fetch("/api/admin/reindex", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(options),
  }).then(handle);
}

export function getReindexStatus() {
  return fetch("/api/admin/reindex/status").then(handle);
}
