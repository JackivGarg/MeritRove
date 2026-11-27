/**
 * Route registry for the product as it exists today.
 *
 * Future product areas should register routes here instead of adding navigation
 * and access rules independently across App, AppShell, and individual pages.
 */

export const ROUTE_IDS = [
  "landing",
  "home",
  "dashboard",
  "community",
  "readiness",
  "missions",
  "hackathons",
  "events",
  "career",
  "career-direction",
  "resume",
  "hiring",
  "profile",
  "company",
  "predefined",
  "custom",
  "prepare",
  "interview",
  "reports",
  "admin"
] as const;

export type AppRoute = (typeof ROUTE_IDS)[number];
export type RouteAccess = "public" | "candidate" | "admin";
export type RouteArea = "public" | "community" | "career" | "future" | "administration";
export type RouteIcon = "home" | "community" | "readiness" | "missions" | "hackathons" | "events" | "career" | "hiring" | "profile" | "admin";

export interface RouteDefinition {
  id: AppRoute;
  label: string;
  access: RouteAccess;
  area: RouteArea;
  showInPrimaryNavigation: boolean;
  icon?: RouteIcon;
}

export const ROUTES: readonly RouteDefinition[] = [
  { id: "landing", label: "Landing", access: "public", area: "public", showInPrimaryNavigation: false },
  { id: "home", label: "Home", access: "candidate", area: "community", showInPrimaryNavigation: true, icon: "home" },
  { id: "dashboard", label: "Legacy home", access: "candidate", area: "community", showInPrimaryNavigation: false },
  { id: "community", label: "Community", access: "candidate", area: "community", showInPrimaryNavigation: true, icon: "community" },
  { id: "readiness", label: "Readiness", access: "candidate", area: "career", showInPrimaryNavigation: true, icon: "readiness" },
  { id: "missions", label: "Tasks", access: "candidate", area: "career", showInPrimaryNavigation: true, icon: "missions" },
  { id: "hackathons", label: "Hackathons", access: "candidate", area: "future", showInPrimaryNavigation: false, icon: "hackathons" },
  { id: "events", label: "Events", access: "candidate", area: "future", showInPrimaryNavigation: false, icon: "events" },
  { id: "career", label: "Career", access: "candidate", area: "career", showInPrimaryNavigation: true, icon: "career" },
  { id: "career-direction", label: "Career Direction Planner", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "resume", label: "Resume analysis", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "hiring", label: "Hiring", access: "candidate", area: "future", showInPrimaryNavigation: true, icon: "hiring" },
  { id: "profile", label: "Profile", access: "candidate", area: "career", showInPrimaryNavigation: false, icon: "profile" },
  { id: "company", label: "Company", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "predefined", label: "Predefined", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "custom", label: "Custom", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "prepare", label: "Prepare", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "interview", label: "Interview", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "reports", label: "Reports", access: "candidate", area: "career", showInPrimaryNavigation: false },
  { id: "admin", label: "Admin", access: "admin", area: "administration", showInPrimaryNavigation: true, icon: "admin" }
] as const;

export const PRIMARY_NAVIGATION_ROUTES = ROUTES.filter((route) => route.showInPrimaryNavigation);
export const DEFAULT_CANDIDATE_ROUTE: AppRoute = "home";
export const DEFAULT_ADMIN_ROUTE: AppRoute = "admin";

const ROUTE_ID_SET = new Set<string>(ROUTE_IDS);

export function isAppRoute(value: string): value is AppRoute {
  return ROUTE_ID_SET.has(value);
}

export function getRouteDefinition(route: AppRoute): RouteDefinition {
  return ROUTES.find((item) => item.id === route) as RouteDefinition;
}
