import { useEffect, useState } from "react";
import { ArrowLeft, Compass } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { CareerDirectionPlanner } from "../components/CareerDirectionPlanner";
import { navigate } from "../router";
import type { CandidateProfile } from "../types";

export function CareerDirectionPage() {
  const { token } = useAuth();
  const [profile, setProfile] = useState<CandidateProfile | null>(null);

  useEffect(() => {
    if (!token) return;
    api.profile(token).then(setProfile).catch(() => setProfile(null));
  }, [token]);

  return <section className="page-grid career-page career-direction-page">
    <div className="page-hero slim career-hero">
      <div><p className="eyebrow">Career dashboard</p><h1>Career Direction Planner</h1><p>Set a goal, see what evidence matters, and follow a practical roadmap at your own pace.</p></div>
      <Compass size={42} />
    </div>
    <button className="link-button career-direction-back" onClick={() => navigate("career")}><ArrowLeft size={16} />Back to Career</button>
    <CareerDirectionPlanner profile={profile} />
  </section>;
}
