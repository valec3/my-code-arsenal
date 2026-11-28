import { SeiriError } from '../domain/errors';
import type { JiraBoard, JiraSprint } from '../domain/sprint';
import type { IssueStore } from '../ports/issue-store';
import type { JiraGateway } from '../ports/jira-gateway';
import { resolveSprint } from './list-sprints';

const SPRINT_BATCH_SIZE = 50;

export type SprintMoveOutcome = 'MOVED' | 'DRY_RUN' | 'FAILED';

export interface SprintMoveResult {
  key: string;
  outcome: SprintMoveOutcome;
  error?: string;
}

export interface SprintMoveReport {
  board: JiraBoard;
  sprint: JiraSprint;
  dryRun: boolean;
  results: SprintMoveResult[];
  ok: boolean;
}

export interface MoveIssuesToSprintOptions {
  sprintId: number;
  boardId?: number;
  store?: IssueStore;
  dryRun: boolean;
  onStart?: (board: JiraBoard, sprint: JiraSprint) => void;
  onIssue?: (result: SprintMoveResult, index: number, total: number) => void;
}

/**
 * Mueve issues a un sprint abierto en batches de hasta 50 keys, con fallback
 * individual si un lote falla y actualizacion write-through en el cache local.
 */
export async function moveIssuesToSprint(
  gateway: JiraGateway,
  projectKey: string,
  keys: readonly string[],
  options: MoveIssuesToSprintOptions
): Promise<SprintMoveReport> {
  if (!Number.isInteger(options.sprintId) || options.sprintId <= 0) {
    throw new SeiriError(
      'El sprintId debe ser un entero positivo',
      'VALIDATION',
      'Usa seiri sprints <proyecto> para ver los IDs disponibles.'
    );
  }

  const unique = [...new Set(keys.map((key) => key.trim().toUpperCase()).filter(Boolean))];
  if (unique.length === 0) {
    throw new SeiriError('No hay keys para mover', 'VALIDATION');
  }

  const { board, sprint } = await resolveSprint(
    gateway,
    projectKey,
    options.sprintId,
    options.boardId
  );

  if (sprint.state.toLowerCase() === 'closed') {
    throw new SeiriError(
      `El sprint ${sprint.id} (${sprint.name}) esta cerrado.`,
      'VALIDATION',
      'Elegi un sprint active o future.'
    );
  }

  options.onStart?.(board, sprint);

  const results: SprintMoveResult[] = [];
  const total = unique.length;

  if (options.dryRun) {
    for (let index = 0; index < unique.length; index++) {
      const result: SprintMoveResult = { key: unique[index], outcome: 'DRY_RUN' };
      results.push(result);
      options.onIssue?.(result, index + 1, total);
    }
    return { board, sprint, dryRun: true, results, ok: true };
  }

  let processed = 0;
  for (let offset = 0; offset < unique.length; offset += SPRINT_BATCH_SIZE) {
    const chunk = unique.slice(offset, offset + SPRINT_BATCH_SIZE);
    const chunkResults = await moveBatchWithFallback(gateway, sprint, chunk, options.store);

    for (const result of chunkResults) {
      processed++;
      results.push(result);
      options.onIssue?.(result, processed, total);
    }
  }

  return {
    board,
    sprint,
    dryRun: false,
    results,
    ok: results.every((result) => result.outcome !== 'FAILED'),
  };
}

async function moveBatchWithFallback(
  gateway: JiraGateway,
  sprint: JiraSprint,
  chunk: readonly string[],
  store?: IssueStore
): Promise<SprintMoveResult[]> {
  try {
    await gateway.moveIssuesToSprint(sprint.id, chunk);
    syncSprintCache(store, chunk, sprint);
    return chunk.map((key) => ({ key, outcome: 'MOVED' as const }));
  } catch (error) {
    if (chunk.length === 1) {
      return [{ key: chunk[0], outcome: 'FAILED', error: messageOf(error) }];
    }
  }

  // Fallback unitario cuando una key invalida envenena el lote.
  const individual: SprintMoveResult[] = [];
  for (const key of chunk) {
    try {
      await gateway.moveIssuesToSprint(sprint.id, [key]);
      syncSprintCache(store, [key], sprint);
      individual.push({ key, outcome: 'MOVED' });
    } catch (error) {
      individual.push({ key, outcome: 'FAILED', error: messageOf(error) });
    }
  }
  return individual;
}

function syncSprintCache(
  store: IssueStore | undefined,
  keys: readonly string[],
  sprint: JiraSprint
): void {
  if (!store) {
    return;
  }

  for (const key of keys) {
    const cached = store.getIssue(key);
    if (cached) {
      store.upsertIssue({
        ...cached,
        sprintId: sprint.id,
        sprintName: sprint.name,
      });
    }
  }
}

function messageOf(error: unknown): string {
  if (error instanceof SeiriError) {
    return error.message;
  }

  return error instanceof Error ? error.message : String(error);
}
