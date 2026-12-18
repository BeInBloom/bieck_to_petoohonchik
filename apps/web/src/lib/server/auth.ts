import { env } from '$env/dynamic/private';
import type { Cookies } from '@sveltejs/kit';
import type { CurrentUser } from '$lib/api/auth';

export function authRequest(path: string, session?: string, init: RequestInit = {}) {
	const baseUrl = env.API_BASE_URL || 'http://127.0.0.1:8000';
	const headers = new Headers(init.headers);
	headers.set('accept', 'application/json');
	if (session) headers.set('cookie', `session=${encodeURIComponent(session)}`);

	// Use server fetch so SvelteKit won't inherit browser cookies or authorization headers.
	return fetch(`${baseUrl}${path}`, {
		...init,
		headers,
		redirect: 'error',
		signal: AbortSignal.timeout(3000)
	});
}

export function clearSession(cookies: Pick<Cookies, 'delete'>, url: URL) {
	cookies.delete('session', { path: '/', secure: url.protocol === 'https:' });
}

export async function restoreSession(
	cookies: Pick<Cookies, 'get' | 'delete'>,
	url: URL
): Promise<App.Locals> {
	const guest = { user: null, authUnavailable: false };
	const session = cookies.get('session');
	if (!session) return guest;

	try {
		const response = await authRequest('/auth/me', session);
		if (response.status === 401) {
			clearSession(cookies, url);
			return guest;
		}
		if (response.ok) {
			const user: CurrentUser = await response.json();
			if (typeof user?.display_name === 'string') return { user, authUnavailable: false };
		}
	} catch {
		// Network errors, timeouts and invalid responses must leave the session intact.
	}
	return { user: null, authUnavailable: true };
}

export function setSession(cookies: Pick<Cookies, 'set'>, url: URL, headers: Headers): boolean {
	const cookie = headers.getSetCookie().find((value) => value.startsWith('session='));
	if (!cookie) return false;

	const [pair, ...attributes] = cookie.split(';');
	const token = pair.slice('session='.length);
	if (!/^[\w-]+$/.test(token)) return false;

	cookies.set('session', token, {
		path: '/',
		httpOnly: true,
		sameSite: 'lax',
		secure:
			url.protocol === 'https:' || attributes.some((attr) => attr.trim().toLowerCase() === 'secure')
	});
	return true;
}
