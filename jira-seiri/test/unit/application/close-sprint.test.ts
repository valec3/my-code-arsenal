import { describe, expect, it } from 'vitest';
import { closeSprint } from '../../../src/application/close-sprint';
import { SeiriError } from '../../../src/domain/errors';
import type { CloseSprintInput, JiraBoard, JiraSprint } from '../../../src/domain/sprint';
import type { JiraGateway } from '../../../src/ports/jira-gateway';

class FakeGateway {
  boards: JiraBoard[] = [{ id: 2, name: 'ENG board', type: 'simple' }];
  sprints: JiraSprint[] = [];
  closedInput: CloseSprintInput | null = null;

  async listBoards(): Promise<JiraBoard[]> {
    return [...this.boards];
  }

  async listSprints(): Promise<JiraSprint[]> {
    return [...this.sprints];
  }

  async closeSprint(input: CloseSprintInput): Promise<JiraSprint> {
    this.closedInput = input;
    return {
      id: input.id,
      name: input.name,
      state: 'closed',
      startDate: input.startDate ?? null,
      endDate: input.endDate ?? null,
      boardId: 2,
    };
  }
}

function build(state: string) {
  const fake = new FakeGateway();
  fake.sprints = [
    {
      id: 36,
      name: 'ENG Sprint 4',
      state,
      startDate: '2026-09-01T00:00:00.000Z',
      endDate: '2026-09-02T00:00:00.000Z',
      boardId: 2,
    },
  ];
  return { fake, gateway: fake as unknown as JiraGateway };
}

describe('closeSprint', () => {
  it('cierra un sprint activo', async () => {
    const { fake, gateway } = build('active');

    const report = await closeSprint(gateway, 'ENG', 36, { dryRun: false });

    expect(report.outcome).toBe('CLOSED');
    expect(report.sprint.state).toBe('closed');
    expect(fake.closedInput?.name).toBe('ENG Sprint 4');
  });

  it('es idempotente si ya estaba cerrado', async () => {
    const { fake, gateway } = build('closed');

    const report = await closeSprint(gateway, 'ENG', 36, { dryRun: false });

    expect(report.outcome).toBe('ALREADY');
    expect(fake.closedInput).toBeNull();
  });

  it('rechaza cerrar un sprint future', async () => {
    const { gateway } = build('future');

    await expect(closeSprint(gateway, 'ENG', 36, { dryRun: false })).rejects.toMatchObject({
      code: 'VALIDATION',
    });
  });

  it('en dry-run no llama a closeSprint', async () => {
    const { fake, gateway } = build('active');

    const report = await closeSprint(gateway, 'ENG', 36, { dryRun: true });

    expect(report.outcome).toBe('DRY_RUN');
    expect(fake.closedInput).toBeNull();
  });
});
