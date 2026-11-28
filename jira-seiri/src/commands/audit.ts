import type { Command } from 'commander';
import pc from 'picocolors';
import {
  auditBacklog,
  type AuditedIssueItem,
  type AuditReport,
} from '../application/audit-backlog';
import { closeDatabase } from '../infrastructure/db/connection';
import { SqliteIssueStore } from '../infrastructure/db/issue-store';
import { EXIT } from '../shared/exit-codes';
import { log } from '../shared/logger';
import { parsePositiveInt } from '../shared/parse';
import { openProjectDatabase } from './project-db';
import { cachedProjectKey } from './project-gateway';

interface AuditCommandOptions {
  staleDays: string;
  backlogDays: string;
  epic?: string;
  limit: string;
  json: boolean;
}

export function registerAuditCommand(program: Command): void {
  program
    .command('audit')
    .argument('<project>', 'nombre del proyecto (carpeta en projects/)')
    .description('Audita la salud del backlog, WIP zombi y progreso por epica (offline)')
    .option('--stale-days <n>', 'dias sin update para marcar WIP como zombi', '14')
    .option('--backlog-days <n>', 'dias desde creacion para marcar To Do viejo', '60')
    .option('--epic <key>', 'acota la auditoria a una epica especifica')
    .option('--limit <n>', 'maximo de items por seccion', '15')
    .option('--json', 'salida JSON para agentes o dashboards', false)
    .action((project: string, options: AuditCommandOptions) => {
      const staleDays = parsePositiveInt(options.staleDays, '--stale-days');
      const backlogDays = parsePositiveInt(options.backlogDays, '--backlog-days');
      const limit = parsePositiveInt(options.limit, '--limit');
      const { db } = openProjectDatabase(project);

      try {
        const store = new SqliteIssueStore(db);
        const projectKey = cachedProjectKey(store, project);
        const report = auditBacklog(store, projectKey, {
          staleDays,
          backlogDays,
          epic: options.epic,
          limit,
        });

        if (options.json) {
          console.log(JSON.stringify({ ...report, exitCode: EXIT.OK }, null, 2));
          return;
        }

        printAuditReport(project, report);
      } finally {
        closeDatabase(db);
      }
    });
}

function printAuditReport(project: string, report: AuditReport): void {
  const { totals, ageBuckets } = report;
  log.title(`audit ${project} -> ${report.projectKey}`);
  log.info(
    `Total: ${totals.total} | Done: ${totals.done} (${totals.completionPct}%) | In Progress: ${totals.inProgress} | In Review: ${totals.inReview} | To Do: ${totals.toDo}`
  );
  log.info(
    `Antiguedad abiertos -> <30d: ${ageBuckets.under30} | 30-89d: ${ageBuckets.days30to89} | 90-179d: ${ageBuckets.days90to179} | 180+d: ${ageBuckets.over180}`
  );

  printSection(
    `WIP zombi (sin movimiento >= ${report.staleDays}d)`,
    report.wipZombies,
    (item) => `${item.inactiveDays ?? 0}d inact`
  );

  printSection(
    'WIP sin responsable asignado',
    report.unassignedWip,
    (item) => item.status
  );

  printSection(
    `Backlog To Do antiguo (>= ${report.backlogDays}d)`,
    report.oldestBacklog,
    (item) => `${item.ageDays ?? 0}d edad`
  );

  printSection(
    'Issues abiertas sin epica padre (huerfanas)',
    report.orphans,
    (item) => `${item.issueType}`
  );

  if (report.epics.length > 0) {
    console.log(`\n${pc.bold('Avance por epica abierta')}`);
    for (const epic of report.epics) {
      const pending = epic.total - epic.done;
      console.log(
        `  ${epic.key.padEnd(9)} ${String(epic.progressPct).padStart(3)}% (${epic.done}/${epic.total}, ${pending} pend, ${epic.staleCount} viejas) ${epic.summary}`
      );
    }
  }
}

function printSection(
  title: string,
  items: readonly AuditedIssueItem[],
  badge: (item: AuditedIssueItem) => string
): void {
  console.log(`\n${pc.bold(`${title} (${items.length})`)}`);
  if (items.length === 0) {
    console.log(pc.dim('  Sin hallazgos.'));
    return;
  }

  for (const item of items) {
    const owner = item.assigneeName ? ` @${item.assigneeName}` : '';
    console.log(
      `  ${pc.yellow(item.key.padEnd(9))} [${badge(item)}] (${item.status}${owner}) ${item.summary}`
    );
  }
}
