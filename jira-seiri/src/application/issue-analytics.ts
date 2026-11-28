import type { Issue } from '../domain/issue';

export type StatusBucket = 'DONE' | 'REVIEW' | 'IN_PROGRESS' | 'TODO';

const MS_PER_DAY = 86_400_000;

const STATUS_MAP: Record<string, StatusBucket> = {
  done: 'DONE',
  closed: 'DONE',
  resolved: 'DONE',
  cerrado: 'DONE',
  finalizado: 'DONE',
  cancelled: 'DONE',
  canceled: 'DONE',
  'in review': 'REVIEW',
  review: 'REVIEW',
  'en revision': 'REVIEW',
  'code review': 'REVIEW',
  'in progress': 'IN_PROGRESS',
  'en curso': 'IN_PROGRESS',
  'en progreso': 'IN_PROGRESS',
  doing: 'IN_PROGRESS',
  blocked: 'IN_PROGRESS',
  bloqueado: 'IN_PROGRESS',
};

/**
 * Clasifica el estado libre del workflow de Jira en una categoria uniforme.
 */
export function classifyStatus(status: string): StatusBucket {
  return STATUS_MAP[status.trim().toLowerCase()] ?? 'TODO';
}

export function isWipBucket(bucket: StatusBucket): boolean {
  return bucket === 'IN_PROGRESS' || bucket === 'REVIEW';
}

/**
 * Calcula dias enteros transcurridos desde una fecha ISO hasta `now`.
 */
export function daysSince(isoDate: string | null, now = new Date()): number | null {
  if (!isoDate) {
    return null;
  }
  const timestamp = Date.parse(isoDate);
  if (Number.isNaN(timestamp)) {
    return null;
  }
  const diff = Math.floor((now.getTime() - timestamp) / MS_PER_DAY);
  return Math.max(0, diff);
}

export interface EpicInfo {
  key: string;
  summary: string;
  status: string;
}

/**
 * Resuelve la epica raiz de cualquier issue caminando hacia arriba por `parentKey`
 * con proteccion contra ciclos.
 */
export function buildEpicResolver(
  issues: readonly Issue[]
): (issue: Issue) => EpicInfo | null {
  const byKey = new Map(issues.map((issue) => [issue.key, issue]));

  return (issue: Issue): EpicInfo | null => {
    const visited = new Set<string>([issue.key]);
    let current: Issue | undefined = issue;

    while (current) {
      if (current.hierarchyLevel >= 1 || current.issueType.toLowerCase() === 'epic') {
        return {
          key: current.key,
          summary: current.summary,
          status: current.status,
        };
      }
      if (!current.parentKey || visited.has(current.parentKey)) {
        return null;
      }
      visited.add(current.parentKey);
      current = byKey.get(current.parentKey);
    }

    return null;
  };
}
