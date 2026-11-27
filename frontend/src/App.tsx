import { useEffect, useState } from "react";
import { AuthDialog } from "./components/AuthDialog";
import { AppShell } from "./components/AppShell";
import { useAuth } from "./auth/AuthContext";
import { navigate, routeFromHash, type Route } from "./router";
import { LandingPage } from "./pages/LandingPage";
import { HomePage } from "./pages/HomePage";
import { CommunityPage } from "./pages/CommunityPage";
import { ReadinessPage } from "./pages/ReadinessPage";
import { HackathonsPage } from "./pages/HackathonsPage";
import { EventsPage } from "./pages/EventsPage";
import { CareerPage } from "./pages/CareerPage";
import { CareerMissionPage } from "./pages/CareerMissionPage";
import { CareerProofOverlay } from "./features/missions/CareerProofOverlay";
import { CareerDirectionPage } from "./pages/CareerDirectionPage";
import { ResumeAnalysisPage } from "./pages/ResumeAnalysisPage";
import { HiringPage } from "./pages/HiringPage";
import { ProfilePage } from "./pages/ProfilePage";
import { CompanyModePage } from "./pages/CompanyModePage";
import { PredefinedPage } from "./pages/PredefinedPage";
import { CustomInterviewPage } from "./pages/CustomInterviewPage";
import { PrepareInterviewPage } from "./pages/PrepareInterviewPage";
import { LiveInterviewPage } from "./pages/LiveInterviewPage";
import { ReportsPage } from "./pages/ReportsPage";
import { AdminPage } from "./pages/AdminPage";
import { DEFAULT_ADMIN_ROUTE, DEFAULT_CANDIDATE_ROUTE, getRouteDefinition } from "./config/routes";
import type { PrepareDraft, PrepareResponse } from "./types";

export interface ActiveInterview {
  draft: PrepareDraft;
  prepared?: PrepareResponse;
}

export function App() {
  const auth = useAuth();
  const [route, setRoute] = useState<Route>(() => routeFromHash());
  const [routeHash, setRouteHash] = useState(() => window.location.hash);
  const [authMode, setAuthMode] = useState<"login" | "signup" | null>(null);
  const [careerCardOpen, setCareerCardOpen] = useState(false);
  const [careerCardWorkId, setCareerCardWorkId] = useState<number | null>(null);
  function openSubmittedWork(id: number) {
    setCareerCardWorkId(id);
    setCareerCardOpen(true);
  }
  const [careerCardVersion, setCareerCardVersion] = useState(0);
  const [activeInterview, setActiveInterview] = useState<ActiveInterview | null>(() => {
    const stored = sessionStorage.getItem("interviewer.activeInterview");
    if (!stored) return null;
    try {
      return JSON.parse(stored) as ActiveInterview;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    const onHashChange = () => {
      setRoute(routeFromHash());
      setRouteHash(window.location.hash);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    if (activeInterview) {
      sessionStorage.setItem("interviewer.activeInterview", JSON.stringify(activeInterview));
    } else {
      sessionStorage.removeItem("interviewer.activeInterview");
    }
  }, [activeInterview]);

  useEffect(() => {
    if (!auth.isBootstrapping && auth.isAuthenticated && route === "landing") {
      navigate(auth.role === "admin" ? DEFAULT_ADMIN_ROUTE : DEFAULT_CANDIDATE_ROUTE);
    }
  }, [auth.isBootstrapping, auth.isAuthenticated, auth.role, route]);

  useEffect(() => {
    if (!auth.isBootstrapping && !auth.isAuthenticated && route !== "landing") {
      setAuthMode("login");
      navigate("landing");
    }
  }, [auth.isBootstrapping, auth.isAuthenticated, route]);

  useEffect(() => {
    if (auth.isBootstrapping || !auth.isAuthenticated || route === "landing") return;
    const definition = getRouteDefinition(route);
    if (definition.access !== auth.role) {
      navigate(auth.role === "admin" ? DEFAULT_ADMIN_ROUTE : DEFAULT_CANDIDATE_ROUTE);
    }
  }, [auth.isBootstrapping, auth.isAuthenticated, auth.role, route]);

  function requireAuth(next: () => void) {
    if (!auth.isAuthenticated) {
      setAuthMode("login");
      return;
    }
    next();
  }

  function startDraft(draft: PrepareDraft) {
    requireAuth(() => {
      setActiveInterview({ draft });
      navigate("prepare");
    });
  }

  function renderRoute() {
    if (auth.isBootstrapping) {
      return <div className="boot-screen"><span className="spinner" />Preparing workspace...</div>;
    }

    if (!auth.isAuthenticated && route !== "landing") {
      return <LandingPage onAuthOpen={setAuthMode} onStartDraft={startDraft} />;
    }

    switch (route) {
      case "home":
      case "dashboard":
        return <HomePage onOpenCareerCard={() => setCareerCardOpen(true)} careerCardVersion={careerCardVersion} />;
      case "community":
        return <CommunityPage key={routeHash} />;
      case "readiness":
        return <ReadinessPage />;
      case "missions":
        return <CareerMissionPage key={routeHash} onAddToCard={openSubmittedWork} />;
      case "hackathons":
        return <HackathonsPage />;
      case "events":
        return <EventsPage />;
      case "career":
        return <CareerPage key={routeHash} onAddToCard={openSubmittedWork} onOpenCareerCard={() => setCareerCardOpen(true)} />;
      case "career-direction":
        return <CareerDirectionPage />;
      case "resume":
        return <ResumeAnalysisPage />;
      case "hiring":
        return <HiringPage />;
      case "profile":
        return <ProfilePage />;
      case "company":
        return <CompanyModePage onStartDraft={startDraft} />;
      case "predefined":
        return <PredefinedPage onStartDraft={startDraft} />;
      case "custom":
        return <CustomInterviewPage onStartDraft={startDraft} />;
      case "prepare":
        return <PrepareInterviewPage activeInterview={activeInterview} setActiveInterview={setActiveInterview} />;
      case "interview":
        return <LiveInterviewPage activeInterview={activeInterview} setActiveInterview={setActiveInterview} />;
      case "reports":
        return <ReportsPage />;
      case "admin":
        return auth.role === "admin" ? <AdminPage /> : <HomePage onOpenCareerCard={() => setCareerCardOpen(true)} careerCardVersion={careerCardVersion} />;
      case "landing":
      default:
        return <LandingPage onAuthOpen={setAuthMode} onStartDraft={startDraft} />;
    }
  }

  return (
    <AppShell route={route} onAuthOpen={setAuthMode} onOpenCareerCard={() => setCareerCardOpen(true)}>
      {renderRoute()}
      {authMode && <AuthDialog mode={authMode} onClose={() => setAuthMode(null)} />}
      {auth.isAuthenticated && auth.role === "candidate" && <CareerProofOverlay open={careerCardOpen} workId={careerCardWorkId} onClose={() => { setCareerCardWorkId(null); setCareerCardOpen(false); setCareerCardVersion((version) => version + 1); }} />}
    </AppShell>
  );
}
