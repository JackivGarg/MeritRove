import { useEffect, useState } from "react";
import { ArrowRight, Code2, MessageSquareText, Plus, Shuffle, Trash2 } from "lucide-react";
import type { PrepareDraft } from "../types";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { hashParams } from "../router";

type CustomInterviewType = "normal" | "hybrid" | "leetcode";

interface TopicInput {
  name: string;
  difficulty: string;
}

export function CustomInterviewPage({ onStartDraft }: { onStartDraft: (draft: PrepareDraft) => void }) {
  const { token } = useAuth();
  const requestedMode = hashParams().get("mode");
  const initialInterviewType: CustomInterviewType = requestedMode === "leetcode" || requestedMode === "hybrid" ? requestedMode : "normal";
  const [targetRole, setTargetRole] = useState("");
  const [company, setCompany] = useState("");
  const [interviewType, setInterviewType] = useState<CustomInterviewType>(initialInterviewType);
  const [details, setDetails] = useState("");
  const [conversationFocus, setConversationFocus] = useState("technical_depth");
  const [dsaDifficulty, setDsaDifficulty] = useState("medium");
  const [dsaQuestionSource, setDsaQuestionSource] = useState("company_bank");
  const [preferredLanguage, setPreferredLanguage] = useState("python");
  const [interviewerStrictness, setInterviewerStrictness] = useState("balanced");
  const [topics, setTopics] = useState<TopicInput[]>([
    { name: "Role fundamentals", difficulty: "medium" },
    { name: "Project deep dive", difficulty: "medium" }
  ]);

  useEffect(() => {
    if (!token) return;
    api.profile(token).then((profile) => setTargetRole((current) => current || profile.target_roles[0] || "")).catch(() => undefined);
  }, [token]);

  const isDsaOnly = interviewType === "leetcode";
  const isHybrid = interviewType === "hybrid";

  function selectMode(nextType: CustomInterviewType) {
    setInterviewType(nextType);
    if (nextType === "leetcode") {
      setTopics((items) => {
        const existing = items.filter((topic) => topic.name.trim());
        return existing.length ? existing : [{ name: "Arrays and hashing", difficulty: dsaDifficulty }];
      });
    }
    if (nextType === "normal") {
      setTopics((items) => items.length ? items : [
        { name: "Role fundamentals", difficulty: "medium" },
        { name: "Project deep dive", difficulty: "medium" }
      ]);
    }
  }

  function updateTopic(index: number, patch: Partial<TopicInput>) {
    setTopics((items) => items.map((item, current) => current === index ? { ...item, ...patch } : item));
  }

  function removeTopic(index: number) {
    setTopics((items) => items.filter((_, current) => current !== index));
  }

  function start() {
    const cleanTopics = topics.filter((topic) => topic.name.trim());
    const preparedTopics = isDsaOnly
      ? cleanTopics.map((topic) => ({ ...topic, difficulty: dsaDifficulty }))
      : cleanTopics;
    const modeDetails = [
      `Interview mode: ${interviewType}`,
      `Interviewer style: ${interviewerStrictness}`,
      isDsaOnly ? `DSA difficulty: ${dsaDifficulty}` : "",
      isDsaOnly || isHybrid ? `Preferred coding language: ${preferredLanguage}` : "",
      isDsaOnly || isHybrid ? `DSA question source preference: ${dsaQuestionSource}` : "",
      !isDsaOnly ? `Conversation focus: ${conversationFocus}` : "",
      isHybrid ? "Hybrid requirement: begin conversationally, then switch into one DSA problem during the interview." : "",
      isDsaOnly ? "DSA-only requirement: stay on one coding problem, ask approach/edge-case/complexity follow-ups, and avoid unrelated interview questions." : "",
    ].filter(Boolean).join("\n");
    const customDetails = [
      modeDetails,
      details.trim(),
      preparedTopics.length ? `Topics: ${preparedTopics.map((topic) => `${topic.name} (${topic.difficulty})`).join(", ")}` : "",
      company.trim() ? `Company context: ${company.trim()}` : ""
    ].filter(Boolean).join("\n\n");

    onStartDraft({
      mode: "custom",
      interviewType,
      title: targetRole ? `${targetRole} Custom Interview` : "Custom Interview",
      targetRole,
      customDetails,
      topics: preparedTopics
    });
  }

  return (
    <section className="page-grid">
      <div className="page-hero slim">
        <p className="eyebrow">Custom interview</p>
        <h1>Build a focused interview around your target role.</h1>
        <p>Give the interviewer enough structure: role, topic list, difficulty, company context, and the exact signals you want tested.</p>
        <div className="hero-micro-row compact">
          <span>{isDsaOnly ? "One coding problem" : "Topic coverage"}</span>
          <span>{isHybrid ? "Voice + DSA switch" : "Difficulty ramp"}</span>
          <span>Custom resume context</span>
        </div>
      </div>

      <section className="builder-panel">
        <div className="builder-topline">
          <div>
            <p className="eyebrow">Setup builder</p>
            <h2>Tell the interviewer what to test.</h2>
          </div>
          <div className="builder-progress">
            <span className={targetRole ? "done" : ""}>Role</span>
            <span className="done">{interviewType}</span>
            <span className={topics.some((topic) => topic.name.trim()) ? "done" : ""}>Topics</span>
            <span className={details.trim() ? "done" : ""}>Context</span>
          </div>
        </div>

        <div className="mode-choice-grid">
          <button className={`mode-choice ${interviewType === "normal" ? "selected" : ""}`} onClick={() => selectMode("normal")}>
            <MessageSquareText size={20} />
            <span>
              <strong>Normal interview</strong>
              <small>Voice-only role, project, theory, behavioral, or system discussion.</small>
            </span>
          </button>
          <button className={`mode-choice ${interviewType === "hybrid" ? "selected" : ""}`} onClick={() => selectMode("hybrid")}>
            <Shuffle size={20} />
            <span>
              <strong>Hybrid interview</strong>
              <small>Starts conversationally, then switches into one DSA workspace.</small>
            </span>
          </button>
          <button className={`mode-choice ${interviewType === "leetcode" ? "selected" : ""}`} onClick={() => selectMode("leetcode")}>
            <Code2 size={20} />
            <span>
              <strong>LeetCode / DSA only</strong>
              <small>One timed coding problem with interviewer-style hints and submit checks.</small>
            </span>
          </button>
        </div>

        <div className="form-grid">
          <label>
            {isDsaOnly ? "Target role / coding round context" : "Target role / job profile"}
            <input value={targetRole} onChange={(event) => setTargetRole(event.target.value)} placeholder={isDsaOnly ? "SDE1 DSA round, Backend coding round" : "ML Engineer, Backend Developer, AI Engineer"} />
          </label>
          <label>
            Company context
            <input value={company} onChange={(event) => setCompany(event.target.value)} placeholder="Optional company or domain context" />
          </label>
          <label>
            Interviewer strictness
            <select value={interviewerStrictness} onChange={(event) => setInterviewerStrictness(event.target.value)}>
              <option value="balanced">Balanced and realistic</option>
              <option value="supportive">Supportive with more guidance</option>
              <option value="strict">Strict, less guidance</option>
            </select>
          </label>
        </div>

        {!isDsaOnly && (
          <div className="form-grid">
            <label>
              Conversation focus
              <select value={conversationFocus} onChange={(event) => setConversationFocus(event.target.value)}>
                <option value="technical_depth">Technical depth</option>
                <option value="project_deep_dive">Project deep dive</option>
                <option value="system_design">System/design discussion</option>
                <option value="behavioral_communication">Behavioral and communication</option>
                <option value="mixed_role_ready">Mixed role readiness</option>
              </select>
            </label>
            {isHybrid && (
              <label>
                DSA segment difficulty
                <select value={dsaDifficulty} onChange={(event) => setDsaDifficulty(event.target.value)}>
                  <option value="easy">Easy warmup</option>
                  <option value="medium">Medium realistic</option>
                  <option value="hard">Hard stretch</option>
                </select>
              </label>
            )}
          </div>
        )}

        {(isDsaOnly || isHybrid) && (
          <div className="form-grid">
            {isDsaOnly && (
              <label>
                Question difficulty
                <select value={dsaDifficulty} onChange={(event) => setDsaDifficulty(event.target.value)}>
                  <option value="easy">Easy warmup</option>
                  <option value="medium">Medium realistic</option>
                  <option value="hard">Hard stretch</option>
                </select>
              </label>
            )}
            <label>
              Question source
              <select value={dsaQuestionSource} onChange={(event) => setDsaQuestionSource(event.target.value)}>
                <option value="company_bank">Use company/common question bank where available</option>
                <option value="topic_bank">Use topic-based DSA question bank</option>
                <option value="custom_generated">Generate from my custom context later</option>
              </select>
            </label>
            <label>
              Preferred coding language
              <select value={preferredLanguage} onChange={(event) => setPreferredLanguage(event.target.value)}>
                <option value="python">Python</option>
                <option value="java">Java</option>
              </select>
            </label>
          </div>
        )}

        <label>
          {isDsaOnly ? "DSA constraints / notes" : "Custom details"}
          <textarea
            value={details}
            onChange={(event) => setDetails(event.target.value)}
            placeholder={isDsaOnly ? "Mention topics to prefer, constraints, company style, or whether you want arrays, graphs, DP, strings, etc." : "Paste job description, project context, interview expectations, or anything the agent should consider."}
            rows={5}
          />
        </label>

        <div className="panel-header compact">
          <div>
            <p className="eyebrow">{isDsaOnly ? "DSA topics" : "Topics"}</p>
            <h2>{isDsaOnly ? "Problem selection guide" : "Difficulty plan"}</h2>
          </div>
          <button className="ghost-button" onClick={() => setTopics((items) => [...items, { name: "", difficulty: isDsaOnly ? dsaDifficulty : "medium" }])}><Plus size={16} /> Add topic</button>
        </div>
        <div className="topic-editor">
          {topics.map((topic, index) => (
            <div className="topic-row" key={index}>
              <input value={topic.name} onChange={(event) => updateTopic(index, { name: event.target.value })} placeholder={isDsaOnly ? "Arrays, graphs, DP, strings..." : "Topic name"} />
              <select value={topic.difficulty} onChange={(event) => updateTopic(index, { difficulty: event.target.value })}>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
              <button className="icon-button" onClick={() => removeTopic(index)} title="Remove topic"><Trash2 size={16} /></button>
            </div>
          ))}
        </div>

        <div className="guide-box">
          <strong>{isDsaOnly ? "DSA mode behaves differently" : "Better input, better interview"}</strong>
          <p>
            {isDsaOnly
              ? "This mode stays on one coding problem. The interviewer listens, asks approach and complexity follow-ups, gives light hints when needed, and uses run/submit results when you press Submit."
              : isHybrid
                ? "Hybrid mode starts with normal voice questions, then switches into one DSA problem. Add both role topics and coding topics so the transition feels intentional."
                : "Use concrete topics and realistic difficulty. Add the job description if you have one, and mention whether you want fundamentals, projects, system design, or communication."}
          </p>
        </div>
        <button className="dark-button wide" onClick={start}>Continue to Resume Upload <ArrowRight size={16} /></button>
      </section>
    </section>
  );
}
