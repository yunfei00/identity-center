// Called only after the cryptographic verification of the access token.
export function decide(claims, client, action) {
  if (!['catalog','records'].includes(client) || claims.azp !== client ||
      claims.typ !== 'Bearer' || typeof claims.sub !== 'string' || !claims.sub) return 401;
  const roles = claims.resource_access?.[client]?.roles;
  if (!Array.isArray(roles)) return 403;
  if (action === 'manage') return roles.includes('manager') ? 200 : 403;
  if (action === 'read') return roles.includes('access') || roles.includes('manager') ? 200 : 403;
  return 403;
}

// A locally verified grant is necessary. UserInfo re-evaluates session, user
// and role membership at request time, using the same bearer token.
export async function confirmManagement(claims, client, query) {
  const status = decide(claims, client, 'manage');
  if (status !== 200) return status;
  try {
    const response = await query();
    if (response.status === 401 || response.status === 403) return response.status;
    if (response.status !== 200) return 503;
    const info = await response.json();
    if (info.sub !== claims.sub) return 401;
    if (claims.exp <= Date.now() / 1000) return 401;
    return Array.isArray(info.live_roles) && info.live_roles.includes('manager') ? 200 : 403;
  } catch {
    return 503;
  }
}
