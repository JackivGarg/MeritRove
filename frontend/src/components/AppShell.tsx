import { BadgeCheck, BarChart3, BriefcaseBusiness, CalendarDays, ChevronDown, FileText, GraduationCap, Home, LogOut, ShieldCheck, Trophy, UserRound, Users } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { useAuth } from "../auth/AuthContext";
import { PRIMARY_NAVIGATION_ROUTES, type RouteIcon } from "../config/routes";
import { navigate, type Route } from "../router";
import { ThemeToggle } from "./ThemeToggle";
import { BrandLogo } from "./BrandLogo";

interface AppShellProps {
  route: Route;
  onAuthOpen: (mode: "login" | "signup") => void;
  onOpenCareerCard: () => void;
  children: ReactNode;
}

export function AppShell({ route, onAuthOpen, onOpenCareerCard, children }: AppShellProps) {
  const auth = useAuth();
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const closeTimer = useRef<number | null>(null);
  const showProductNav = auth.isAuthenticated;
  const navigation = PRIMARY_NAVIGATION_ROUTES.filter((item) => item.access === auth.role);
  const initial = (auth.username || "U").trim().charAt(0).toUpperCase();
  const displayName = auth.username?.includes("@") ? auth.username.split("@")[0] : auth.username;

  function keepAccountMenuOpen() {
    if (closeTimer.current !== null) window.clearTimeout(closeTimer.current);
    setAccountMenuOpen(true);
  }

  function scheduleAccountMenuClose() {
    if (closeTimer.current !== null) window.clearTimeout(closeTimer.current);
    closeTimer.current = window.setTimeout(() => setAccountMenuOpen(false), 140);
  }

  function openAccountDestination(destination: Route, params?: Record<string, string>) {
    setAccountMenuOpen(false);
    navigate(destination, params);
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <button className="brand" onClick={() => navigate(auth.isAuthenticated ? (auth.role === "admin" ? "admin" : "home") : "landing")}>
          <BrandLogo />
        </button>

        {showProductNav && (
          <nav className="topnav" aria-label="Primary">
            {navigation.map((item) => (
              <NavButton
                key={item.id}
                route={item.id}
                active={isNavigationActive(item.id, route)}
                icon={item.icon ? navigationIcons[item.icon] : null}
                label={item.label}
              />
            ))}
          </nav>
        )}

        <div className="topbar-actions">
          {!auth.isAuthenticated ? (
            <>
              <button className="ghost-button" onClick={() => onAuthOpen("login")}>Login</button>
              <button className="dark-button" onClick={() => onAuthOpen("signup")}>Sign up</button>
            </>
          ) : (
            <>
              <div className="account-menu" onMouseEnter={keepAccountMenuOpen} onMouseLeave={scheduleAccountMenuClose}>
                <button
                  className="user-pill"
                  title={auth.username || "Signed in"}
                  aria-haspopup="menu"
                  aria-expanded={accountMenuOpen}
                  onClick={() => setAccountMenuOpen((current) => !current)}
                  onFocus={keepAccountMenuOpen}
                  onBlur={(event) => { if (!event.currentTarget.parentElement?.contains(event.relatedTarget as Node | null)) setAccountMenuOpen(false); }}
                >
                  <span className="user-badge">{initial}</span>
                  <span className="user-pill-text">{displayName || "Candidate"}</span>
                  <ChevronDown className="account-menu-chevron" size={14} aria-hidden="true" />
                </button>
                {accountMenuOpen && <div className="account-menu-panel" role="menu" aria-label="Account and workspace navigation">
                  {auth.role === "admin" ? (
                    <button role="menuitem" onClick={() => openAccountDestination("admin")}><ShieldCheck size={16} /><span><strong>Admin workspace</strong><small>Manage platform access</small></span></button>
                  ) : <>
                    <button role="menuitem" onClick={() => openAccountDestination("profile")}><UserRound size={16} /><span><strong>Profile</strong><small>Edit your private career context</small></span></button>
                    <button role="menuitem" onClick={() => openAccountDestination("readiness")}><BarChart3 size={16} /><span><strong>Readiness</strong><small>Your strengths and next steps</small></span></button>
                    <button role="menuitem" onClick={() => openAccountDestination("career")}><GraduationCap size={16} /><span><strong>Career tools</strong><small>Practice, resumes, and planning</small></span></button>
                    <button role="menuitem" onClick={() => openAccountDestination("reports")}><FileText size={16} /><span><strong>Reports</strong><small>Interview insights and resume feedback</small></span></button>
                    <button role="menuitem" onClick={() => openAccountDestination("missions")}><Trophy size={16} /><span><strong>Tasks</strong><small>Turn practical work into visible proof</small></span></button>
                    <button role="menuitem" onClick={() => { setAccountMenuOpen(false); onOpenCareerCard(); }}><BadgeCheck size={16} /><span><strong>Career Card</strong><small>Open your evidence portfolio</small></span></button>
                  </>}
                </div>}
              </div>
              <button className="icon-button" onClick={auth.logout} title="Log out"><LogOut size={18} /></button>
            </>
          )}
        </div>
      </header>
      <main>{children}</main>
      <ThemeToggle />
    </div>
  );
}

const navigationIcons: Record<RouteIcon, ReactNode> = {
  home: <Home size={16} />,
  community: <Users size={16} />,
  readiness: <BarChart3 size={16} />,
  missions: <Trophy size={16} />,
  hackathons: <Trophy size={16} />,
  events: <CalendarDays size={16} />,
  career: <GraduationCap size={16} />,
  hiring: <BriefcaseBusiness size={16} />,
  profile: <UserRound size={16} />,
  admin: <ShieldCheck size={16} />
};

function NavButton({ route, active, icon, label }: { route: Route; active: boolean; icon: ReactNode; label: string }) {
  return (
    <button className={`nav-button ${active ? "active" : ""}`} onClick={() => navigate(route)}>
      {icon}
      <span>{label}</span>
    </button>
  );
}

function isNavigationActive(navigationRoute: Route, currentRoute: Route) {
  if (navigationRoute === "home" && ["home", "dashboard"].includes(currentRoute)) return true;
  if (navigationRoute === "career" && ["career", "resume", "company", "predefined", "custom", "prepare", "interview", "reports", "career-direction"].includes(currentRoute)) return true;
  return navigationRoute === currentRoute;
}
