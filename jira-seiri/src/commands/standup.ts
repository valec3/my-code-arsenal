import type { Command } from 'commander';
import pc from 'picocolors';
import {
  buildStandupDigest,
  type StandupItem,
  type StandupReport,
} from '../application/standup-digest';
import { closeDatabase } from '../infrastructure/db/connection';
import { SqliteIssueStore } from '../infrastructure/db/issue-store';
import { EXIT } from '../shared/exit-codes';
import { log } from '../shared/logger';
import { parsePositiveInt } from '../shared/parse';
import { openProjectDatabase } from './project-db';
import { cachedProjectKey } from './project-gateway';

interface StandupCommandOptions {
  days: string;
  staleDays: string;
  sprint?: string;
  json: boolean;
}

export function registerStandupCommand(program: Command): void {
  program
    .command('standup')
    .argument('<project>', 'nombre del proyecto (carpeta en projects/)')
    .description('Resumen de WIP por persona, cuellos en Review y entregas recientes (offline)')
    .option('--days <n>', 'ventana en dias para entregas recientes en Done', '7')
    .option('--stale-days <n>', 'dias sin update para marcar alerta en WIP', '7')
    .option('--sprint <nameOrId>', 'filtra por nombre o ID de sprint')
    .option('--json', 'salida JSON para agentes o reportes', false)
    .action((project: string, options: StandupCommandOptions) => {
      const days = parsePositiveInt(options.days, '--days');
      const staleDays = parsePositiveInt(options.staleDays, '--stale-days');
      const { db } = openProjectDatabase(project);

      try {
        const store = new SqliteIssueStore(db);
        const projectKey = cachedProjectKey(store, project);
        const report = buildStandupDigest(store, projectKey, {
          days,
          staleDays,
          sprint: options.sprint,
        });

        if (options.json) {
          console.log(JSON.stringify({ ...report, exitCode: EXIT.OK }, null, 2));
          return;
        }

        printStandup(project, report);
      } finally {
        closeDatabase(db);
      }
    });
}

function printStandup(project: string, report: StandupReport): void {
  const { alerts } = report;
  log.title(`standup ${project} -> ${report.projectKey}`);
  if (report.sprintFilter) {
    log.info(`Filtro sprint: "${report.sprintFilter}"`);
  }
  log.info(
    `En progreso: ${alerts.inProgressCount} | En Review: ${alerts.inReviewCount} | Entregadas (${report.days}d): ${alerts.recentlyDoneCount} | Alertas WIP estancado: ${alerts.staleWipCount}`
  );

  console.log(`\n${pc.bold('En progreso por responsable')}`);
  if (report.inProgressByOwner.length === 0) {
    console.log(pc.dim('  Nada en progreso.'));
  } else {
    for (const group of report.inProgressByOwner) {
      console.log(`  ${pc.cyan(group.owner)} (${group.count})`);
      for (const item of group.items) {
        printStandupItem(item);
      }
    }
  }

  console.log(`\n${pc.bold(`En Review (${report.inReview.length})`)}`);
  if (report.inReview.length === 0) {
    console.log(pc.dim('  Sin issues esperando revision.'));
  } else {
    for (const item of report.inReview) {
      printStandupItem(item);
    }
  }

  console.log(`\n${pc.bold(`Cerradas ultimos ${report.days} dias (${report.recentlyDone.length})`)}`);
  if (report.recentlyDone.length === 0) {
    console.log(pc.dim('  Sin cierres recientes en el cache local.'));
  } else {
    for (const item of report.recentlyDone.slice(0, 20)) {
      printStandupItem(item);
    }
  }
}

function printStandupItem(item: StandupItem): void {
  const staleFlag = item.stale ? pc.red(` [ESTANCADO ${item.inactiveDays}d]`) : '';
  const age = !item.stale && item.inactiveDays !== null ? pc.dim(` (${item.inactiveDays}d)`) : '';
  const sprint = item.sprintName ? pc.dim(` [${item.sprintName}]`) : '';
  console.log(`    ${item.key.padEnd(9)} ${item.summary}${sprint}${age}${staleFlag}`);
}
