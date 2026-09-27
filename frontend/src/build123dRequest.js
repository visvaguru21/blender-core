import { apiFetch } from "./api.js";

export async function build123dRequest(action, payload, fetcher = apiFetch) {
  const response = await fetcher(`/api/build123d/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error(`Invalid build123d response (HTTP ${response.status})`);
  }
  if (!response.ok) throw Error(data.error || `HTTP ${response.status}`);
  return data;
}
