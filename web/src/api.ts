export type Link = {rel: string; href: string; method: string};
export type Resource = {links: Link[]};
export type Note = Resource & {id: string; title: string; content: string; folderId: string | null; createdAt: string; updatedAt: string};
export type Summary = Omit<Note, 'content'> & {excerpt?: string};
export type Folder = Resource & {id: string; name: string};
export type Page<T> = Resource & {items: T[]};
export type Result<T> = {body: T; etag: string; url: string; location: string};
export class ApiError extends Error {
  constructor(public status: number, message: string, public uncertain = false) { super(message); }
}
export const entry = new URL('/api/', window.location.origin).href;
export function follow(resource: Resource, rel: string, base = entry): Link {
  const found = resource.links.find(l => l.rel === rel);
  if (!found) throw new ApiError(0, `Protocol error: missing ${rel} link.`);
  const url = new URL(found.href, base);
  if (url.origin !== new URL(entry).origin) throw new ApiError(0, 'Untrusted API link.');
  return {...found, href: url.href};
}
export async function request<T>(link: Link, body?: unknown, headers: Record<string, string> = {}): Promise<Result<T>> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(link.href, {method: link.method, credentials: 'omit', signal: controller.signal,
      headers: {Accept: 'application/json', ...(body === undefined ? {} : {'Content-Type': 'application/json'}), ...headers},
      body: body === undefined ? undefined : JSON.stringify(body)});
    if (response.status === 204) return {body: undefined as T, etag: '', url: response.url, location: ''};
    const isJson = /application\/(?:problem\+)?json/i.test(response.headers.get('Content-Type') || '');
    if (!isJson) throw new ApiError(response.status, `Service returned an unreadable response (${response.status}).`, link.method !== 'GET');
    const data = await response.json();
    if (!response.ok) {
      const fields = Array.isArray(data.errors) ? data.errors.map((e: {pointer: string; message: string}) => `${e.pointer}: ${e.message}`).join(' ') : '';
      // 4xx and the documented storage refusals (503 busy/unavailable, 507 full) are definite: nothing was committed.
      // Any other 5xx, gateway error or transport failure may have committed, so it stays uncertain for writes.
      const definite = response.status < 500 || response.status === 503 || response.status === 507;
      throw new ApiError(response.status, `${data.detail || 'Request failed.'} ${fields}`.trim(), !definite && link.method !== 'GET');
    }
    if (!data || !Array.isArray(data.links) || data.links.some((l: Link) => !l || typeof l.rel !== 'string' || typeof l.href !== 'string' || typeof l.method !== 'string'))
      throw new ApiError(0, 'Protocol error: invalid resource links.', link.method !== 'GET');
    return {body: data as T, etag: response.headers.get('ETag') || '', url: response.url, location: response.headers.get('Location') || ''};
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(0, 'Connection ended without confirmation. Check the connection and reconcile.', link.method !== 'GET');
  } finally { clearTimeout(timer); }
}
export function note(result: Result<Note>): Result<Note> {
  const n = result.body;
  if (!n || typeof n.id !== 'string' || typeof n.title !== 'string' || typeof n.content !== 'string' ||
      typeof n.updatedAt !== 'string' || !(n.folderId === null || typeof n.folderId === 'string') || !/^"[^"\s]+"$/.test(result.etag))
    throw new ApiError(0, 'Protocol error: incomplete note or revision.', true);
  return result;
}
export async function allPages<T>(first: Link): Promise<T[]> {
  let next: Link | undefined = first;
  const items: T[] = [];
  while (next) {
    const result: Result<Page<T>> = await request<Page<T>>(next);
    if (!Array.isArray(result.body.items)) throw new ApiError(0, 'Protocol error: missing collection items.');
    items.push(...result.body.items);
    next = result.body.links.some(l => l.rel === 'next') ? follow(result.body, 'next', result.url) : undefined;
  }
  return items;
}
