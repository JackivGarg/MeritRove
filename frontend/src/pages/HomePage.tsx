import { useEffect, useMemo, useState } from "react";
import { ArrowRight, BadgeCheck, BarChart3, BriefcaseBusiness, Building2, CheckCircle2, Code2, FileText, Github, Layers3, MessageSquareText, SlidersHorizontal, Users } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { navigate } from "../router";
import { CareerCardMiniature } from "../features/missions/CareerCardMiniature";
import { DEFAULT_RESUME_LAYOUT, normalizeResumeLayout, resumeEntries } from "../features/missions/proofResumeModel";
import type { CareerMissionAssignment, CareerProofCard, CommunityCircle, CommunitySummary, GitHubReview, LeetCodeReview, PlacementReadiness } from "../types";
import "./HomePage.css";

export function HomePage({ onOpenCareerCard, careerCardVersion }: { onOpenCareerCard: () => void; careerCardVersion: number }) {
  const { token, username } = useAuth();
  const [activeTask, setActiveTask] = useState<CareerMissionAssignment | null>(null);
  const [readiness, setReadiness] = useState<PlacementReadiness | null>(null);
  const [proof, setProof] = useState<CareerProofCard | null>(null);
  const [leetcode, setLeetcode] = useState<LeetCodeReview | null>(null);
  const [github, setGithub] = useState<GitHubReview | null>(null);
  const [circles, setCircles] = useState<CommunityCircle[]>([]);
  const [communities, setCommunities] = useState<CommunitySummary[]>([]);
  const [loaded, setLoaded] = useState<Record<string, boolean>>({});
  const [failed, setFailed] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!token) return;
    let active = true;
    const load = <T,>(key: string, request: Promise<T>, apply: (value: T) => void) => {
      void request.then((value) => { if (active) apply(value); }).catch(() => {
        if (active) setFailed((current) => ({ ...current, [key]: true }));
      }).finally(() => { if (active) setLoaded((current) => ({ ...current, [key]: true })); });
    };
    load("tasks", api.careerMissionDashboard(token), (data) => setActiveTask(data.active_mission));
    load("readiness", api.readiness(token), setReadiness);
    load("proof", api.careerProofCard(token), setProof);
    load("leetcode", api.leetCodeReview(token), setLeetcode);
    load("github", api.gitHubReview(token), setGithub);
    load("circles", api.circles(token, { scope: "joined" }), (result) => setCircles(result.circles));
    load("communities", api.communities(token), (result) => setCommunities(result.communities.filter((community) => community.joined)));
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!token || careerCardVersion === 0) return;
    let active = true;
    void api.careerProofCard(token, (value) => { if (active) setProof(value); })
      .then((value) => { if (active) setProof(value); })
      .catch(() => { if (active) setFailed((current) => ({ ...current, proof: true })); });
    return () => { active = false; };
  }, [careerCardVersion, token]);

  const cardLayout = useMemo(() => {
    try {
      const saved = localStorage.getItem(`interviewer.career-card.resume.v2.${encodeURIComponent(username || "candidate")}`);
      if (saved) return normalizeResumeLayout(JSON.parse(saved));
      const subject = (username || "candidate").trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "") || "candidate";
      const legacy = JSON.parse(localStorage.getItem(`interviewer.career-card.layout.v1.${subject}`) || "null");
      if (Array.isArray(legacy)) return normalizeResumeLayout({ sections: [...legacy.filter((key) => key !== "summary" && key !== "now"), ...DEFAULT_RESUME_LAYOUT.sections] });
    } catch {
      // A malformed saved layout should not prevent the card from opening.
    }
    return normalizeResumeLayout(null);
  }, [careerCardVersion, username]);

  const cardEntries = useMemo(() => proof ? resumeEntries(proof, cardLayout, { github, leetcode }) : [], [proof, cardLayout, github, leetcode]);

  const evidence = readiness?.evidence;
  const score = readiness?.overall_score;
  const dimensions = readiness?.dimensions.filter((item) => item.score !== null).slice(0, 3) || [];

  return <main className="page-grid platform-home home-dashboard">
      <section className="home-next-task panel" aria-labelledby="home-next-task-title">
        <div><p className="eyebrow">Next practical step</p><h2 id="home-next-task-title">{activeTask?.title || "Choose something to build"}</h2>
          {activeTask?.due_at && <p>Due {new Date(activeTask.due_at).toLocaleDateString(undefined, { dateStyle: "medium" })}</p>}
          {proof?.proofs[0] && <p>Latest submitted work · {proof.proofs[0].title}</p>}
        </div>
        <button className="dark-button" onClick={() => navigate("missions", { task: activeTask?.mission_key })}>{activeTask ? "Continue task" : "Browse tasks"} <ArrowRight size={16} /></button>
      </section>
      <section className="home-dashboard-readiness" aria-labelledby="home-readiness-title">
        <div className="home-dashboard-section-head">
          <div><p className="eyebrow"><BarChart3 size={14} /> Your progress</p><h2 id="home-readiness-title">Placement readiness</h2></div>
          <button className="home-dashboard-text-link" onClick={() => navigate("readiness")}>View details <ArrowRight size={15} /></button>
        </div>
        <div className="home-dashboard-score-row">
          <div className="home-dashboard-score-wrap">
            <div className="home-dashboard-score" style={{ background: `conic-gradient(var(--accent) ${Math.max(0, Math.min(100, score ?? 0))}%, var(--soft) 0)` }} role="meter" aria-label="Placement readiness" aria-valuemin={0} aria-valuemax={100} aria-valuenow={score ?? undefined} aria-valuetext={score == null ? "Not scored yet" : `${score} out of 100`}>
              <div>{loaded.readiness ? <><strong>{score ?? "–"}</strong><span>{score == null ? "No score" : "/ 100"}</span></> : <span>Loading</span>}</div>
            </div>
          </div>
          <div className="home-dashboard-score-copy">
            <span className="home-dashboard-status"><span /> {readiness ? `${readiness.confidence.replaceAll("_", " ")} confidence` : failed.readiness ? "Progress unavailable" : loaded.readiness ? "Ready to begin" : "Updating your evidence"}</span>
            <p>{readiness?.recommendation?.title || (failed.readiness ? "Open Progress to try loading your evidence again." : "Practice, connect your work, and see where you stand.")}</p>
            {dimensions.length > 0 && <div className="home-dashboard-mini-bars">{dimensions.map((item) => <div key={item.key}><span>{item.label}</span><div role="meter" aria-label={item.label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={item.score ?? 0}><i style={{ width: `${Math.max(0, Math.min(100, item.score ?? 0))}%` }} /></div><b>{item.score}</b></div>)}</div>}
          </div>
        </div>
        <div className="home-dashboard-evidence">
          <span><MessageSquareText size={16} /><strong>{evidence?.completed_interviews ?? "–"}</strong><small>Interviews</small></span>
          <span><FileText size={16} /><strong>{evidence?.resume_reviews ?? "–"}</strong><small>Resume reviews</small></span>
          <span><Code2 size={16} /><strong>{evidence?.submitted_dsa_attempts ?? "–"}</strong><small>DSA attempts</small></span>
        </div>
      </section>

      <section className="home-dashboard-proof" aria-labelledby="home-proof-title">
        <div className="home-dashboard-section-head"><div><p className="eyebrow"><BadgeCheck size={14} /> Your portfolio</p><h2 id="home-proof-title">Career Card</h2></div><button className="home-dashboard-icon-link" onClick={onOpenCareerCard} title="Open full Career Card" aria-label="Open full Career Card"><ArrowRight size={18} /></button></div>
        {proof ? <CareerCardMiniature proof={proof} layout={cardLayout} entries={cardEntries} onOpen={onOpenCareerCard} />
          : <div className="home-dashboard-card-mini-state">{failed.proof ? "Career Card is temporarily unavailable." : "Loading your Career Card..."}</div>}
      </section>

    <section className="home-dashboard-connections" aria-labelledby="home-connections-title">
      <div className="home-dashboard-row-heading"><div><p className="eyebrow">Connected evidence</p><h2 id="home-connections-title">Your coding footprint</h2></div><span>Open a profile for the full review</span></div>
      <div className="home-dashboard-profile-grid">
        <button className="home-dashboard-profile" onClick={() => navigate("career", { view: "leetcode" })}>
          <span className="home-dashboard-profile-icon leetcode"><img src="/leetcode.ico" alt="" width="25" height="25" /></span>
          <span className="home-dashboard-profile-main"><span className="home-dashboard-profile-title">LeetCode {leetcode?.connection?.verified && <CheckCircle2 size={15} aria-label="Verified" />}</span><small>{leetcode?.connection?.username ? `@${leetcode.connection.username}${leetcode.review ? ` · ${leetcode.review.profile_score}/100 review` : ""}` : failed.leetcode ? "Profile temporarily unavailable" : loaded.leetcode ? "Connect your coding profile" : "Checking connection..."}</small></span>
          <span className="home-dashboard-profile-stat"><strong>{leetcode?.review?.stats.total_solved ?? (failed.leetcode || !loaded.leetcode || leetcode?.connected ? "–" : "Connect")}</strong><small>{leetcode?.connected ? "solved" : "profile"}</small></span>
          <ArrowRight size={17} className="home-dashboard-profile-arrow" />
        </button>
        <button className="home-dashboard-profile" onClick={() => navigate("career", { view: "github" })}>
          <span className="home-dashboard-profile-icon github"><Github size={23} /></span>
          <span className="home-dashboard-profile-main"><span className="home-dashboard-profile-title">GitHub {github?.connection?.verified && <CheckCircle2 size={15} aria-label="Verified" />}</span><small>{github?.connection?.username ? `@${github.connection.username}${github.review && typeof github.review.stats.showcase_ready_projects === "number" ? ` · ${github.review.stats.showcase_ready_projects} showcase-ready` : ""}` : failed.github ? "Profile temporarily unavailable" : loaded.github ? "Connect your public work" : "Checking connection..."}</small></span>
          <span className="home-dashboard-profile-stat"><strong>{github?.review?.stats.public_repositories ?? (failed.github || !loaded.github || github?.connected ? "–" : "Connect")}</strong><small>{github?.connected ? "repos" : "profile"}</small></span>
          <ArrowRight size={17} className="home-dashboard-profile-arrow" />
        </button>
      </div>
    </section>

      <section className="home-dashboard-circles" aria-labelledby="home-circles-title">
        <div className="home-dashboard-section-head"><div><p className="eyebrow"><Users size={14} /> Your people</p><h2 id="home-circles-title">Circles & communities</h2></div><button className="home-dashboard-text-link" onClick={() => navigate("community")}>Discover <ArrowRight size={15} /></button></div>
        <div className="home-dashboard-space-group"><h3>Circles</h3>
          {circles.length ? <div className="home-dashboard-circle-list">{circles.slice(0, 2).map((circle) => <button key={circle.id} onClick={() => navigate("community", { view: "circles", circle: circle.id })}><span className="home-dashboard-circle-avatar">{circle.name.charAt(0).toUpperCase()}</span><span><strong>{circle.name}</strong><small>{circle.motto || `${circle.member_count} members`}</small></span><ArrowRight size={15} /></button>)}</div> : <div className="home-dashboard-space-empty"><span>{failed.circles ? "Could not load circles" : loaded.circles ? "No active circles" : "Loading circles..."}</span><button onClick={() => navigate("community", { view: "circles" })}>Find one <ArrowRight size={14} /></button></div>}
        </div>
        <div className="home-dashboard-space-group"><h3>Communities</h3>
          {communities.length ? <div className="home-dashboard-circle-list">{communities.slice(0, 2).map((community) => <button key={community.id} onClick={() => navigate("community", { space: community.slug })}><span className="home-dashboard-circle-avatar">{community.name.charAt(0).toUpperCase()}</span><span><strong>{community.name}</strong><small>{community.member_count} members</small></span><ArrowRight size={15} /></button>)}</div> : <div className="home-dashboard-space-empty"><span>{failed.communities ? "Could not load communities" : loaded.communities ? "No joined communities" : "Loading communities..."}</span><button onClick={() => navigate("community")}>Join one <ArrowRight size={14} /></button></div>}
        </div>
      </section>
      <section className="home-dashboard-practice" aria-labelledby="home-practice-title">
        <div className="home-dashboard-section-head"><div><p className="eyebrow"><BriefcaseBusiness size={14} /> Interview practice</p><h2 id="home-practice-title">Make your next move.</h2></div><button className="home-dashboard-text-link" onClick={() => navigate("career", { view: "interviews" })}>All modes <ArrowRight size={15} /></button></div>
        <p>A focused conversation. Feedback you can build on.</p>
        <div className="home-dashboard-practice-links">
          <button onClick={() => navigate("predefined")}><Layers3 size={20} /><span><strong>Predefined</strong><small>Follow a structured interview</small></span><ArrowRight size={15} /></button>
          <button onClick={() => navigate("custom")}><SlidersHorizontal size={20} /><span><strong>Custom</strong><small>Practice your role and topics</small></span><ArrowRight size={15} /></button>
          <button onClick={() => navigate("company")}><Building2 size={20} /><span><strong>Company</strong><small>Prepare round by round</small></span><ArrowRight size={15} /></button>
        </div>
      </section>
  </main>;
}
