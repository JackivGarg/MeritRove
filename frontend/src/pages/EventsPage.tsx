import { useEffect, useState } from "react";
import { CalendarCheck2, CalendarDays, MapPin, Video } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../components/StateBlock";
import type { PlatformEvent } from "../types";

export function EventsPage() {
  const { token } = useAuth();
  const [events, setEvents] = useState<PlatformEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    if (!token) return;
    api.events(token).then((result) => setEvents(result.events)).catch((exc) => setError(exc instanceof Error ? exc.message : "Could not load events")).finally(() => setLoading(false));
  }, [token]);

  async function toggleInterest(event: PlatformEvent) {
    if (!token) return;
    setBusyId(event.id);
    try {
      await api.setEventInterest(token, event.id, !event.interested);
      setEvents((current) => current.map((row) => row.id === event.id ? { ...row, interested: !row.interested } : row));
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not update event interest");
    } finally {
      setBusyId(null);
    }
  }

  const upcoming = events.filter((event) => event.status === "upcoming");
  const past = events.filter((event) => event.status === "past");
  return (
    <section className="page-grid events-page">
      <div className="page-hero slim"><p className="eyebrow">Events</p><h1>What is happening around your career journey?</h1><p>Browse controlled career activities and register interest. Students cannot create or edit platform events.</p></div>
      {loading && <LoadingBlock label="Loading events..." />}
      {error && <ErrorBlock message={error} />}
      {!loading && !error && upcoming.length === 0 && <EmptyBlock title="No upcoming events" body="New resume clinics, practice days, and mentor sessions will appear here." />}
      <section className="event-section"><div className="panel-header"><div><p className="eyebrow">Upcoming</p><h2>Plan your next activity</h2></div><CalendarDays size={22} /></div><div className="event-grid">{upcoming.map((event) => <EventCard key={event.id} event={event} busy={busyId === event.id} onToggle={() => toggleInterest(event)} />)}</div></section>
      {past.length > 0 && <section className="event-section"><div className="panel-header"><div><p className="eyebrow">Past</p><h2>Previous activities</h2></div></div><div className="event-grid">{past.map((event) => <EventCard key={event.id} event={event} busy={false} onToggle={() => undefined} />)}</div></section>}
    </section>
  );
}
function EventCard({ event, busy, onToggle }: { event: PlatformEvent; busy: boolean; onToggle: () => void }) {
  const date = new Date(event.starts_at);
  return <article className="event-card"><div className="event-date"><strong>{date.getDate()}</strong><span>{date.toLocaleDateString(undefined, { month: "short" })}</span></div><div className="event-content"><span className="mode-chip">{event.event_type}</span><h3>{event.title}</h3><p>{event.description}</p><div className="event-meta"><span>{event.is_virtual ? <Video size={15} /> : <MapPin size={15} />}{event.location || "Details soon"}</span><span><CalendarCheck2 size={15} />{date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}</span></div>{event.status === "upcoming" && <button className={event.interested ? "ghost-button" : "dark-button"} disabled={busy} onClick={onToggle}>{event.interested ? "Interested ✓" : "Register interest"}</button>}</div></article>;
}
