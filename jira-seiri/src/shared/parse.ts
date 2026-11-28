import { SeiriError } from '../domain/errors';

export function parseThreshold(value: string): number {
  if (!/^\d+$/.test(value.trim())) {
    throw new SeiriError('--threshold debe ser un entero entre 0 y 100', 'VALIDATION');
  }

  const parsed = Number.parseInt(value, 10);
  if (parsed < 0 || parsed > 100) {
    throw new SeiriError('--threshold debe ser un entero entre 0 y 100', 'VALIDATION');
  }

  return parsed;
}

export function parsePositiveInt(value: string, flag: string): number {
  if (!/^\d+$/.test(value.trim())) {
    throw new SeiriError(`${flag} debe ser un entero positivo`, 'VALIDATION');
  }
  const parsed = Number.parseInt(value, 10);
  if (!Number.isFinite(parsed) || parsed <= 0) {
    throw new SeiriError(`${flag} debe ser un entero positivo`, 'VALIDATION');
  }
  return parsed;
}

export function parseOptionalPositiveInt(
  value: string | undefined,
  flag: string
): number | undefined {
  return value === undefined ? undefined : parsePositiveInt(value, flag);
}

export function parseCommaList(value: string | undefined): string[] | undefined {
  if (!value) {
    return undefined;
  }
  const items = value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
  return items.length > 0 ? items : undefined;
}
