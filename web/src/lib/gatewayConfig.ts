/// <reference types="vite/client" />

export const DEFAULT_GATEWAY_URL = "https://karldemoprojects.karlmagus.workers.dev";

export function resolveGatewayUrl(): string {
  if (typeof window !== "undefined") {
    const param = new URLSearchParams(window.location.search).get("gateway");
    if (param && /^https?:\/\//i.test(param.trim())) {
      return param.trim().replace(/\/+$/, "");
    }
  }
  const envUrl = (import.meta.env.VITE_AI_GATEWAY_URL as string | undefined) || "";
  return (envUrl.trim() || DEFAULT_GATEWAY_URL).replace(/\/+$/, "");
}
