import { SeiriError } from '../domain/errors';
import type { JiraBoard, JiraSprint } from '../domain/sprint';
import type { JiraGateway } from '../ports/jira-gateway';
import { resolveSprint } from './list-sprints';

export type CloseSprintOutcome = 'CLOSED' | 'ALREADY' | 'DRY_RUN';

export interface CloseSprintOptions {
  boardId?: number;
  dryRun: boolean;
}

export interface CloseSprintReport {
  board: JiraBoard;
  sprint: JiraSprint;
  dryRun: boolean;
  outcome: CloseSprintOutcome;
}

/**
 * Cierra un sprint activo en Jira, respetando idempotencia si ya estaba cerrado.
 */
export async function closeSprint(
  gateway: JiraGateway,
  projectKey: string,
  sprintId: number,
  options: CloseSprintOptions
): Promise<CloseSprintReport> {
  if (!Number.isInteger(sprintId) || sprintId <= 0) {
    throw new SeiriError(
      'El sprintId debe ser un entero positivo',
      'VALIDATION',
      'Usa seiri sprints <proyecto> para ver los IDs disponibles.'
    );
  }

  const { board, sprint } = await resolveSprint(
    gateway,
    projectKey,
    sprintId,
    options.boardId
  );

  const state = sprint.state.toLowerCase();
  if (state === 'closed') {
    return { board, sprint, dryRun: options.dryRun, outcome: 'ALREADY' };
  }

  if (state === 'future') {
    throw new SeiriError(
      `El sprint ${sprint.id} (${sprint.name}) esta en estado future.`,
      'VALIDATION',
      'Un sprint futuro debe iniciarse antes de poder cerrarse.'
    );
  }

  if (options.dryRun) {
    return { board, sprint, dryRun: true, outcome: 'DRY_RUN' };
  }

  const closed = await gateway.closeSprint({
    id: sprint.id,
    name: sprint.name,
    startDate: sprint.startDate,
    endDate: sprint.endDate,
  });
  return { board, sprint: closed, dryRun: false, outcome: 'CLOSED' };
}
