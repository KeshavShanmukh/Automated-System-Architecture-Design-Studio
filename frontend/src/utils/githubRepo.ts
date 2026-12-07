const OWNER = '[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})';
const REPO = '[A-Za-z0-9._-]{1,100}';
const URL_RE = new RegExp(`^(?:https?://)?(?:www\\.)?github\\.com/(${OWNER})/(${REPO}?)(?:\\.git)?/?$`);
const SHORT_RE = new RegExp(`^(${OWNER})/(${REPO})$`);

/** Mirrors the backend's accepted formats; the server remains the source of truth. */
export function parseGithubRepo(value: string): { owner: string; repo: string } | null {
  const text = value.trim();
  const m = URL_RE.exec(text) ?? SHORT_RE.exec(text);
  if (!m) return null;
  const repo = m[2].replace(/\.git$/, '');
  if (!repo || repo === '.' || repo === '..') return null;
  return { owner: m[1], repo };
}

export function isValidGithubRepo(value: string): boolean {
  return parseGithubRepo(value) !== null;
}
