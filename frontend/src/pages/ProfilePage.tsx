import { useEffect, useState } from "react";
import { BarChart3, FileCheck2, LockKeyhole, Save, ShieldCheck, UserRound } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ErrorBlock, LoadingBlock } from "../components/StateBlock";
import { navigate } from "../router";
import type { CandidateProfile } from "../types";

export function ProfilePage() {
  const { token, refreshIdentity } = useAuth();
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [targetRoles, setTargetRoles] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!token) return;
    api.profile(token).then((result) => {
      setProfile(result);
      setTargetRoles(result.target_roles.join(", "));
    }).catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load profile"));
  }, [token]);

  function update<K extends keyof CandidateProfile>(field: K, value: CandidateProfile[K]) {
    setProfile((current) => current ? { ...current, [field]: value } : current);
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!token || !profile) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await api.updateProfile(token, {
        name: profile.name,
        phone: profile.phone || null,
        university: profile.university || null,
        degree: profile.degree || null,
        graduation_year: profile.graduation_year,
        target_roles: targetRoles.split(",").map((item) => item.trim()).filter(Boolean),
        skills: profile.skills || null,
        experience: profile.experience || null,
        linkedin_url: profile.linkedin_url || null,
        github_url: profile.github_url || null,
        bio: profile.bio || null
      });
      setProfile(saved);
      setTargetRoles(saved.target_roles.join(", "));
      await refreshIdentity();
      setNotice("Profile saved. Future practice can now use these career targets.");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not save profile");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="page-grid profile-page">
      <div className="page-hero slim"><p className="eyebrow">Profile</p><h1>Your private career workspace.</h1><p>Keep your role targets and career context in one place. Sharing remains off unless you explicitly opt in later.</p></div>
      {error && <ErrorBlock message={error} />}
      {notice && <div className="success-banner">{notice}</div>}
      {!profile && !error && <LoadingBlock label="Loading your private profile..." />}
      {profile && <>
        <div className="profile-layout editable-profile-layout">
          <section className="profile-card"><div className="profile-avatar"><UserRound size={30} /></div><h2>{profile.name}</h2><span>{profile.email}</span><em>{profile.completion_percent}% complete</em><div className="profile-completion"><i style={{ width: `${profile.completion_percent}%` }} /></div></section>
          <section className="panel profile-privacy"><ShieldCheck size={27} /><div><p className="eyebrow">Privacy status</p><h2>Private by default</h2><p>Your reports, resume reviews, readiness evidence, and community activity are not recruiter-visible.</p></div></section>
        </div>
        <form className="panel profile-form" onSubmit={save}>
          <div className="panel-header"><div><p className="eyebrow">Career context</p><h2>Edit your profile</h2></div><button className="dark-button" disabled={saving}><Save size={16} /> {saving ? "Saving" : "Save profile"}</button></div>
          <div className="profile-field-grid">
            <label>Full name<input value={profile.name} onChange={(event) => update("name", event.target.value)} minLength={2} maxLength={180} required /></label>
            <label>Email<input value={profile.email} disabled /></label>
            <label>Phone<input value={profile.phone} onChange={(event) => update("phone", event.target.value)} maxLength={40} /></label>
            <label>University<input value={profile.university} onChange={(event) => update("university", event.target.value)} maxLength={180} /></label>
            <label>Degree<input value={profile.degree} onChange={(event) => update("degree", event.target.value)} maxLength={180} /></label>
            <label>Graduation year<input type="number" min={2000} max={2100} value={profile.graduation_year || ""} onChange={(event) => update("graduation_year", event.target.value ? Number(event.target.value) : null)} /></label>
            <label className="profile-field-wide">Target roles <small>separate with commas</small><input value={targetRoles} onChange={(event) => setTargetRoles(event.target.value)} placeholder="Backend engineer, Data analyst" /></label>
            <label className="profile-field-wide">Skills<textarea value={profile.skills} onChange={(event) => update("skills", event.target.value)} rows={3} maxLength={1000} /></label>
            <label className="profile-field-wide">Experience and projects<textarea value={profile.experience} onChange={(event) => update("experience", event.target.value)} rows={4} maxLength={1000} /></label>
            <label>LinkedIn URL<input type="url" value={profile.linkedin_url} onChange={(event) => update("linkedin_url", event.target.value)} placeholder="https://linkedin.com/in/..." /></label>
            <label>GitHub URL<input type="url" value={profile.github_url} onChange={(event) => update("github_url", event.target.value)} placeholder="https://github.com/..." /></label>
            <label className="profile-field-wide">Short bio<textarea value={profile.bio} onChange={(event) => update("bio", event.target.value)} rows={3} maxLength={1000} /></label>
          </div>
        </form>
      </>}
      <div className="profile-action-grid"><button onClick={() => navigate("readiness")}><BarChart3 /><span><strong>Placement readiness</strong><small>Review verified evidence and your next action.</small></span></button><button onClick={() => navigate("resume")}><FileCheck2 /><span><strong>Resume evidence</strong><small>Run a separate resume analysis.</small></span></button><button disabled><LockKeyhole /><span><strong>Career Passport</strong><small>Visibility controls are coming later.</small></span></button></div>
    </section>
  );
}
