import { contributionLimit, projectUrlLimit } from "./submission.ts";

export function normalizeProjectUrl(value: string): string | null {
  const trimmed = value.trim();
  if (!/^https?:\/\//i.test(trimmed) || trimmed.length > projectUrlLimit) return null;
  try {
    const url = new URL(trimmed);
    if (!url.hostname || url.username || url.password) return null;
    return url.href.length <= projectUrlLimit ? url.href : null;
  } catch {
    return null;
  }
}

export function normalizeContribution(value: string): string | null {
  const trimmed = value.trim();
  return trimmed && trimmed.length <= contributionLimit ? trimmed : null;
}
