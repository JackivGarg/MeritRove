import { isAppRoute, type AppRoute } from "./config/routes";

export type Route = AppRoute;

export function routeFromHash(hash = window.location.hash): Route {
  const value = (hash.replace(/^#\/?/, "").split("?", 1)[0] || "landing");
  if (isAppRoute(value)) return value;
  return "landing";
}

export function hashParams(hash = window.location.hash): URLSearchParams {
  return new URLSearchParams(hash.includes("?") ? hash.slice(hash.indexOf("?") + 1) : "");
}

export function navigate(route: Route, params?: Record<string, string | number | null | undefined>) {
  const query = new URLSearchParams();
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== null && value !== undefined && String(value)) query.set(key, String(value));
  });
  window.location.hash = `/${route}${query.size ? `?${query.toString()}` : ""}`;
}
