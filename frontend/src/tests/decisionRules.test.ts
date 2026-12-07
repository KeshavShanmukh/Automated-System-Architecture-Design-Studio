import { describe, expect, it } from 'vitest';
import { NEXT_STATUSES, canEditCore, formatAdrNumber, parseTags } from '../utils/decisionRules';

describe('decision rules', () => {
  it('pads ADR numbers', () => {
    expect(formatAdrNumber(7)).toBe('ADR-0007');
    expect(formatAdrNumber(1234)).toBe('ADR-1234');
  });

  it('normalizes and de-duplicates tags', () => {
    expect(parseTags(' DB, db , Storage,, ')).toEqual(['db', 'storage']);
    expect(parseTags('')).toEqual([]);
  });

  it('caps tags at 20', () => {
    const raw = Array.from({ length: 30 }, (_, i) => `t${i}`).join(',');
    expect(parseTags(raw)).toHaveLength(20);
  });

  it('only allows lifecycle moves the backend allows', () => {
    expect(NEXT_STATUSES.proposed).toEqual(['accepted', 'rejected']);
    expect(NEXT_STATUSES.accepted).toEqual(['deprecated']);
    expect(NEXT_STATUSES.superseded).toEqual([]);
  });

  it('only proposed decisions have editable core fields', () => {
    expect(canEditCore('proposed')).toBe(true);
    expect(canEditCore('accepted')).toBe(false);
  });
});
