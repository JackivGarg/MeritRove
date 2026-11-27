import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

let server;
let CareerCard;

before(async () => {
  server = await createServer({
    configFile: false,
    optimizeDeps: { noDiscovery: true },
    server: { middlewareMode: true, hmr: false, watch: null },
    appType: "custom",
  });
  ({ CareerCard } = await server.ssrLoadModule("/src/features/career-card/CareerCard.tsx"));
});

after(async () => { await server?.close(); });

test("an empty Career Card points students to practical tasks", () => {
  const markup = renderToStaticMarkup(createElement(CareerCard, { submissions: [] }));
  assert.match(markup, /add your first entry/);
  assert.doesNotMatch(markup, /save as PDF/);
});

test("a completed project is rendered with contribution, evidence, and PDF action", () => {
  const submission = {
    taskId: "campus-events-api",
    submittedAt: "2026-11-27T12:00:00.000Z",
    projectUrl: "https://example.org/project",
    contribution: "Built the <filter> endpoint.",
  };
  const markup = renderToStaticMarkup(createElement(CareerCard, { submissions: [submission] }));
  assert.match(markup, /Build a campus events API/);
  assert.match(markup, /Built the &lt;filter&gt; endpoint/);
  assert.match(markup, /href="https:\/\/example\.org\/project"/);
  assert.match(markup, /rel="noopener noreferrer"/);
  assert.match(markup, /save as PDF/);
});
