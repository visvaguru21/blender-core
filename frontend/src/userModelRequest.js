import { apiFetch } from "./api.js";

export async function userModelRequest(action, payload, fetcher = apiFetch) {
  const response = await fetcher(`/api/user-model/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw Error(`Invalid user model response (HTTP ${response.status})`);
  }
  if (!response.ok) throw Error(data.error || `HTTP ${response.status}`);
  return data;
}

export async function fileToBase64(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const chunkSize = 0x8000;
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + chunkSize));
  }
  return btoa(binary);
}

