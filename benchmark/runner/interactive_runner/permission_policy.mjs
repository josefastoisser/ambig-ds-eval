import path from 'node:path';

export const PERMISSION_POLICY_VERSION = 'container-library-reads-v1';

// Used only with the existing isolated read-only container. No host, network,
// persistent permissions, or new tools are granted.
export function resolveContainerPermission(request) {
  const patterns = request.patterns;
  if (request.permission !== 'external_directory' || !Array.isArray(patterns) || !patterns.length) {
    return { reply: 'reject', reason: 'Permission is outside the container read policy.' };
  }
  const allowed = patterns.every(pattern => {
    if (typeof pattern !== 'string' || !pattern.startsWith('/') || pattern.includes('\\') || pattern.includes('\0')) return false;
    if (pattern.split('/').includes('..')) return false;
    const base = pattern.endsWith('/*') ? pattern.slice(0, -2) : pattern;
    if (/[?*\[\]{}]/.test(base) || path.posix.normalize(base) !== base) return false;
    return ['/workspace', '/tmp', '/usr/local/lib', '/usr/lib', '/usr/share'].some(root => base === root || base.startsWith(`${root}/`))
      || ['/proc/meminfo', '/proc/cpuinfo', '/proc/self/status'].includes(base);
  });
  return { reply: allowed ? 'once' : 'reject', reason: allowed ? 'Container workspace or installed library/resource read.' : 'Path is outside the container read policy.' };
}
