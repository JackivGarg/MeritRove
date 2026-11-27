import { ArrowLeft, ArrowRight, Building2, Code2, Layers3, MessageSquareText, PlusCircle } from "lucide-react";
import { navigate } from "../../router";

const practicePaths = [
  {
    icon: <Layers3 size={21} />,
    eyebrow: "Structured practice",
    title: "Predefined interviews",
    body: "Use database-backed interview templates when you want a consistent practice loop and comparable reports.",
    action: "Browse templates",
    go: () => navigate("predefined")
  },
  {
    icon: <PlusCircle size={21} />,
    eyebrow: "Build your own",
    title: "Custom interviews",
    body: "Choose a role, topics, difficulty, company context, and the signals you want the interviewer to test.",
    action: "Create interview",
    go: () => navigate("custom")
  },
  {
    icon: <Building2 size={21} />,
    eyebrow: "Round-wise practice",
    title: "Company mode",
    body: "Work through the structured interview rounds currently available for each supported company.",
    action: "Choose company",
    go: () => navigate("company")
  },
  {
    icon: <Code2 size={21} />,
    eyebrow: "Timed coding",
    title: "DSA and LeetCode mode",
    body: "Enter one focused coding interview with a problem, spoken interviewer, code editor, and submit checks.",
    action: "Start coding practice",
    go: () => navigate("custom", { mode: "leetcode" })
  }
];

export function InterviewPracticeDashboard() {
  return <section className="page-grid interview-practice-page">
    <button className="circle-back" onClick={() => navigate("career")}><ArrowLeft size={15} /> Career</button>
    <header className="interview-practice-hero">
      <div>
        <p className="eyebrow">Interview practice</p>
        <h1>Choose the interview room that fits your next goal.</h1>
        <p>Every path keeps practice focused, uses your saved career context where available, and leads into the same preparation, live session, and report flow.</p>
      </div>
      <span><MessageSquareText size={27} /></span>
    </header>
    <div className="interview-practice-grid">
      {practicePaths.map((path) => <article key={path.title}>
        <span>{path.icon}</span>
        <p className="eyebrow">{path.eyebrow}</p>
        <h2>{path.title}</h2>
        <p>{path.body}</p>
        <button className="ghost-button" onClick={path.go}>{path.action} <ArrowRight size={15} /></button>
      </article>)}
    </div>
    <section className="interview-practice-note panel">
      <MessageSquareText size={20} />
      <div><p className="eyebrow">After each attempt</p><h2>Reports and coaching stay connected to the interview.</h2><p>Open a completed session from Reports to review interview insights, resume feedback, DSA attempts, and the session-grounded follow-up chat.</p></div>
      <button className="link-button" onClick={() => navigate("reports")}>Open reports <ArrowRight size={15} /></button>
    </section>
  </section>;
}
