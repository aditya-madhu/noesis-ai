export const workspace = new URLSearchParams(location.search).get("workspace") || "";
export function apiURL(path: string) {
  const url = new URL(path, location.origin);
  if (workspace) url.searchParams.set("workspace", workspace);
  return url.pathname + url.search;
}
