import type { Command } from 'commander';
import pc from 'picocolors';
import { queryIssues, type QueryIssuesReport } from '../application/query-issues';
import { closeDatabase } from '../infrastructure/db/connection';
import { SqliteIssueStore } from '../infrastructure/db/issue-store';
import { EXIT } from '../shared/exit-codes';
import { log } from '../shared/logger';
import {
  parseCommaList,
  parseOptionalPositiveInt,
  parsePositiveInt,
} from '../shared/parse';
import { openProjectDatabase } from './project-db';
import { cachedProjectKey } from './project-gateway';

interface IssuesCommandOptions {
  status?: string;
  assignee?: string;
  sprint?: string;
  epic?: string;
  type?: string;
  label?: string;
  search?: string;
  staleDays?: string;
  limit: string;
  json: boolean;
}

export function registerIssuesCommand(program: Command): void {
  program
    .command('issues')
    .argument('<project>', 'nombre del proyecto (carpeta en projects/)')
    .description('Consulta y filtra issues en el cache local SQLite sin tocar la red')
    .option('--status <statuses>', 'estados separados por coma (ej: "In Progress,In Review")')
    .option('--assignee <nameOrId>', 'nombre, accountId o "unassigned"')
    .option('--sprint <nameOrId>', 'nombre, ID de sprint o "none"')
    .option('--epic <key>', 'filtra por epica raiz (ej: ACME-100)')
    .option('--type <types>', 'tipos separados por coma (ej: Story,Subtask)')
    .option('--label <label>', 'filtra por label exacto')
    .option('--search <query>', 'busqueda full-text (FTS5) sobre key, summary y descripcion')
    .option('--stale-days <n>', 'solo issues sin actualizacion hace >= n dias')
    .option('--limit <n>', 'maximo de resultados a mostrar', '50')
    .option('--json', 'salida JSON para agentes', false)
    .action((project: string, options: IssuesCommandOptions) => {
      const limit = parsePositiveInt(options.limit, '--limit');
      const staleDays = parseOptionalPositiveInt(options.staleDays, '--stale-days');
      const { db } = openProjectDatabase(project);

      try {
        const store = new SqliteIssueStore(db);
        const projectKey = cachedProjectKey(store, project);

        const report = queryIssues(store, projectKey, {
          statuses: parseCommaList(options.status),
          assignee: options.assignee,
          sprint: options.sprint,
          epic: options.epic,
          types: parseCommaList(options.type),
          label: options.label,
          search: options.search,
          staleDays,
          limit,
        });

        if (options.json) {
          console.log(JSON.stringify({ ...report, exitCode: EXIT.OK }, null, 2));
          return;
        }

        printReport(project, report);
      } finally {
        closeDatabase(db);
      }
    });
}

function printReport(project: string, report: QueryIssuesReport): void {
  log.title(`issues ${project} -> ${report.projectKey}`);
  log.info(
    `Mostrando ${report.showing} de ${report.matched} coincidencias (cache local: ${report.totalLocal}).`
  );

  if (report.items.length === 0) {
    log.warn('No hay issues que coincidan con esos filtros.');
    return;
  }

  console.log(
    [
      pc.bold('Key'.padEnd(10)),
      pc.bold('Estado'.padEnd(13)),
      pc.bold('Tipo'.padEnd(10)),
      pc.bold('Owner'.padEnd(18)),
      pc.bold('Inact'.padEnd(6)),
      pc.bold('Resumen'),
    ].join(' ')
  );

  for (const item of report.items) {
    const owner = (item.assigneeName ?? 'Sin asignar').slice(0, 16);
    const inact = item.inactiveDays !== null ? `${item.inactiveDays}d` : '-';
    const sprintTag = item.sprintName ? pc.dim(` [${item.sprintName}]`) : '';
    console.log(
      [
        item.key.padEnd(10),
        item.status.slice(0, 12).padEnd(13),
        item.issueType.slice(0, 9).padEnd(10),
        owner.padEnd(18),
        inact.padEnd(6),
        `${item.summary}${sprintTag}`,
      ].join(' ')
    );
  }
}
