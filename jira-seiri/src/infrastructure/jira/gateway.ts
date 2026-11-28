import { SeiriError } from '../../domain/errors';
import type { CreateIssueInput, Issue, IssueType, JiraField } from '../../domain/issue';
import type {
  CloseSprintInput,
  CreateSprintInput,
  JiraBoard,
  JiraSprint,
  StartSprintInput,
} from '../../domain/sprint';
import type { IssueTransition } from '../../domain/transition';
import type { JiraUser } from '../../domain/user';
import type { JiraGateway } from '../../ports/jira-gateway';
import { adfToPlainText, plainTextToAdf } from './adf';
import { JiraHttpClient, type JiraConnectionConfig } from './client';
import type {
  JiraBoardsPageDto,
  JiraCreateIssueResponseDto,
  JiraFieldDto,
  JiraIssueDto,
  JiraIssueFieldsDto,
  JiraIssueTypesPageDto,
  JiraSearchResponseDto,
  JiraSprintDto,
  JiraSprintsPageDto,
  JiraTransitionsResponseDto,
  JiraUserDto,
} from './dto';

const PAGE_SIZE = 100;
const AGILE_PAGE_SIZE = 50;

export interface JiraGatewayOptions {
  storyPointsField?: string;
  sprintField?: string;
}

export class HttpJiraGateway implements JiraGateway {
  constructor(
    private readonly http: JiraHttpClient,
    private readonly options: JiraGatewayOptions = {}
  ) {}

  async getMyself(): Promise<{ displayName: string; emailAddress: string }> {
    const data = await this.http.get<{ displayName?: string; emailAddress?: string }>('/myself');
    return {
      displayName: data.displayName ?? '',
      emailAddress: data.emailAddress ?? '',
    };
  }

  async getProject(key: string): Promise<{ key: string; name: string }> {
    const data = await this.http.get<{ key?: string; name?: string }>(
      `/project/${encodeURIComponent(key)}`
    );
    return { key: data.key ?? key, name: data.name ?? key };
  }

  async searchIssues(jql: string, fields: readonly string[]): Promise<Issue[]> {
    const issues: Issue[] = [];
    let nextPageToken: string | undefined;

    do {
      const params: Record<string, unknown> = {
        jql,
        fields: fields.join(','),
        maxResults: PAGE_SIZE,
      };
      if (nextPageToken) {
        params.nextPageToken = nextPageToken;
      }

      const page = await this.http.get<JiraSearchResponseDto>('/search/jql', params);
      for (const dto of page.issues ?? []) {
        issues.push(this.mapIssue(dto));
      }

      nextPageToken = page.nextPageToken;
    } while (nextPageToken);

    return issues;
  }

  async getIssue(key: string): Promise<Issue> {
    const dto = await this.http.get<JiraIssueDto>(`/issue/${encodeURIComponent(key)}`);
    return this.mapIssue(dto);
  }

  async getIssueTypes(projectKey: string): Promise<IssueType[]> {
    const types: IssueType[] = [];
    let startAt = 0;

    for (;;) {
      const page = await this.http.get<JiraIssueTypesPageDto>(
        `/issue/createmeta/${encodeURIComponent(projectKey)}/issuetypes`,
        { startAt, maxResults: PAGE_SIZE }
      );

      const batch = page.issueTypes ?? [];
      for (const dto of batch) {
        types.push({
          id: dto.id,
          name: dto.name,
          subtask: dto.subtask ?? false,
          hierarchyLevel: dto.hierarchyLevel ?? (dto.subtask ? -1 : 0),
        });
      }

      startAt += batch.length;
      const total = page.total ?? types.length;
      if (batch.length === 0 || startAt >= total) {
        break;
      }
    }

    return types;
  }

  async getFields(): Promise<JiraField[]> {
    const data = await this.http.get<JiraFieldDto[]>('/field');
    return data.map((field) => ({
      id: field.id,
      name: field.name,
      custom: field.custom ?? false,
      schemaCustom: field.schema?.custom,
    }));
  }

  async createIssue(input: CreateIssueInput): Promise<{ key: string; id: string }> {
    const fields: Record<string, unknown> = {
      project: { key: input.projectKey },
      summary: input.summary,
      description: plainTextToAdf(input.description),
      issuetype: { name: input.issueType },
    };

    if (input.parentKey) {
      fields.parent = { key: input.parentKey };
    }
    if (input.priority) {
      fields.priority = { name: input.priority };
    }
    if (input.labels && input.labels.length > 0) {
      fields.labels = input.labels;
    }
    if (input.storyPoints !== undefined) {
      if (!this.options.storyPointsField) {
        throw new SeiriError(
          'Falta configurar el campo de story points',
          'CONFIG',
          'Se resuelve con seiri pull o con JIRA_STORY_POINTS_FIELD'
        );
      }
      fields[this.options.storyPointsField] = input.storyPoints;
    }

    const created = await this.http.post<JiraCreateIssueResponseDto>('/issue', { fields });
    return { key: created.key, id: created.id };
  }

  async deleteIssue(key: string): Promise<void> {
    await this.http.delete(`/issue/${encodeURIComponent(key)}`);
  }

  async getTransitions(issueKey: string): Promise<IssueTransition[]> {
    const data = await this.http.get<JiraTransitionsResponseDto>(
      `/issue/${encodeURIComponent(issueKey)}/transitions`
    );

    return (data.transitions ?? []).map((transition) => ({
      id: transition.id,
      name: transition.name,
      to: transition.to?.name ?? transition.name,
    }));
  }

  async transitionIssue(issueKey: string, transitionId: string): Promise<void> {
    await this.http.post<void>(
      `/issue/${encodeURIComponent(issueKey)}/transitions`,
      { transition: { id: transitionId } }
    );
  }

  async listAssignableUsers(projectKey: string): Promise<JiraUser[]> {
    const users: JiraUser[] = [];
    let startAt = 0;

    for (;;) {
      const batch = await this.http.get<JiraUserDto[]>('/user/assignable/search', {
        project: projectKey,
        startAt,
        maxResults: PAGE_SIZE,
      });

      for (const dto of batch ?? []) {
        if (!dto.accountId) {
          continue;
        }
        users.push({
          accountId: dto.accountId,
          displayName: dto.displayName ?? dto.accountId,
          emailAddress: dto.emailAddress ?? null,
          active: dto.active ?? true,
        });
      }

      if (!batch || batch.length < PAGE_SIZE) {
        break;
      }
      startAt += batch.length;
    }

    return users;
  }

  async assignIssue(issueKey: string, accountId: string): Promise<void> {
    await this.http.put<void>(`/issue/${encodeURIComponent(issueKey)}/assignee`, {
      accountId,
    });
  }

  async listBoards(projectKey: string): Promise<JiraBoard[]> {
    const boards: JiraBoard[] = [];
    let startAt = 0;

    for (;;) {
      const page = await this.http.agileGet<JiraBoardsPageDto>('/board', {
        projectKeyOrId: projectKey,
        startAt,
        maxResults: AGILE_PAGE_SIZE,
      });

      const batch = page.values ?? [];
      for (const dto of batch) {
        boards.push({
          id: dto.id,
          name: dto.name ?? `Board ${dto.id}`,
          type: dto.type ?? 'unknown',
        });
      }

      if (page.isLast || batch.length < AGILE_PAGE_SIZE) {
        break;
      }
      startAt += batch.length;
    }

    return boards;
  }

  async listSprints(
    boardId: number,
    states: readonly string[] = ['active', 'future', 'closed']
  ): Promise<JiraSprint[]> {
    const sprints: JiraSprint[] = [];
    let startAt = 0;

    for (;;) {
      const page = await this.http.agileGet<JiraSprintsPageDto>(`/board/${boardId}/sprint`, {
        state: states.join(','),
        startAt,
        maxResults: AGILE_PAGE_SIZE,
      });

      const batch = page.values ?? [];
      for (const dto of batch) {
        sprints.push(this.mapSprint(dto, boardId));
      }

      if (page.isLast || batch.length < AGILE_PAGE_SIZE) {
        break;
      }
      startAt += batch.length;
    }

    return sprints;
  }

  async createSprint(input: CreateSprintInput): Promise<JiraSprint> {
    const payload: Record<string, unknown> = {
      name: input.name,
      originBoardId: input.boardId,
    };
    if (input.startDate) {
      payload.startDate = input.startDate;
    }
    if (input.endDate) {
      payload.endDate = input.endDate;
    }

    const dto = await this.http.agilePost<JiraSprintDto>('/sprint', payload);
    return this.mapSprint(dto, input.boardId);
  }

  async startSprint(input: StartSprintInput): Promise<JiraSprint> {
    return this.updateSprintState(input, 'active');
  }

  async closeSprint(input: CloseSprintInput): Promise<JiraSprint> {
    return this.updateSprintState(input, 'closed');
  }

  private async updateSprintState(
    input: StartSprintInput | CloseSprintInput,
    state: 'active' | 'closed'
  ): Promise<JiraSprint> {
    const payload: Record<string, unknown> = {
      name: input.name,
      state,
    };
    if (input.startDate) {
      payload.startDate = input.startDate;
    }
    if (input.endDate) {
      payload.endDate = input.endDate;
    }

    const dto = await this.http.agilePut<JiraSprintDto>(
      `/sprint/${input.id}`,
      payload
    );
    return this.mapSprint(dto, dto.originBoardId ?? 0);
  }

  async moveIssuesToSprint(sprintId: number, keys: readonly string[]): Promise<void> {
    await this.http.agilePost<void>(`/sprint/${sprintId}/issue`, { issues: [...keys] });
  }

  private mapSprint(dto: JiraSprintDto, fallbackBoardId: number): JiraSprint {
    return {
      id: dto.id,
      name: dto.name ?? `Sprint ${dto.id}`,
      state: dto.state ?? 'unknown',
      startDate: dto.startDate ?? null,
      endDate: dto.endDate ?? null,
      boardId: dto.originBoardId ?? fallbackBoardId,
    };
  }

  private mapIssue(dto: JiraIssueDto): Issue {
    const fields = dto.fields ?? {};
    const issueType = fields.issuetype ?? {};
    const sprint = this.readSprint(fields);

    return {
      key: dto.key,
      projectKey: projectKeyOf(dto.key),
      parentKey: fields.parent?.key ?? null,
      summary: fields.summary ?? '',
      description: adfToPlainText(fields.description).trim(),
      issueType: issueType.name ?? '',
      hierarchyLevel: issueType.hierarchyLevel ?? (issueType.subtask ? -1 : 0),
      status: fields.status?.name ?? 'Unknown',
      priority: fields.priority?.name ?? null,
      storyPoints: this.readStoryPoints(fields),
      labels: Array.isArray(fields.labels)
        ? fields.labels.filter((label): label is string => typeof label === 'string')
        : [],
      assigneeAccountId: fields.assignee?.accountId ?? null,
      assigneeName: fields.assignee?.displayName ?? null,
      sprintId: sprint?.id ?? null,
      sprintName: sprint?.name ?? null,
      jiraCreatedAt: fields.created ?? null,
      jiraUpdatedAt: fields.updated ?? null,
    };
  }

  private readSprint(fields: JiraIssueFieldsDto): { id: number; name: string } | null {
    const raw =
      (this.options.sprintField ? fields[this.options.sprintField] : undefined) ??
      fields.sprint ??
      findSprintFieldValue(fields);

    if (!raw) {
      return null;
    }

    const candidates = Array.isArray(raw) ? raw : [raw];
    const valid = candidates.filter(isSprintValue);
    if (valid.length === 0) {
      return null;
    }

    const active = valid.find((sprint) => sprint.state.toLowerCase() === 'active');
    if (active) {
      return { id: active.id, name: active.name };
    }

    const future = valid.find((sprint) => sprint.state.toLowerCase() === 'future');
    if (future) {
      return { id: future.id, name: future.name };
    }

    const latest = valid[valid.length - 1];
    return { id: latest.id, name: latest.name };
  }

  private readStoryPoints(fields: JiraIssueFieldsDto): number | null {
    if (!this.options.storyPointsField) {
      return null;
    }

    const value = fields[this.options.storyPointsField];
    return typeof value === 'number' ? value : null;
  }
}

interface SprintFieldEntry {
  id: number;
  name: string;
  state: string;
}

function isSprintValue(value: unknown): value is SprintFieldEntry {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.id === 'number' &&
    typeof candidate.name === 'string' &&
    typeof candidate.state === 'string'
  );
}

function findSprintFieldValue(fields: JiraIssueFieldsDto): unknown {
  for (const [key, value] of Object.entries(fields)) {
    if (!key.startsWith('customfield_') || !Array.isArray(value) || value.length === 0) {
      continue;
    }
    if (isSprintValue(value[0])) {
      return value;
    }
  }
  return null;
}

function projectKeyOf(issueKey: string): string {
  const separator = issueKey.lastIndexOf('-');
  return separator > 0 ? issueKey.slice(0, separator) : issueKey;
}

export function createJiraGateway(
  config: JiraConnectionConfig,
  options: JiraGatewayOptions = {}
): JiraGateway {
  return new HttpJiraGateway(new JiraHttpClient(config), options);
}
