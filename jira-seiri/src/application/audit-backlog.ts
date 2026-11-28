import type { Issue } from '../domain/issue';
import type { IssueStore } from '../ports/issue-store';
import {
  buildEpicResolver,
  classifyStatus,
  daysSince,
  isWipBucket,
} from './issue-analytics';

export interface AuditOptions {
  staleDays?: number;
  backlogDays?: number;
  epic?: string;
  limit?: number;
  now?: Date;
}

export interface AuditedIssueItem {
  key: string;
  issueType: string;
  status: string;
  priority: string | null;
  assigneeName: string | null;
  sprintName: string | null;
  epicKey: string | null;
  ageDays: number | null;
  inactiveDays: number | null;
  summary: string;
}

export interface EpicHealthSummary {
  key: string;
  summary: string;
  status: string;
  total: number;
  done: number;
  inProgress: number;
  inReview: number;
  toDo: number;
  progressPct: number;
  staleCount: number;
}

export interface AuditReport {
  projectKey: string;
  staleDays: number;
  backlogDays: number;
  totals: {
    total: number;
    done: number;
    inProgress: number;
    inReview: number;
    toDo: number;
    completionPct: number;
  };
  ageBuckets: {
    under30: number;
    days30to89: number;
    days90to179: number;
    over180: number;
  };
  wipZombies: AuditedIssueItem[];
  unassignedWip: AuditedIssueItem[];
  oldestBacklog: AuditedIssueItem[];
  orphans: AuditedIssueItem[];
  epics: EpicHealthSummary[];
}

/**
 * Ejecuta una auditoria de salud del backlog y WIP sobre el cache local para Tech Leads / CTOs.
 */
export function auditBacklog(
  store: IssueStore,
  projectKey: string,
  options: AuditOptions = {}
): AuditReport {
  const staleDays = options.staleDays ?? 14;
  const backlogDays = options.backlogDays ?? 60;
  const limit = Math.max(1, options.limit ?? 15);
  const now = options.now ?? new Date();
  const epicFilter = options.epic?.trim().toUpperCase();

  const allIssues = store.listIssues(projectKey);
  const resolveEpic = buildEpicResolver(allIssues);

  const scoped = epicFilter
    ? allIssues.filter((issue) => {
        const epic = resolveEpic(issue);
        return issue.key === epicFilter || epic?.key === epicFilter;
      })
    : allIssues;

  const totals = { total: 0, done: 0, inProgress: 0, inReview: 0, toDo: 0, completionPct: 0 };
  const ageBuckets = { under30: 0, days30to89: 0, days90to179: 0, over180: 0 };
  const wipZombies: AuditedIssueItem[] = [];
  const unassignedWip: AuditedIssueItem[] = [];
  const oldTodo: AuditedIssueItem[] = [];
  const orphans: AuditedIssueItem[] = [];
  const epicMap = new Map<string, EpicHealthSummary>();

  for (const issue of scoped) {
    const bucket = classifyStatus(issue.status);
    totals.total++;
    if (bucket === 'DONE') totals.done++;
    else if (bucket === 'IN_PROGRESS') totals.inProgress++;
    else if (bucket === 'REVIEW') totals.inReview++;
    else totals.toDo++;

    const epic = resolveEpic(issue);
    const ageDays = daysSince(issue.jiraCreatedAt, now);
    const inactiveDays = daysSince(issue.jiraUpdatedAt, now);

    const isEpicSelf = issue.hierarchyLevel >= 1 || issue.issueType.toLowerCase() === 'epic';
    if (epic && !isEpicSelf) {
      const entry = ensureEpicEntry(epicMap, epic.key, epic.summary, epic.status);
      entry.total++;
      if (bucket === 'DONE') entry.done++;
      else if (bucket === 'IN_PROGRESS') entry.inProgress++;
      else if (bucket === 'REVIEW') entry.inReview++;
      else entry.toDo++;

      if (bucket !== 'DONE' && ageDays !== null && ageDays >= backlogDays) {
        entry.staleCount++;
      }
    } else if (isEpicSelf) {
      ensureEpicEntry(epicMap, issue.key, issue.summary, issue.status);
    }

    if (bucket === 'DONE') {
      continue;
    }

    incrementAgeBucket(ageBuckets, ageDays);

    const item = toAuditedItem(issue, epic?.key ?? null, ageDays, inactiveDays);

    if (isWipBucket(bucket)) {
      if (inactiveDays !== null && inactiveDays >= staleDays) {
        wipZombies.push(item);
      }
      if (!issue.assigneeAccountId && !issue.assigneeName) {
        unassignedWip.push(item);
      }
    } else if (!isEpicSelf && ageDays !== null && ageDays >= backlogDays) {
      oldTodo.push(item);
    }

    if (!isEpicSelf && issue.hierarchyLevel === 0 && !issue.parentKey) {
      orphans.push(item);
    }
  }

  totals.completionPct =
    totals.total > 0 ? Math.round((totals.done / totals.total) * 100) : 0;

  wipZombies.sort((a, b) => (b.inactiveDays ?? 0) - (a.inactiveDays ?? 0));
  oldTodo.sort((a, b) => (b.ageDays ?? 0) - (a.ageDays ?? 0));
  orphans.sort((a, b) => (b.ageDays ?? 0) - (a.ageDays ?? 0));

  const epics = [...epicMap.values()]
    .map((entry) => ({
      ...entry,
      progressPct: entry.total > 0 ? Math.round((entry.done / entry.total) * 100) : 0,
    }))
    .filter((entry) => entry.total > entry.done)
    .sort((a, b) => b.total - b.done - (a.total - a.done));

  return {
    projectKey,
    staleDays,
    backlogDays,
    totals,
    ageBuckets,
    wipZombies: wipZombies.slice(0, limit),
    unassignedWip: unassignedWip.slice(0, limit),
    oldestBacklog: oldTodo.slice(0, limit),
    orphans: orphans.slice(0, limit),
    epics,
  };
}

function ensureEpicEntry(
  map: Map<string, EpicHealthSummary>,
  key: string,
  summary: string,
  status: string
): EpicHealthSummary {
  const existing = map.get(key);
  if (existing) {
    return existing;
  }
  const created: EpicHealthSummary = {
    key,
    summary,
    status,
    total: 0,
    done: 0,
    inProgress: 0,
    inReview: 0,
    toDo: 0,
    progressPct: 0,
    staleCount: 0,
  };
  map.set(key, created);
  return created;
}

function incrementAgeBucket(
  buckets: AuditReport['ageBuckets'],
  ageDays: number | null
): void {
  if (ageDays === null || ageDays < 30) {
    buckets.under30++;
  } else if (ageDays < 90) {
    buckets.days30to89++;
  } else if (ageDays < 180) {
    buckets.days90to179++;
  } else {
    buckets.over180++;
  }
}

function toAuditedItem(
  issue: Issue,
  epicKey: string | null,
  ageDays: number | null,
  inactiveDays: number | null
): AuditedIssueItem {
  return {
    key: issue.key,
    issueType: issue.issueType,
    status: issue.status,
    priority: issue.priority,
    assigneeName: issue.assigneeName ?? null,
    sprintName: issue.sprintName ?? null,
    epicKey,
    ageDays,
    inactiveDays,
    summary: issue.summary,
  };
}
