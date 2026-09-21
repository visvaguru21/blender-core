import { apiFetch } from "./api.js";
export async function modelingRequest(action, payload, fetcher = apiFetch) {
  const response = await fetcher(`/api/modeling/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error(
      `Invalid server response (HTTP ${response.status}); refresh the scene before retrying a mutation.`,
    );
  }
  if (!response.ok) throw Error(data.error || `HTTP ${response.status}`);
  return data;
}
