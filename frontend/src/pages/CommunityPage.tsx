import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Bookmark, BookmarkCheck, Flag, Heart, LoaderCircle, MessageCircle, Pencil, Plus, Search, Send, Share2, Sparkles, Trash2, Users, Zap } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { CommunityCircles } from "../components/CommunityCircles";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "../components/StateBlock";
import { hashParams } from "../router";
import type { CommunityComment, CommunityDetail, CommunityFeedDetail, CommunityPost, CommunitySummary } from "../types";

type CommunityView = "community" | "feed" | "bookmarks" | "circles";

interface CommunityMemory {
  token: string | null;
  catalog: CommunitySummary[];
  catalogLoaded: boolean;
  selectedSlug: string | null;
  view: CommunityView;
  details: Map<string, CommunityDetail>;
  feed: CommunityFeedDetail | null;
  bookmarks: CommunityPost[];
  bookmarksLoaded: boolean;
  comments: Map<number, CommunityComment[]>;
  searchDraft: string;
  search: string;
  tag: string;
  sort: "recent" | "popular";
  scrollY: number;
}

function createCommunityMemory(token: string | null): CommunityMemory {
  return { token, catalog: [], catalogLoaded: false, selectedSlug: null, view: "community", details: new Map(), feed: null, bookmarks: [], bookmarksLoaded: false, comments: new Map(), searchDraft: "", search: "", tag: "", sort: "recent", scrollY: 0 };
}

let communityMemory = createCommunityMemory(null);

function memoryFor(token: string | null): CommunityMemory {
  if (communityMemory.token !== token) communityMemory = createCommunityMemory(token);
  return communityMemory;
}

function detailMemoryKey(slug: string, query: string, tag: string, sort: "recent" | "popular") {
  return `${slug}:${query.trim().toLowerCase()}:${tag.trim().toLowerCase()}:${sort}`;
}

const DISCUSSION_STARTERS: Record<string, Array<{ title: string; body: string; tags: string }>> = {
  "ai-ml": [
    { title: "Looking for feedback on my ML project", body: "I am building an ML project and would value feedback on the problem statement, data, and evaluation approach.", tags: "project, machine-learning" },
    { title: "What should I learn next for AI / ML?", body: "Here is what I have covered so far. What would be the most useful next concept or project to build?", tags: "learning, roadmap" },
  ],
  dsa: [
    { title: "Can someone review my DSA approach?", body: "I solved this problem with the following approach. I would appreciate feedback on correctness, complexity, and edge cases.", tags: "dsa, problem-solving" },
    { title: "What helped you improve consistency in DSA?", body: "I am looking for realistic routines, revision methods, and resources that helped other students practise consistently.", tags: "dsa, consistency" },
  ],
  placements: [
    { title: "How are you structuring your placement preparation?", body: "I am planning my next few weeks and would like to compare a practical preparation plan with other students.", tags: "placements, preparation" },
    { title: "Resource recommendation for placement preparation", body: "Please share resources that were genuinely useful and explain which stage of preparation they helped with.", tags: "placements, resources" },
  ],
  "bennett-careers": [
    { title: "How should a lab-booking API handle competing requests?", body: "I am building a campus lab-booking API. How would you test what happens when two students request the same slot at the same time?", tags: "campus, api, project" },
    { title: "Campus opportunity or useful career update", body: "Share the key details, source, deadline if applicable, and who this might help. Please avoid personal contact details.", tags: "campus, opportunity" },
    { title: "Looking for peer accountability", body: "I am looking for a small, constructive group to stay consistent with placement preparation this week.", tags: "campus, accountability" },
  ],
};

export function CommunityPage() {
  const { token } = useAuth();
  const params = useMemo(() => hashParams(), []);
  const memory = memoryFor(token);
  const requestedSlug = params.get("space");
  const initialSlug = requestedSlug || memory.selectedSlug;
  const initialView = requestedSlug ? "community" : params.get("view") === "circles" ? "circles" : memory.view;
  const focusedPostId = Number(params.get("post")) || null;
  const [communities, setCommunities] = useState<CommunitySummary[]>(memory.catalog);
  const [selectedSlug, setSelectedSlug] = useState<string | null>(initialSlug);
  const [view, setView] = useState<CommunityView>(initialView);
  const [detail, setDetail] = useState<CommunityDetail | null>(() => initialSlug ? memory.details.get(detailMemoryKey(initialSlug, memory.search, memory.tag, memory.sort)) || null : null);
  const [feed, setFeed] = useState<CommunityFeedDetail | null>(memory.feed);
  const [bookmarks, setBookmarks] = useState<CommunityPost[]>(memory.bookmarks);
  const [comments, setComments] = useState<Record<number, CommunityComment[]>>(() => Object.fromEntries(memory.comments));
  const [openComments, setOpenComments] = useState<number | null>(null);
  const [commentsLoading, setCommentsLoading] = useState<Set<number>>(new Set());
  const [postFormOpen, setPostFormOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [tags, setTags] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [searchDraft, setSearchDraft] = useState(memory.searchDraft);
  const [search, setSearch] = useState(memory.search);
  const [tag, setTag] = useState(memory.tag);
  const [sort, setSort] = useState<"recent" | "popular">(memory.sort);
  const [catalogLoading, setCatalogLoading] = useState(!memory.catalogLoaded);
  const [detailLoading, setDetailLoading] = useState(false);
  const [feedLoading, setFeedLoading] = useState(false);
  const [bookmarksLoading, setBookmarksLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [reactionPending, setReactionPending] = useState<Set<number>>(new Set());
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const detailRequestId = useRef(0);
  const feedRequestId = useRef(0);

  const clearComposer = useCallback(() => {
    setPostFormOpen(false);
    setTitle("");
    setBody("");
    setTags("");
  }, []);

  const closePostInteraction = useCallback(() => {
    clearComposer();
    setOpenComments(null);
    setCommentBody("");
  }, [clearComposer]);

  const loadCatalog = useCallback(async () => {
    if (!token) return;
    const apply = (result: { communities: CommunitySummary[] }) => {
      memory.catalog = result.communities;
      memory.catalogLoaded = true;
      setCommunities(result.communities);
      setSelectedSlug((current) => current || result.communities.find((item) => item.joined)?.slug || result.communities[0]?.slug || null);
    };
    apply(await api.communities(token, apply));
  }, [token, memory]);

  const loadDetail = useCallback(async (slug: string) => {
    if (!token) return;
    const requestId = ++detailRequestId.current;
    const key = detailMemoryKey(slug, search, tag, sort);
    const remembered = memory.details.get(key);
    if (remembered) setDetail(remembered);
    setDetailLoading(!remembered);
    const apply = (result: CommunityDetail) => {
      memory.details.set(key, result);
      if (requestId === detailRequestId.current) setDetail(result);
    };
    try {
      apply(await api.community(token, slug, { query: search, tag, sort, onBackgroundUpdate: apply }));
    } finally {
      if (requestId === detailRequestId.current) setDetailLoading(false);
    }
  }, [token, search, tag, sort, memory]);

  const loadFeed = useCallback(async () => {
    if (!token) return;
    const requestId = ++feedRequestId.current;
    if (memory.feed) setFeed(memory.feed);
    setFeedLoading(!memory.feed);
    const apply = (result: CommunityFeedDetail) => {
      memory.feed = result;
      if (requestId === feedRequestId.current) setFeed(result);
    };
    try {
      apply(await api.communityFeed(token, { onBackgroundUpdate: apply }));
    } finally {
      if (requestId === feedRequestId.current) setFeedLoading(false);
    }
  }, [token, memory]);

  const loadBookmarks = useCallback(async () => {
    if (!token) return;
    if (memory.bookmarksLoaded) setBookmarks(memory.bookmarks);
    setBookmarksLoading(!memory.bookmarksLoaded);
    const apply = (result: { posts: CommunityPost[] }) => {
      memory.bookmarks = result.posts;
      memory.bookmarksLoaded = true;
      setBookmarks(result.posts);
    };
    try {
      apply(await api.communityBookmarks(token, apply));
    } finally {
      setBookmarksLoading(false);
    }
  }, [token, memory]);

  useEffect(() => {
    setCatalogLoading(!memory.catalogLoaded);
    loadCatalog().catch((exc) => setError(message(exc))).finally(() => setCatalogLoading(false));
  }, [loadCatalog, memory]);

  useEffect(() => {
    if (!selectedSlug || view !== "community") return;
    setError("");
    loadDetail(selectedSlug).catch((exc) => setError(message(exc)));
  }, [selectedSlug, view, loadDetail]);

  useEffect(() => {
    if (view !== "feed") return;
    setError("");
    loadFeed().catch((exc) => setError(message(exc)));
  }, [view, loadFeed]);

  useEffect(() => {
    if (view !== "bookmarks") return;
    setError("");
    loadBookmarks().catch((exc) => setError(message(exc)));
  }, [view, loadBookmarks]);

  useEffect(() => {
    memory.catalog = communities;
    memory.selectedSlug = selectedSlug;
    memory.view = view;
    if (detail && selectedSlug) memory.details.set(detailMemoryKey(selectedSlug, search, tag, sort), detail);
    memory.feed = feed;
    memory.bookmarks = bookmarks;
    memory.comments = new Map(Object.entries(comments).map(([postId, rows]) => [Number(postId), rows]));
    memory.searchDraft = searchDraft;
    memory.search = search;
    memory.tag = tag;
    memory.sort = sort;
  }, [communities, selectedSlug, view, detail, feed, bookmarks, comments, searchDraft, search, tag, sort, memory]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => window.scrollTo({ top: memory.scrollY }));
    return () => {
      window.cancelAnimationFrame(frame);
      memory.scrollY = window.scrollY;
    };
  }, [memory]);

  useEffect(() => {
    if (!notice) return;
    const timeoutId = window.setTimeout(() => setNotice(""), 3600);
    return () => window.clearTimeout(timeoutId);
  }, [notice]);

  useEffect(() => {
    if (view !== "community" || !token || !focusedPostId || !detail) return;
    if (detail.posts.some((post) => post.id === focusedPostId)) {
      void showCommentsFor(focusedPostId, false);
      return;
    }
    api.communityPost(token, focusedPostId).then(({ post }) => {
      if (post.community_id === detail.community.id) {
        setDetail((current) => current ? { ...current, posts: [post, ...current.posts] } : current);
        void showCommentsFor(post.id, false);
      }
    }).catch(() => setNotice("The shared post is no longer available in this community."));
  // The post is only fetched after the selected community has loaded.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, focusedPostId, view, detail?.community.id]);

  function updatePostEverywhere(postId: number, updater: (post: CommunityPost) => CommunityPost) {
    setDetail((current) => current ? { ...current, posts: current.posts.map((post) => post.id === postId ? updater(post) : post) } : current);
    setFeed((current) => current ? { ...current, posts: current.posts.map((post) => post.id === postId ? updater(post) : post) } : current);
    setBookmarks((current) => current.map((post) => post.id === postId ? updater(post) : post));
  }

  function removePostEverywhere(postId: number) {
    setDetail((current) => current ? { ...current, posts: current.posts.filter((post) => post.id !== postId) } : current);
    setFeed((current) => current ? { ...current, posts: current.posts.filter((post) => post.id !== postId) } : current);
    setBookmarks((current) => current.filter((post) => post.id !== postId));
    setOpenComments((current) => current === postId ? null : current);
  }

  function selectCommunity(slug: string) {
    if (view === "community" && selectedSlug === slug) return;
    closePostInteraction();
    setSearchDraft("");
    setSearch("");
    setTag("");
    setView("community");
    setSelectedSlug(slug);
    setDetail(memory.details.get(detailMemoryKey(slug, "", "", sort)) || null);
  }

  function openFeed() {
    if (view === "feed") return;
    closePostInteraction();
    setView("feed");
    setError("");
  }

  function openBookmarks() {
    if (view === "bookmarks") return;
    closePostInteraction();
    setView("bookmarks");
    setError("");
  }

  function openCircles() {
    if (view === "circles") return;
    closePostInteraction();
    setView("circles");
    setError("");
  }

  async function toggleMembership() {
    if (!token || !detail) return;
    const wasJoined = detail.community.joined;
    const memberCountDelta = wasJoined ? -1 : 1;
    setBusy(true);
    setError("");
    setDetail((current) => current ? { ...current, community: { ...current.community, joined: !wasJoined, member_count: Math.max(0, current.community.member_count + memberCountDelta) }, posts: current.posts.map((post) => ({ ...post, viewer_joined: !wasJoined })) } : current);
    setCommunities((current) => current.map((community) => community.id === detail.community.id ? { ...community, joined: !wasJoined, member_count: Math.max(0, community.member_count + memberCountDelta) } : community));
    if (wasJoined) closePostInteraction();
    try {
      if (wasJoined) await api.leaveCommunity(token, detail.community.slug);
      else await api.joinCommunity(token, detail.community.slug);
      await loadCatalog();
    } catch (exc) {
      setDetail((current) => current ? { ...current, community: { ...current.community, joined: wasJoined, member_count: Math.max(0, current.community.member_count - memberCountDelta) }, posts: current.posts.map((post) => ({ ...post, viewer_joined: wasJoined })) } : current);
      setCommunities((current) => current.map((community) => community.id === detail.community.id ? { ...community, joined: wasJoined, member_count: Math.max(0, community.member_count - memberCountDelta) } : community));
      setError(message(exc));
    } finally { setBusy(false); }
  }

  async function submitPost(event: React.FormEvent) {
    event.preventDefault();
    if (!token || !detail || !detail.community.joined) return;
    setBusy(true);
    setError("");
    try {
      const created = await api.createCommunityPost(token, detail.community.slug, title.trim(), body.trim(), parseTags(tags));
      setDetail((current) => current ? { ...current, posts: [created, ...current.posts], community: { ...current.community, post_count: current.community.post_count + 1 } } : current);
      setCommunities((current) => current.map((community) => community.id === detail.community.id ? { ...community, post_count: community.post_count + 1 } : community));
      clearComposer();
      setNotice("Your discussion is live.");
    } catch (exc) { setError(message(exc)); } finally { setBusy(false); }
  }

  async function showCommentsFor(postId: number, toggle = true) {
    if (!token) return;
    if (toggle && openComments === postId) { setOpenComments(null); return; }
    setOpenComments(postId);
    const remembered = comments[postId] || memory.comments.get(postId);
    if (remembered) setComments((current) => ({ ...current, [postId]: remembered }));
    if (!remembered) setCommentsLoading((current) => new Set(current).add(postId));
    const apply = (result: { comments: CommunityComment[] }) => {
      memory.comments.set(postId, result.comments);
      setComments((current) => ({ ...current, [postId]: result.comments }));
    };
    try {
      apply(await api.communityComments(token, postId, apply));
    } catch (exc) { setError(message(exc)); }
    finally {
      setCommentsLoading((current) => {
        const next = new Set(current);
        next.delete(postId);
        return next;
      });
    }
  }

  async function submitComment(postId: number) {
    if (!token || !commentBody.trim()) return;
    setBusy(true);
    setError("");
    try {
      const created = await api.createCommunityComment(token, postId, commentBody.trim());
      setComments((current) => ({ ...current, [postId]: [...(current[postId] || []), created] }));
      updatePostEverywhere(postId, (post) => ({ ...post, comment_count: post.comment_count + 1 }));
      setCommentBody("");
    } catch (exc) { setError(message(exc)); } finally { setBusy(false); }
  }

  async function toggleReaction(post: CommunityPost, reaction: "like" | "bookmark") {
    if (!token || !post.viewer_joined || reactionPending.has(post.id)) return;
    const next = reaction === "like" ? !post.liked : !post.bookmarked;
    const original = post;
    setReactionPending((current) => new Set(current).add(post.id));
    updatePostEverywhere(post.id, (current) => reaction === "like" ? { ...current, liked: next, like_count: Math.max(0, current.like_count + (next ? 1 : -1)) } : { ...current, bookmarked: next });
    if (reaction === "bookmark" && !next) setBookmarks((current) => current.filter((row) => row.id !== post.id));
    try {
      await api.updateCommunityReaction(token, post.id, reaction, next);
    } catch (exc) {
      updatePostEverywhere(post.id, () => original);
      if (reaction === "bookmark" && original.bookmarked) setBookmarks((current) => current.some((row) => row.id === original.id) ? current : [original, ...current]);
      setError(message(exc));
    } finally {
      setReactionPending((current) => {
        const pending = new Set(current);
        pending.delete(post.id);
        return pending;
      });
    }
  }

  async function editPost(post: CommunityPost) {
    if (!token) return;
    const nextTitle = window.prompt("Edit post title", post.title);
    if (nextTitle === null) return;
    const nextBody = window.prompt("Edit post body", post.body);
    if (nextBody === null) return;
    const nextTags = window.prompt("Tags separated by commas", post.tags.join(", "));
    try {
      const updated = await api.updateCommunityPost(token, post.id, nextTitle, nextBody, parseTags(nextTags || ""));
      updatePostEverywhere(post.id, () => updated);
    } catch (exc) { setError(message(exc)); }
  }

  async function removePost(postId: number) {
    if (!token || !window.confirm("Delete this community post?")) return;
    try {
      await api.deleteCommunityPost(token, postId);
      removePostEverywhere(postId);
    } catch (exc) { setError(message(exc)); }
  }

  async function editComment(comment: CommunityComment) {
    if (!token) return;
    const nextBody = window.prompt("Edit comment", comment.body);
    if (!nextBody) return;
    try {
      const updated = await api.updateCommunityComment(token, comment.id, nextBody);
      setComments((current) => ({ ...current, [comment.post_id]: (current[comment.post_id] || []).map((row) => row.id === comment.id ? { ...row, ...updated } : row) }));
    } catch (exc) { setError(message(exc)); }
  }

  async function removeComment(comment: CommunityComment) {
    if (!token || !window.confirm("Delete this comment?")) return;
    try {
      await api.deleteCommunityComment(token, comment.id);
      setComments((current) => ({ ...current, [comment.post_id]: (current[comment.post_id] || []).filter((row) => row.id !== comment.id) }));
      updatePostEverywhere(comment.post_id, (post) => ({ ...post, comment_count: Math.max(0, post.comment_count - 1) }));
    } catch (exc) { setError(message(exc)); }
  }

  async function reportPost(postId: number) {
    if (!token) return;
    const reason = window.prompt("Briefly explain why moderators should review this post", "Please review this community post.");
    if (!reason) return;
    try { await api.reportCommunityPost(token, postId, reason); setNotice("Report sent privately to moderators."); }
    catch (exc) { setError(message(exc)); }
  }

  async function sharePost(post: CommunityPost) {
    const slug = post.community_slug || communities.find((community) => community.id === post.community_id)?.slug || selectedSlug;
    if (!slug) return;
    const url = `${window.location.origin}${window.location.pathname}#/community?space=${encodeURIComponent(slug)}&post=${post.id}`;
    try { await navigator.clipboard.writeText(url); setNotice("Share link copied."); }
    catch { setNotice(`Copy this link: ${url}`); }
  }

  async function loadMore() {
    if (!token || loadingMore) return;
    setLoadingMore(true);
    try {
      if (view === "community" && detail?.next_cursor) {
        const next = await api.community(token, detail.community.slug, { beforeId: detail.next_cursor, query: search, tag, sort });
        setDetail((current) => current ? { ...current, posts: [...current.posts, ...next.posts], next_cursor: next.next_cursor } : current);
      }
      if (view === "feed" && feed?.next_cursor) {
        const next = await api.communityFeed(token, { beforeId: feed.next_cursor });
        setFeed((current) => current ? { ...current, posts: [...current.posts, ...next.posts], next_cursor: next.next_cursor } : current);
      }
    } catch (exc) { setError(message(exc)); } finally { setLoadingMore(false); }
  }

  function applyStarter(starter: { title: string; body: string; tags: string }) {
    setTitle(starter.title);
    setBody(starter.body);
    setTags(starter.tags);
    setPostFormOpen(true);
  }

  function filterByTag(post: CommunityPost, postTag: string) {
    if (post.community_slug) selectCommunity(post.community_slug);
    setTag(postTag);
  }

  const visiblePosts = view === "bookmarks" ? bookmarks : view === "feed" ? feed?.posts || [] : detail?.posts || [];
  const currentLoading = view === "bookmarks" ? bookmarksLoading : view === "feed" ? feedLoading : detailLoading;
  const nextCursor = view === "community" ? detail?.next_cursor : view === "feed" ? feed?.next_cursor : null;
  const currentCommunity = detail?.community || null;
  const starters = currentCommunity ? DISCUSSION_STARTERS[currentCommunity.slug] || [] : [];
  const joinedCount = communities.filter((community) => community.joined).length;

  return (
    <section className="page-grid community-page">
      {error && <ErrorBlock message={error} />}{notice && <div className="success-banner" role="status">{notice}</div>}
      <div className="community-layout">
        <aside className="community-directory" aria-label="Community directory">
          <button className={view === "circles" ? "active" : ""} onClick={openCircles}><Users size={17} /><span><strong>Circles</strong><small>Find people building your goal</small></span></button>
          <button className={view === "feed" ? "active" : ""} onClick={openFeed}><Zap size={17} /><span><strong>For you</strong><small>Following + useful discovery</small></span></button>
          <button className={view === "bookmarks" ? "active" : ""} onClick={openBookmarks}><BookmarkCheck size={17} /><span><strong>Saved posts</strong><small>Your private reading list</small></span></button>
          {catalogLoading && <LoadingBlock label="Loading communities..." />}
          {!catalogLoading && communities.map((community) => <button key={community.id} className={view === "community" && selectedSlug === community.slug ? "active" : ""} onClick={() => selectCommunity(community.slug)}><i style={{ background: community.accent_color }} /><span><strong>{community.name}</strong><small>{community.category} · {community.member_count} members</small></span>{community.joined && <em>Joined</em>}</button>)}
        </aside>
        <div className="community-feed" aria-busy={currentLoading}>
          {view === "circles" && <CommunityCircles initialQuery={params.get("query") || ""} initialCircleId={Number(params.get("circle")) || null} />}
          {view !== "circles" && <>
          {view === "community" && !detail && <LoadingBlock label={detailLoading ? "Opening community..." : "Choose a community to begin."} />}
          {view === "feed" && <CommunityHeader eyebrow="Your working network" title="For you" description={joinedCount ? `Fresh discussions from ${joinedCount} joined ${joinedCount === 1 ? "community" : "communities"}, plus a few relevant public conversations.` : "Follow communities or complete your profile to make this feed more useful."} refreshing={feedLoading} />}
          {view === "bookmarks" && <CommunityHeader eyebrow="Private collection" title="Saved posts" description="Posts you bookmarked across your communities." refreshing={bookmarksLoading} />}
          {view === "community" && detail && <>
            <CommunityHeader eyebrow={detail.community.category} title={detail.community.name} description={detail.community.description} accent={detail.community.accent_color} refreshing={detailLoading} actions={<div className="community-header-actions"><button className={detail.community.joined ? "ghost-button" : "dark-button"} disabled={busy} onClick={toggleMembership}>{detail.community.joined ? "Leave" : "Join community"}</button>{detail.community.joined && <button className="dark-button" onClick={() => setPostFormOpen((open) => !open)}><Plus size={16} /> Create post</button>}</div>} />
            <form className="community-toolbar" onSubmit={(event) => { event.preventDefault(); setSearch(searchDraft.trim()); }}><label><Search size={16} /><input value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} placeholder="Search discussions" maxLength={120} /></label><select value={sort} onChange={(event) => setSort(event.target.value as "recent" | "popular")} aria-label="Sort posts"><option value="recent">Most recent</option><option value="popular">Most useful</option></select>{tag && <button type="button" className="tag-filter" onClick={() => setTag("")}>#{tag} ×</button>}</form>
            {postFormOpen && detail.community.joined && <form className="panel community-compose" onSubmit={submitPost}><label>Post title<input value={title} onChange={(event) => setTitle(event.target.value)} minLength={4} maxLength={180} required /></label><label>What would help the community?<textarea value={body} onChange={(event) => setBody(event.target.value)} minLength={8} maxLength={8000} rows={5} required /></label><label>Tags <span className="optional">up to 5, comma separated</span><input value={tags} onChange={(event) => setTags(event.target.value)} placeholder="interview, dsa, resume" /></label><button className="dark-button" disabled={busy}>Publish <Send size={15} /></button></form>}
          </>}

          {currentLoading && !visiblePosts.length && <LoadingBlock label={view === "feed" ? "Loading your latest discussions..." : view === "bookmarks" ? "Loading saved posts..." : "Loading discussions..."} />}
          {!currentLoading && !visiblePosts.length && <>
            <EmptyBlock title={emptyTitle(view, currentCommunity, Boolean(search || tag))} body={emptyBody(view, currentCommunity, joinedCount, Boolean(search || tag))} />
            {view === "community" && currentCommunity?.joined && !search && !tag && starters.length > 0 && <div className="discussion-starters"><div><Zap size={17} /><strong>Start a useful discussion</strong><p>Pick a prompt, personalise it, and publish when it is ready.</p></div><div>{starters.map((starter) => <button key={starter.title} type="button" onClick={() => applyStarter(starter)}><strong>{starter.title}</strong><span>Use this prompt <Plus size={14} /></span></button>)}</div></div>}
          </>}

          <div className="community-post-list">{visiblePosts.map((post) => <article className={`community-post ${focusedPostId === post.id ? "focused" : ""}`} key={post.id}>
            {view === "feed" && post.feed_reason === "suggested" && <span className="post-discovery-chip"><Sparkles size={13} /> Suggested for your direction</span>}
            {(view === "feed" || view === "bookmarks") && <button className="post-community" onClick={() => post.community_slug && selectCommunity(post.community_slug)} style={{ "--post-community-color": post.community_accent_color } as React.CSSProperties}>{post.community_name}</button>}
            <div className="post-author"><span>{post.author_name.charAt(0).toUpperCase()}</span><div><strong>{post.author_name}</strong><small>{formatDate(post.created_at)}{post.updated_at !== post.created_at ? " · edited" : ""}</small></div>{post.is_owner && <div className="owner-actions"><button title="Edit post" aria-label="Edit post" onClick={() => editPost(post)}><Pencil size={14} /></button><button title="Delete post" aria-label="Delete post" onClick={() => removePost(post.id)}><Trash2 size={14} /></button></div>}</div>
            <h3>{post.title}</h3><p>{post.body}</p>{post.tags.length > 0 && <div className="post-tags">{post.tags.map((postTag) => <button key={postTag} onClick={() => filterByTag(post, postTag)}>#{postTag}</button>)}</div>}
            <div className="post-actions"><button className={post.liked ? "active" : ""} disabled={!post.viewer_joined || reactionPending.has(post.id)} title={!post.viewer_joined ? "Join this community to react" : undefined} onClick={() => toggleReaction(post, "like")}><Heart size={16} /> {post.like_count}</button><button onClick={() => showCommentsFor(post.id)}><MessageCircle size={16} /> {post.comment_count}</button><button className={post.bookmarked ? "active" : ""} disabled={!post.viewer_joined || reactionPending.has(post.id)} title={!post.viewer_joined ? "Join this community to save posts" : undefined} onClick={() => toggleReaction(post, "bookmark")}><Bookmark size={16} /> Save</button><button onClick={() => sharePost(post)}><Share2 size={15} /> Share</button><button onClick={() => reportPost(post.id)}><Flag size={15} /> Report</button></div>
            {openComments === post.id && <div className="comment-thread">{commentsLoading.has(post.id) && <div className="comment-loading"><LoaderCircle size={15} /> Loading comments…</div>}{!commentsLoading.has(post.id) && comments[post.id]?.length === 0 && <p className="muted">No comments yet. Be the first to add a constructive response.</p>}{(comments[post.id] || []).map((comment) => <div key={comment.id}><strong>{comment.author_name}</strong><p>{comment.body}</p><small>{formatDate(comment.created_at)}{comment.updated_at !== comment.created_at ? " · edited" : ""}</small>{comment.is_owner && <span className="comment-owner-actions"><button onClick={() => editComment(comment)}>Edit</button><button onClick={() => removeComment(comment)}>Delete</button></span>}</div>)}{post.viewer_joined && <div className="comment-composer"><input value={commentBody} onChange={(event) => setCommentBody(event.target.value)} placeholder="Add a constructive comment" maxLength={3000} /><button onClick={() => submitComment(post.id)} disabled={busy || !commentBody.trim()} aria-label="Post comment"><Send size={15} /></button></div>}{!post.viewer_joined && <p className="comment-membership-note">Join {post.community_name} to join the discussion.</p>}</div>}
          </article>)}</div>
          {nextCursor && <button className="ghost-button load-more" onClick={loadMore} disabled={loadingMore}>{loadingMore ? "Loading discussions…" : "Load more discussions"}</button>}
          </>}
        </div>
      </div>
    </section>
  );
}

function CommunityHeader({ eyebrow, title, description, accent = "#0f8c68", actions, refreshing }: { eyebrow: string; title: string; description: string; accent?: string; actions?: React.ReactNode; refreshing: boolean }) {
  return <header className="community-header" style={{ "--community-color": accent } as React.CSSProperties}><div><span><Users size={18} /> {eyebrow}</span><h2>{title}</h2><p>{description}</p>{refreshing && <small className="community-refreshing"><LoaderCircle size={13} /> Updating discussions</small>}</div>{actions}</header>;
}

function emptyTitle(view: CommunityView, community: CommunitySummary | null, hasFilters: boolean) {
  if (hasFilters) return "No discussions found";
  if (view === "bookmarks") return "No saved posts";
  if (view === "feed") return "Your feed is ready for its first discussion";
  return community?.joined ? "Start the conversation" : "No discussions yet";
}

function emptyBody(view: CommunityView, community: CommunitySummary | null, joinedCount: number, hasFilters: boolean) {
  if (hasFilters) return "Try a different search or clear the active tag filter.";
  if (view === "bookmarks") return "Bookmark useful discussions to build a private reading list.";
  if (view === "feed") return joinedCount ? "Posts from your joined communities will appear here as they are published." : "Join a community to see its latest discussions here.";
  return community?.joined ? "Use a prompt below or ask a question that would help another student." : "Join this community to start the first discussion.";
}

function parseTags(value: string) { return value.split(",").map((item) => item.trim().toLowerCase().replaceAll(" ", "-")).filter(Boolean).slice(0, 5); }
function formatDate(value: string) { return new Date(value).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }); }
function message(exc: unknown) { return exc instanceof Error ? exc.message : "Something went wrong"; }
