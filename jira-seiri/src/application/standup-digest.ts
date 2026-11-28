import type { Issue } from '../domain/issue';
import type { IssueStore } from '../ports/issue-store';
import { buildEpicResolver, classifyStatus, daysSince } from './issue-analytics';

export interface StandupOptions {
  days?: number;
  staleDays?: number;
  sprint?: string;
  now?: Date;
}

export interface StandupItem {
  key: string;
  issueType: string;
  status: string;
  priority: string | null;
  assigneeName: string | null;
  sprintName: string | null;
  epicKey: string | null;
  inactiveDays: number | null;
  stale: boolean;
  summary: string;
}

export interface OwnerWorkload {
  owner: string;
  count: number;
  items: StandupItem[];
}

export interface StandupReport {
  projectKey: string;
  days: number;
  staleDays: number;
  sprintFilter: string | null;
  inProgressByOwner: OwnerWorkload[];
  inReview: StandupItem[];
  recentlyDone: StandupItem[];
  alerts: {
    inProgressCount: number;
    inReviewCount: number;
    unassignedWipCount: number;
    staleWipCount: number;
    recentlyDoneCount: number;
  };
}

/**
 * Genera un digest diario/semanal para standups y seguimiento de equipo desde SQLite.
 */
export function buildStandupDigest(
  store: IssueStore,
  projectKey: string,
  options: StandupOptions = {}
): StandupReport {
  const days = Math.max(1, options.days ?? 7);
  const staleDays = Math.max(1, options.staleDays ?? 7);
  const now = options.now ?? new Date();
  const sprintNeedle = options.sprint?.trim().toLowerCase() ?? null;

  const all = store.listIssues(projectKey);
  const resolveEpic = buildEpicResolver(all);

  const byOwner = new Map<string, StandupItem[]>();
  const inReview: StandupItem[] = [];
  const recentlyDone: StandupItem[] = [];

  let inProgressCount = 0;
  let unassignedWipCount = 0;
  let staleWipCount = 0;

  for (const issue of all) {
    if (sprintNeedle && !matchesSprint(issue, sprintNeedle)) {
      continue;
    }

    const bucket = classifyStatus(issue.status);
    const inactiveDays = daysSince(issue.jiraUpdatedAt, now);
    const isStale = inactiveDays !== null && inactiveDays >= staleDays;
    const epic = resolveEpic(issue);

    const item: StandupItem = {
      key: issue.key,
      issueType: issue.issueType,
      status: issue.status,
      priority: issue.priority,
      assigneeName: issue.assigneeName ?? null,
      sprintName: issue.sprintName ?? null,
      epicKey: epic?.key ?? null,
      inactiveDays,
      stale: isStale,
      summary: issue.summary,
    };

    if (bucket === 'IN_PROGRESS') {
      inProgressCount++;
      if (!issue.assigneeAccountId && !issue.assigneeName) {
        unassignedWipCount++;
      }
      if (isStale) {
        staleWipCount++;
      }
      const owner = issue.assigneeName?.trim() || 'Sin asignar';
      const list = byOwner.get(owner) ?? [];
      list.push(item);
      byOwner.set(owner, list);
    } else if (bucket === 'REVIEW') {
      if (!issue.assigneeAccountId && !issue.assigneeName) {
        unassignedWipCount++;
      }
      if (isStale) {
        staleWipCount++;
      }
      inReview.push(item);
    } else if (bucket === 'DONE') {
      if (inactiveDays !== null && inactiveDays <= days) {
        recentlyDone.push(item);
      }
    }
  }

  const inProgressByOwner: OwnerWorkload[] = [...byOwner.entries()]
    .map(([owner, items]) => ({
      owner,
      count: items.length,
      items: items.sort((a, b) => (b.inactiveDays ?? 0) - (a.inactiveDays ?? 0)),
    }))
    .sort((a, b) => {
      if (a.owner === 'Sin asignar') return 1;
      if (b.owner === 'Sin asignar') return -1;
      return b.count - a.count || a.owner.localeCompare(b.owner);
    });

  inReview.sort((a, b) => (b.inactiveDays ?? 0) - (a.inactiveDays ?? 0));
  recentlyDone.sort((a, b) => (a.inactiveDays ?? 0) - (b.inactiveDays ?? 0));

  return {
    projectKey,
    days,
    staleDays,
    sprintFilter: options.sprint?.trim() || null,
    inProgressByOwner,
    inReview,
    recentlyDone,
    alerts: {
      inProgressCount,
      inReviewCount: inReview.length,
      unassignedWipCount,
      staleWipCount,
      recentlyDoneCount: recentlyDone.length,
    },
  };
}

function matchesSprint(issue: Issue, needle: string): boolean {
  if (String(issue.sprintId ?? '') === needle) {
    return true;
  }
  return issue.sprintName?.toLowerCase().includes(needle) ?? false;
}
