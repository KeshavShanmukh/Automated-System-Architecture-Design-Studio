import { describe, expect, it } from 'vitest';
import { isValidGithubRepo, parseGithubRepo } from '../utils/githubRepo';

describe('github repo parsing', () => {
  it('accepts owner/repo and github.com URLs', () => {
    expect(parseGithubRepo('octocat/Hello-World')).toEqual({ owner: 'octocat', repo: 'Hello-World' });
    expect(parseGithubRepo('https://github.com/octocat/Hello-World.git')).toEqual({ owner: 'octocat', repo: 'Hello-World' });
    expect(parseGithubRepo(' github.com/a/b/ ')).toEqual({ owner: 'a', repo: 'b' });
  });

  it('rejects other hosts and malformed input', () => {
    for (const bad of ['', 'name', 'https://evil.com/a/b', 'https://github.com.evil.com/a/b', 'a/b/c', '-x/y', 'a/..']) {
      expect(isValidGithubRepo(bad)).toBe(false);
    }
  });
});
