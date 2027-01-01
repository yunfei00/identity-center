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
