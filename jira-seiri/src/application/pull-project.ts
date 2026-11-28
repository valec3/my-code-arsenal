import type { JiraGateway } from '../ports/jira-gateway';
import type { IssueStore } from '../ports/issue-store';
import { buildContext } from './build-context';

export interface PullOptions {
  project: string;
  projectKey: string;
  host: string;
  days: number;
  jql?: string;
  maxIssues: number;
  storyPointsField?: string;
  sprintField?: string;
}

export interface PullResult {
  projectKey: string;
  fetched: number;
  local: number;
  issueTypes: number;
  contextMarkdown: string;
}

const BASE_FIELDS = [
  'summary',
  'description',
  'issuetype',
  'status',
  'priority',
  'parent',
  'labels',
  'assignee',
  'created',
  'updated',
];

export async function pullProject(
  deps: { gateway: JiraGateway; store: IssueStore },
  options: PullOptions
): Promise<PullResult> {
  const jql = options.jql?.trim() || defaultJql(options.projectKey, options.days);
  const detected = await detectDynamicFields(deps.gateway, options);
  const fields = [...BASE_FIELDS];
  if (detected.storyPointsField && !fields.includes(detected.storyPointsField)) {
    fields.push(detected.storyPointsField);
  }
  if (detected.sprintField && !fields.includes(detected.sprintField)) {
    fields.push(detected.sprintField);
  }

  const [project, issueTypes, fetched] = await Promise.all([
    deps.gateway.getProject(options.projectKey),
    deps.gateway.getIssueTypes(options.projectKey),
    deps.gateway.searchIssues(jql, fields),
  ]);

  deps.store.saveSnapshot({ project, issueTypes, issues: fetched });

  const localIssues = deps.store.listIssues(options.projectKey);
  const contextMarkdown = buildContext(localIssues, issueTypes, {
    project: options.project,
    projectKey: options.projectKey,
    host: options.host,
    days: options.days,
    maxIssues: options.maxIssues,
    jql: options.jql?.trim() || undefined,
  });

  return {
    projectKey: options.projectKey,
    fetched: fetched.length,
    local: localIssues.length,
    issueTypes: issueTypes.length,
    contextMarkdown,
  };
}

export function defaultJql(projectKey: string, days: number): string {
  return `project = "${projectKey}" AND updated >= -${days}d ORDER BY updated DESC`;
}

async function detectDynamicFields(
  gateway: JiraGateway,
  options: PullOptions
): Promise<{ storyPointsField?: string; sprintField?: string }> {
  let storyPointsField = options.storyPointsField;
  let sprintField = options.sprintField;

  if (storyPointsField && sprintField) {
    return { storyPointsField, sprintField };
  }

  try {
    const allFields = (await gateway.getFields()) ?? [];
    if (!sprintField) {
      sprintField = allFields.find(
        (field) =>
          field.schemaCustom === 'com.pyxis.greenhopper.jira:gh-sprint' ||
          (field.custom && field.name.toLowerCase() === 'sprint')
      )?.id;
    }
    if (!storyPointsField) {
      storyPointsField = allFields.find(
        (field) => field.schemaCustom === 'com.pyxis.greenhopper.jira:jsw-story-points'
      )?.id;
    }
  } catch {
    // Si falla /field o un mock no lo implementa, seguimos con los campos base.
  }

  return { storyPointsField, sprintField };
}
