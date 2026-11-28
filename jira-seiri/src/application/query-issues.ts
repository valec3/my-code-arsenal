import type { Issue } from '../domain/issue';
import type { IssueStore } from '../ports/issue-store';
import { buildEpicResolver, daysSince } from './issue-analytics';

export interface QueryIssuesFilter {
  statuses?: readonly string[];
  assignee?: string;
  sprint?: string;
  epic?: string;
  types?: readonly string[];
  label?: string;
  search?: string;
  staleDays?: number;
  limit?: number;
  now?: Date;
}

export interface QueryIssueEntry {
  key: string;
  issueType: string;
  status: string;
  priority: string | null;
  assigneeName: string | null;
  sprintName: string | null;
  epicKey: string | null;
  labels: string[];
  inactiveDays: number | null;
  ageDays: number | null;
  summary: string;
}

export interface QueryIssuesReport {
  projectKey: string;
  totalLocal: number;
  matched: number;
  showing: number;
  items: QueryIssueEntry[];
}

/**
 * Filtra y busca issues en el cache local SQLite usando FTS5 y metadatos sincronizados.
 */
export function queryIssues(
  store: IssueStore,
  projectKey: string,
  filter: QueryIssuesFilter = {}
): QueryIssuesReport {
  const now = filter.now ?? new Date();
  const all = store.listIssues(projectKey);
  const resolveEpic = buildEpicResolver(all);

  let searchKeys: Set<string> | null = null;
  if (filter.search?.trim()) {
    const fts = store.searchSimilar(projectKey, filter.search.trim(), 200);
    searchKeys = new Set(fts.map((row) => row.key));
  }

  const statuses = normalizeSet(filter.statuses);
  const types = normalizeSet(filter.types);
  const assigneeFilter = filter.assignee?.trim().toLowerCase();
  const sprintFilter = filter.sprint?.trim().toLowerCase();
  const epicFilter = filter.epic?.trim().toUpperCase();
  const labelFilter = filter.label?.trim().toLowerCase();

  const matched: QueryIssueEntry[] = [];

  for (const issue of all) {
    if (searchKeys && !searchKeys.has(issue.key) && !matchesSubstring(issue, filter.search!)) {
      continue;
    }
    if (statuses && !statuses.has(issue.status.trim().toLowerCase())) {
      continue;
    }
    if (types && !types.has(issue.issueType.trim().toLowerCase())) {
      continue;
    }
    if (assigneeFilter && !matchesAssignee(issue, assigneeFilter)) {
      continue;
    }
    if (sprintFilter && !matchesSprint(issue, sprintFilter)) {
      continue;
    }

    const epic = resolveEpic(issue);
    if (epicFilter && epic?.key !== epicFilter && issue.parentKey !== epicFilter) {
      continue;
    }

    const labels = issue.labels ?? [];
    if (labelFilter && !labels.some((label) => label.toLowerCase() === labelFilter)) {
      continue;
    }

    const inactiveDays = daysSince(issue.jiraUpdatedAt, now);
    if (
      filter.staleDays !== undefined &&
      (inactiveDays === null || inactiveDays < filter.staleDays)
    ) {
      continue;
    }

    matched.push({
      key: issue.key,
      issueType: issue.issueType,
      status: issue.status,
      priority: issue.priority,
      assigneeName: issue.assigneeName ?? null,
      sprintName: issue.sprintName ?? null,
      epicKey: epic?.key ?? null,
      labels,
      inactiveDays,
      ageDays: daysSince(issue.jiraCreatedAt, now),
      summary: issue.summary,
    });
  }

  const limit = Math.max(1, filter.limit ?? 50);
  const items = matched.slice(0, limit);

  return {
    projectKey,
    totalLocal: all.length,
    matched: matched.length,
    showing: items.length,
    items,
  };
}

function normalizeSet(values?: readonly string[]): Set<string> | null {
  if (!values || values.length === 0) {
    return null;
  }
  const normalized = values.map((v) => v.trim().toLowerCase()).filter(Boolean);
  return normalized.length > 0 ? new Set(normalized) : null;
}

function matchesSubstring(issue: Issue, query: string): boolean {
  const needle = query.trim().toLowerCase();
  return (
    issue.key.toLowerCase().includes(needle) ||
    issue.summary.toLowerCase().includes(needle)
  );
}

function matchesAssignee(issue: Issue, needle: string): boolean {
  if (needle === 'unassigned' || needle === 'sin-asignar' || needle === 'none') {
    return !issue.assigneeAccountId && !issue.assigneeName;
  }
  return (
    (issue.assigneeAccountId?.toLowerCase().includes(needle) ?? false) ||
    (issue.assigneeName?.toLowerCase().includes(needle) ?? false)
  );
}

function matchesSprint(issue: Issue, needle: string): boolean {
  if (needle === 'none' || needle === 'backlog' || needle === 'sin-sprint') {
    return !issue.sprintId && !issue.sprintName;
  }
  if (String(issue.sprintId ?? '') === needle) {
    return true;
  }
  return issue.sprintName?.toLowerCase().includes(needle) ?? false;
}
