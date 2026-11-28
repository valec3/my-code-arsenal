#!/usr/bin/env node
import { Command } from 'commander';
import pc from 'picocolors';
import { registerApplyCommand } from './commands/apply';
import { registerAssignCommand } from './commands/assign';
import { registerAuditCommand } from './commands/audit';
import { registerInitCommand } from './commands/init';
import { registerIssuesCommand } from './commands/issues';
import { registerPullCommand } from './commands/pull';
import { registerSprintCloseCommand } from './commands/sprint-close';
import { registerSprintCreateCommand } from './commands/sprint-create';
import { registerSprintMoveCommand } from './commands/sprint-move';
import { registerSprintStartCommand } from './commands/sprint-start';
import { registerSprintsCommand } from './commands/sprints';
import { registerStandupCommand } from './commands/standup';
import { registerTransitionCommand } from './commands/transition';
import { registerUsersCommand } from './commands/users';
import { registerValidateCommand } from './commands/validate';
import { SeiriError } from './domain/errors';
import { EXIT, exitCodeFor } from './shared/exit-codes';

const VERSION = '0.1.0';

const program = new Command();

program
  .name('seiri')
  .description('Sincronizacion declarativa entre Jira Cloud y SQLite local')
  .version(VERSION);

registerInitCommand(program);
registerPullCommand(program);
registerValidateCommand(program);
registerApplyCommand(program);
registerTransitionCommand(program);
registerUsersCommand(program);
registerAssignCommand(program);
registerSprintsCommand(program);
registerSprintCreateCommand(program);
registerSprintStartCommand(program);
registerSprintCloseCommand(program);
registerSprintMoveCommand(program);
registerIssuesCommand(program);
registerAuditCommand(program);
registerStandupCommand(program);

program.addHelpText(
  'after',
  `
${pc.bold('Flujo de trabajo y liderazgo tecnico:')}
  1. seiri init <proyecto>       crea projects/<proyecto>/ y la base local
  2. seiri pull <proyecto>       Jira -> SQLite + .jira_context.md
  3. (el agente escribe)         migrations/YYYY-MM-DD_descripcion.json
  4. seiri validate <archivo>    chequeos locales, sin red
  5. seiri apply <archivo>       Jira -> SQLite (idempotente)
  6. seiri transition <proyecto> <keys...> --to <estado>
                                 mueve issues segun el workflow
  7. seiri users <proyecto>      lista usuarios asignables
  8. seiri assign <proyecto> <accountId> <keys...>
                                 asigna issues y sincroniza cache local
  9. seiri sprints <proyecto>    lista boards y sprints
 10. seiri sprint-create <proyecto> --name <nombre> [--start YYYY-MM-DD] [--end YYYY-MM-DD]
                                 crea un sprint futuro
 11. seiri sprint-start <proyecto> <sprintId>
                                 inicia un sprint futuro
 12. seiri sprint-close <proyecto> <sprintId>
                                 cierra un sprint activo
 13. seiri sprint-move <proyecto> <sprintId> <keys...>
                                 mueve issues en batch y sincroniza cache local
 14. seiri issues <proyecto>     consulta y filtra issues offline (FTS5)
 15. seiri audit <proyecto>      auditoria de WIP zombi, backlog y epicas
 16. seiri standup <proyecto>    resumen de equipo, Review y cierres recientes

Seiri nunca crea nada sin un archivo de migracion revisado.
`
);

program.parseAsync(process.argv).catch((error: unknown) => {
  if (error instanceof SeiriError) {
    console.error(`${pc.red('[error]')} ${error.message}`);
    if (error.hint) {
      console.error(pc.dim(`        ${error.hint}`));
    }
    process.exit(exitCodeFor(error.code));
  }

  const message = error instanceof Error ? error.message : String(error);
  console.error(`${pc.red('[error]')} ${message}`);
  process.exit(EXIT.UNEXPECTED);
});
