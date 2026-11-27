import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { AdminDashboardSection, DashboardBars, DashboardMetric } from "../../components/AdminDashboardSection";
import type { CareerMarketDashboard } from "../../types";
import { CareerMarketObservatory } from "./CareerMarketObservatory";

const emptySource = { name: "", source_type: "employer", url: "", coverage_notes: "" };
const emptyProgramme = {
  source_id: "", employer: "", name: "", edition: "", channel: "national_programme",
  employer_segment: "unknown", role_key: "", campus_name: "", graduation_year: "",
  eligibility_text: "", assessment_text: "", application_url: "", closes_at: "",
  pay_min: "", pay_max: "", pay_basis: ""
};

function formatPay(amount: number | null | undefined, currency: string | undefined): string {
  if (amount == null) return "Not stated";
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: currency || "INR", maximumFractionDigits: 0 }).format(amount);
}

export function CareerMarketOperations() {
  const { token } = useAuth();
  const [data, setData] = useState<CareerMarketDashboard | null>(null);
  const [source, setSource] = useState(emptySource);
  const [programme, setProgramme] = useState(emptyProgramme);
  const [reviewNote, setReviewNote] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh() {
    if (!token) return;
    try { setData(await api.careerMarketDashboard(token)); setError(""); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not load market operations"); }
  }

  useEffect(() => { void refresh(); }, [token]);

  async function run(action: () => Promise<unknown>, success: string): Promise<boolean> {
    setError(""); setMessage(""); setBusy(true);
    try { await action(); setMessage(success); await refresh(); return true; }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save the record"); return false; }
    finally { setBusy(false); }
  }

  async function addSource(event: React.FormEvent) {
    event.preventDefault();
    if (!token) return;
    if (await run(() => api.createCareerMarketSource(token, source), "Source saved as pending review.")) setSource(emptySource);
  }

  async function addProgramme(event: React.FormEvent) {
    event.preventDefault();
    if (!token) return;
    const saved = await run(() => api.createCareerProgramme(token, {
      ...programme,
      source_id: Number(programme.source_id),
      role_key: programme.role_key || null,
      campus_name: programme.campus_name || null,
      graduation_year: programme.graduation_year ? Number(programme.graduation_year) : null,
      application_url: programme.application_url || null,
      closes_at: programme.closes_at ? new Date(programme.closes_at).toISOString() : null,
      pay_min: programme.pay_min ? Number(programme.pay_min) : null,
      pay_max: programme.pay_max ? Number(programme.pay_max) : null,
      pay_basis: programme.pay_basis || null
    }), "Programme saved as a draft. Review its official source before publication.");
    if (saved) setProgramme(emptyProgramme);
  }

  const sources = data?.ready ? data.sources : [];
  const programmes = data?.ready ? data.programmes : [];
  const approvedSources = new Set(sources.filter((item) => item.access_status === "approved").map((item) => item.id));
  const published = programmes.filter((item) => item.publication_status === "published");
  const payRows = published.filter((item) => approvedSources.has(item.source_id) && item.verified_at && Date.now() - Date.parse(item.verified_at) <= 7 * 24 * 60 * 60 * 1000 && (item.pay_min != null || item.pay_max != null));
  const marketUnavailable = data?.ready ? "No records have been entered yet." : error || data?.message || "The market registry is loading.";
  const registryStatus = data?.ready ? "Registry available" : !data && !error ? "Loading" : "Data unavailable";

  return <>
    <AdminDashboardSection id="admin-pathways" title="Hiring pathways and deadlines" status={registryStatus}
      purpose="Tracks the programme and campus routes that could be attached to a student's roadmap."
      method="Reads the latest 100 programme editions from the reviewed registry. Publication requires an approved source and fact review; student matching also checks verification age, date, role, channel and cohort.">
      {error && <p className="form-error">{error}</p>}
      {!data?.ready ? <div className="admin-dashboard-empty">{marketUnavailable}</div> : <>
        <div className="admin-dashboard-metrics"><DashboardMetric label="Programme editions shown" value={programmes.length} /><DashboardMetric label="Published" value={published.length} /><DashboardMetric label="Drafts awaiting review" value={programmes.filter((item) => item.publication_status === "draft").length} /><DashboardMetric label="Campus records" value={programmes.filter((item) => item.channel === "campus").length} /></div>
        <h3>Hiring channels in registry</h3><DashboardBars items={["national_programme", "campus", "internship_programme"].map((channel) => ({ label: channel.replaceAll("_", " "), value: programmes.filter((item) => item.channel === channel).length }))} empty="No hiring programme editions have been entered." />
        <div className="admin-dashboard-table-wrap"><table className="admin-dashboard-table"><thead><tr><th>Employer / track</th><th>Channel</th><th>Status</th><th>Last verified</th><th>Closes</th></tr></thead><tbody>
          {programmes.map((item) => <tr key={item.id}><td>{item.employer} · {item.name}<small>{item.edition}</small></td><td>{item.channel.replaceAll("_", " ")}</td><td>{item.publication_status}</td><td>{item.verified_at ? new Date(item.verified_at).toLocaleDateString() : "Never"}</td><td>{item.closes_at ? new Date(item.closes_at).toLocaleDateString() : "Unknown"}</td></tr>)}
        </tbody></table></div>
      </>}
    </AdminDashboardSection>

    <CareerMarketObservatory sources={sources} refreshSources={refresh} />

    <AdminDashboardSection id="admin-programme-pay" title="Programme pay records" status={!data && !error ? "Loading" : payRows.length ? "Official programme records" : "Comparable data unavailable"}
      purpose="Shows pay disclosed for individual reviewed programmes. Later it can compare compatible salary tiers and authorized campus outcomes."
      method="Only recently verified published programme records from approved sources are listed here. Annual CTC, annual base and monthly stipend remain separate; no blended fresher median is calculated.">
      {!data?.ready ? <div className="admin-dashboard-empty">{marketUnavailable}</div> : <>
        <div className="admin-dashboard-metrics"><DashboardMetric label="Published programmes shown" value={published.length} /><DashboardMetric label="Current reviewed records with pay" value={payRows.length} /><DashboardMetric label="Published without disclosed pay" value={published.filter((item) => item.pay_min == null && item.pay_max == null).length} /></div>
        {payRows.length === 0 ? <div className="admin-dashboard-empty">No current reviewed programme pay records. Salary comparisons and outcome distributions are unavailable.</div> : <div className="admin-dashboard-table-wrap"><table className="admin-dashboard-table"><thead><tr><th>Employer / track</th><th>Disclosed pay</th><th>Basis</th><th>Verified</th></tr></thead><tbody>
          {payRows.map((item) => <tr key={item.id}><td>{item.employer} · {item.name}<small>{item.edition}</small></td><td>{formatPay(item.pay_min, item.pay_currency)}{item.pay_max != null && item.pay_max !== item.pay_min ? ` – ${formatPay(item.pay_max, item.pay_currency)}` : ""}</td><td>{item.pay_basis?.replaceAll("_", " ") || "Not stated"}</td><td>{item.verified_at ? new Date(item.verified_at).toLocaleDateString() : "Never"}</td></tr>)}
        </tbody></table></div>}
      </>}
    </AdminDashboardSection>

    <AdminDashboardSection id="admin-sources" title="Source reliability and coverage" status={registryStatus}
      purpose="Shows which evidence sources have been reviewed and where collection coverage is still missing."
      method="Reads the latest 100 source-registry records and access reviews. Collector runs and failures are shown separately in Collection health; neither view establishes representativeness.">
      {!data?.ready ? <div className="admin-dashboard-empty">{marketUnavailable}</div> : <>
        <div className="admin-dashboard-metrics"><DashboardMetric label="Sources shown" value={sources.length} /><DashboardMetric label="Approved" value={sources.filter((item) => item.access_status === "approved").length} /><DashboardMetric label="Pending review" value={sources.filter((item) => item.access_status === "pending").length} /><DashboardMetric label="Rejected" value={sources.filter((item) => item.access_status === "rejected").length} /></div>
        <div className="admin-dashboard-table-wrap"><table className="admin-dashboard-table"><thead><tr><th>Source</th><th>Type</th><th>Access review</th><th>Last checked</th><th>Coverage</th></tr></thead><tbody>
          {sources.map((item) => <tr key={item.id}><td><a href={item.url} target="_blank" rel="noopener noreferrer">{item.name}</a></td><td>{item.source_type}</td><td>{item.access_status}</td><td>{item.last_checked_at ? new Date(item.last_checked_at).toLocaleDateString() : "Never"}</td><td>{item.coverage_notes || "Not described"}</td></tr>)}
        </tbody></table></div>
      </>}
    </AdminDashboardSection>

    <section className="panel" id="admin-registry-editor">
    <div className="panel-header"><div><p className="eyebrow">Career data operations</p><h2>Review and edit the source registry</h2></div><button className="ghost-button" onClick={() => void refresh()}>Refresh</button></div>
    <p>Records are private until source access and programme facts are reviewed. A published record expires from student matching after seven days without re-verification.</p>
    {error && <p className="form-error">{error}</p>}{message && <p className="saving-note">{message}</p>}
    {!data && <p>Loading the registry…</p>}
    {data && !data.ready && <p className="form-error">{data.message}</p>}
    {data?.ready && <>
      <p>{data.sources.length} sources shown · {data.programmes.length} programme editions shown · {data.programmes.filter((item) => item.publication_status === "published").length} published.</p>
      <details><summary>Add a source</summary><form className="planner-form-grid" onSubmit={addSource}>
        <label>Source name<input required minLength={2} value={source.name} onChange={(event) => setSource({ ...source, name: event.target.value })} /></label>
        <label>Type<select value={source.source_type} onChange={(event) => setSource({ ...source, source_type: event.target.value })}><option value="employer">Employer</option><option value="university">University</option><option value="ats">ATS</option><option value="report">Report</option><option value="vendor">Vendor</option></select></label>
        <label className="planner-wide">Official URL<input type="url" required value={source.url} onChange={(event) => setSource({ ...source, url: event.target.value })} /></label>
        <label className="planner-wide">Coverage and limitations<textarea value={source.coverage_notes} onChange={(event) => setSource({ ...source, coverage_notes: event.target.value })} /></label>
        <button className="dark-button" disabled={busy}>Save pending source</button>
      </form></details>
      <div className="admin-grid">{data.sources.map((item) => <article className="admin-card" key={item.id}>
        <strong>{item.name}</strong><p>{item.source_type} · {item.access_status}</p><p><a href={item.url} target="_blank" rel="noopener noreferrer">Open source</a></p><small>{item.coverage_notes || "Coverage not described"}</small>
        <div><textarea aria-label={`Access review note for ${item.name}`} placeholder="Document what access and use were reviewed (20+ characters)" value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} />{item.access_status !== "approved" && <button className="ghost-button" disabled={busy || reviewNote.trim().length < 20} onClick={() => token && void run(() => api.reviewCareerMarketSource(token, item.id, "approved", reviewNote), "Source approved for this pilot.")}>Approve source</button>}{item.access_status === "approved" && <button className="ghost-button" disabled={busy || reviewNote.trim().length < 20} onClick={() => token && void run(() => api.reviewCareerMarketSource(token, item.id, "rejected", reviewNote), "Source access revoked; its programmes are hidden from students.")}>Revoke approval</button>}</div>
      </article>)}</div>
      <details><summary>Add a programme edition</summary><form className="planner-form-grid" onSubmit={addProgramme}>
        <label>Source<select required value={programme.source_id} onChange={(event) => setProgramme({ ...programme, source_id: event.target.value })}><option value="">Choose source</option>{data.sources.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Employer<input required value={programme.employer} onChange={(event) => setProgramme({ ...programme, employer: event.target.value })} /></label>
        <label>Programme/track<input required value={programme.name} onChange={(event) => setProgramme({ ...programme, name: event.target.value })} /></label>
        <label>Edition/cohort<input required placeholder="e.g. 2026 batch" value={programme.edition} onChange={(event) => setProgramme({ ...programme, edition: event.target.value })} /></label>
        <label>Channel<select value={programme.channel} onChange={(event) => setProgramme({ ...programme, channel: event.target.value })}><option value="national_programme">National programme</option><option value="campus">Campus drive</option><option value="internship_programme">Internship programme</option></select></label>
        <label>Role<select value={programme.role_key} onChange={(event) => setProgramme({ ...programme, role_key: event.target.value })}><option value="">Broad/unknown</option><option value="backend_developer">Backend</option><option value="data_analyst">Data analyst</option><option value="applied_ml_engineer">Applied AI/ML</option></select></label>
        {programme.channel === "campus" && <label>Campus<input required value={programme.campus_name} onChange={(event) => setProgramme({ ...programme, campus_name: event.target.value })} /></label>}
        <label>Graduation year, if restricted<input type="number" min="2000" max="2100" value={programme.graduation_year} onChange={(event) => setProgramme({ ...programme, graduation_year: event.target.value })} /></label>
        <label className="planner-wide">Eligibility from source<textarea required value={programme.eligibility_text} onChange={(event) => setProgramme({ ...programme, eligibility_text: event.target.value })} /></label>
        <label className="planner-wide">Assessment stages from source<textarea required value={programme.assessment_text} onChange={(event) => setProgramme({ ...programme, assessment_text: event.target.value })} /></label>
        <label>Official application URL<input type="url" required value={programme.application_url} onChange={(event) => setProgramme({ ...programme, application_url: event.target.value })} /></label>
        <label>Closes (local time, if published)<input type="datetime-local" value={programme.closes_at} onChange={(event) => setProgramme({ ...programme, closes_at: event.target.value })} /></label>
        <label>Disclosed pay from (₹)<input type="number" min="0" step="1" value={programme.pay_min} onChange={(event) => setProgramme({ ...programme, pay_min: event.target.value })} /></label>
        <label>Disclosed pay to (₹)<input type="number" min="0" step="1" value={programme.pay_max} onChange={(event) => setProgramme({ ...programme, pay_max: event.target.value })} /></label>
        <label>Pay basis<select value={programme.pay_basis} required={Boolean(programme.pay_min || programme.pay_max)} onChange={(event) => setProgramme({ ...programme, pay_basis: event.target.value })}><option value="">Not disclosed</option><option value="annual_ctc">Annual CTC</option><option value="annual_base">Annual base</option><option value="monthly_stipend">Monthly stipend</option></select></label>
        <button className="dark-button" disabled={busy}>Save draft programme</button>
      </form></details>
      <div className="admin-grid">{data.programmes.map((item) => <article className="admin-card" key={item.id}>
        <strong>{item.employer} · {item.name}</strong><p>{item.edition} · {item.channel.replaceAll("_", " ")} · {item.publication_status}</p><small>Source: {item.source_name} · Last verified {item.verified_at ? new Date(item.verified_at).toLocaleDateString() : "never"}</small>
        {item.publication_status !== "expired" && <div><textarea aria-label={`Fact review note for ${item.name}`} placeholder="Describe the official page and facts checked (20+ characters)" value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} /><button className="ghost-button" disabled={busy || reviewNote.trim().length < 20} onClick={() => token && void run(() => api.publishCareerProgramme(token, item.id, reviewNote), item.publication_status === "draft" ? "Programme published after review." : "Programme facts re-verified.")}>{item.publication_status === "draft" ? "Publish reviewed facts" : "Re-verify unchanged facts"}</button></div>}
        {item.publication_status === "published" && <button className="ghost-button" disabled={busy} onClick={() => token && void run(() => api.expireCareerProgramme(token, item.id), "Programme expired.")}>Expire record</button>}
      </article>)}</div>
    </>}
  </section></>;
}
