import { describe, expect, it } from 'vitest';
import { auditBacklog } from '../../../src/application/audit-backlog';
import { queryIssues } from '../../../src/application/query-issues';
import { buildStandupDigest } from '../../../src/application/standup-digest';
import type { Issue } from '../../../src/domain/issue';
import type { IssueStore, SimilarIssue } from '../../../src/ports/issue-store';

const NOW = new Date('2026-11-28T12:00:00.000Z');

function makeIssue(overrides: Partial<Issue> & { key: string }): Issue {
  return {
    projectKey: 'ENG',
    parentKey: null,
    summary: `Issue ${overrides.key}`,
    description: '',
    issueType: 'Task',
    hierarchyLevel: 0,
    status: 'To Do',
    priority: 'Medium',
    storyPoints: null,
    labels: [],
    assigneeAccountId: null,
    assigneeName: null,
    sprintId: null,
    sprintName: null,
    jiraCreatedAt: '2026-11-20T00:00:00.000Z',
    jiraUpdatedAt: '2026-11-25T00:00:00.000Z',
    ...overrides,
  };
}

class MemoryStore implements IssueStore {
  constructor(
    private readonly issues: Issue[],
    private readonly similar: SimilarIssue[] = []
  ) {}

  saveSnapshot(): void {}
  listIssues(): Issue[] {
    return [...this.issues];
  }
  countIssues(): number {
    return this.issues.length;
  }
  upsertIssue(): void {}
  getIssue(key: string): Issue | null {
    return this.issues.find((i) => i.key === key) ?? null;
  }
  listIssueTypes() {
    return [];
  }
  searchSimilar(): SimilarIssue[] {
    return [...this.similar];
  }
  listProjectKeys(): string[] {
    return ['ENG'];
  }
}

const SAMPLE: Issue[] = [
  makeIssue({
    key: 'ENG-1',
    issueType: 'Epic',
    hierarchyLevel: 1,
    summary: 'Epica Lab',
    jiraCreatedAt: '2026-07-20T00:00:00.000Z',
  }),
  makeIssue({
    key: 'ENG-2',
    parentKey: 'ENG-1',
    issueType: 'Story',
    status: 'In Progress',
    assigneeAccountId: 'acc-1',
    assigneeName: 'Victor',
    sprintId: 69,
    sprintName: 'Sprint 69',
    labels: ['backend'],
    jiraCreatedAt: '2026-08-01T00:00:00.000Z',
    jiraUpdatedAt: '2026-09-01T00:00:00.000Z', // zombi (>80d inactivo)
  }),
  makeIssue({
    key: 'ENG-3',
    parentKey: 'ENG-2',
    issueType: 'Subtask',
    hierarchyLevel: -1,
    status: 'In Review',
    sprintId: 69,
    sprintName: 'Sprint 69',
    jiraCreatedAt: '2026-11-20T00:00:00.000Z',
    jiraUpdatedAt: '2026-11-26T00:00:00.000Z', // unassigned WIP
  }),
  makeIssue({
    key: 'ENG-4',
    parentKey: 'ENG-1',
    issueType: 'Story',
    status: 'Done',
    assigneeAccountId: 'acc-1',
    assigneeName: 'Victor',
    jiraUpdatedAt: '2026-11-26T00:00:00.000Z',
  }),
  makeIssue({
    key: 'ENG-5',
    issueType: 'Story',
    status: 'To Do',
    labels: ['debt'],
    jiraCreatedAt: '2026-07-01T00:00:00.000Z', // viejo + huerfano
    jiraUpdatedAt: '2026-07-01T00:00:00.000Z',
  }),
];

describe('CTO / Tech Lead analytics tools', () => {
  it('queryIssues filtra por estado, unassigned, sprint, epic y label', () => {
    const store = new MemoryStore(SAMPLE);

    expect(queryIssues(store, 'ENG', { statuses: ['In Progress'], now: NOW }).items.map((i) => i.key)).toEqual(['ENG-2']);
    expect(queryIssues(store, 'ENG', { assignee: 'unassigned', now: NOW }).items.map((i) => i.key)).toEqual(['ENG-1', 'ENG-3', 'ENG-5']);
    expect(queryIssues(store, 'ENG', { sprint: '69', now: NOW }).items.map((i) => i.key)).toEqual(['ENG-2', 'ENG-3']);
    expect(queryIssues(store, 'ENG', { epic: 'ENG-1', now: NOW }).items.map((i) => i.key)).toEqual(['ENG-1', 'ENG-2', 'ENG-3', 'ENG-4']);
    expect(queryIssues(store, 'ENG', { label: 'debt', now: NOW }).items.map((i) => i.key)).toEqual(['ENG-5']);
  });

  it('auditBacklog detecta WIP zombis, sin asignar, huerfanos y avance por epica', () => {
    const report = auditBacklog(new MemoryStore(SAMPLE), 'ENG', {
      staleDays: 14,
      backlogDays: 60,
      now: NOW,
    });

    expect(report.totals).toMatchObject({ total: 5, done: 1, inProgress: 1, inReview: 1, toDo: 2 });
    expect(report.wipZombies.map((i) => i.key)).toEqual(['ENG-2']);
    expect(report.unassignedWip.map((i) => i.key)).toEqual(['ENG-3']);
    expect(report.oldestBacklog.map((i) => i.key)).toEqual(['ENG-5']);
    expect(report.orphans.map((i) => i.key)).toEqual(['ENG-5']);
    expect(report.epics[0]).toMatchObject({
      key: 'ENG-1',
      total: 3,
      done: 1,
      progressPct: 33,
    });
  });

  it('buildStandupDigest agrupa WIP por responsable, separa Review y recientes en Done', () => {
    const digest = buildStandupDigest(new MemoryStore(SAMPLE), 'ENG', {
      days: 7,
      staleDays: 7,
      now: NOW,
    });

    expect(digest.inProgressByOwner).toHaveLength(1);
    expect(digest.inProgressByOwner[0]).toMatchObject({ owner: 'Victor', count: 1 });
    expect(digest.inProgressByOwner[0].items[0]).toMatchObject({ key: 'ENG-2', stale: true });
    expect(digest.inReview.map((i) => i.key)).toEqual(['ENG-3']);
    expect(digest.recentlyDone.map((i) => i.key)).toEqual(['ENG-4']);
    expect(digest.alerts).toMatchObject({
      inProgressCount: 1,
      inReviewCount: 1,
      unassignedWipCount: 1,
      staleWipCount: 1,
      recentlyDoneCount: 1,
    });
  });
});
