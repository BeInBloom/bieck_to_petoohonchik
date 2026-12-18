import { afterEach, expect, it, vi } from 'vitest';
import { restoreSession, setSession } from './auth';

const url = new URL('http://127.0.0.1/');
const cookies = {
	get: (name: string) => (name === 'session' ? 'token' : 'private'),
	delete: vi.fn()
};

afterEach(() => {
	vi.unstubAllGlobals();
	vi.clearAllMocks();
});

it('skips the API for guests with unrelated cookies', async () => {
	const fetch = vi.fn();
	vi.stubGlobal('fetch', fetch);
	const guest = { ...cookies, get: (name: string) => (name === 'other' ? 'private' : undefined) };
	expect(await restoreSession(guest, url)).toEqual({ user: null, authUnavailable: false });
	expect(fetch).not.toHaveBeenCalled();
});

it('sends only the session cookie and restores the current user', async () => {
	const user = { display_name: 'Анна' };
	const fetch = vi.fn().mockResolvedValue(Response.json(user));
	vi.stubGlobal('fetch', fetch);
	expect(await restoreSession(cookies, url)).toEqual({ user, authUnavailable: false });
	expect(fetch).toHaveBeenCalledTimes(1);
	const [endpoint, init] = fetch.mock.calls[0];
	expect(endpoint).toMatch(/\/auth\/me$/);
	expect(init.headers.get('cookie')).toBe('session=token');
	expect(init.signal).toBeInstanceOf(AbortSignal);
});

it('clears only invalid sessions', async () => {
	vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 401 })));
	expect(await restoreSession(cookies, url)).toEqual({ user: null, authUnavailable: false });
	expect(cookies.delete).toHaveBeenCalledWith('session', { path: '/', secure: false });
});

it.each([
	() => Promise.reject(new Error('offline')),
	() => Promise.resolve(new Response(null, { status: 503 })),
	() => Promise.resolve(new Response('invalid JSON'))
])('keeps the session when the API fails', async (fetch) => {
	vi.stubGlobal('fetch', fetch);
	expect(await restoreSession(cookies, url)).toEqual({ user: null, authUnavailable: true });
	expect(cookies.delete).not.toHaveBeenCalled();
});

it.each([false, true])('copies the session cookie with Secure=%s', (secure) => {
	const headers = new Headers();
	headers.append('set-cookie', 'other=private');
	headers.append(
		'set-cookie',
		'session=abc-_123; HttpOnly; SameSite=lax; Path=/' + (secure ? '; Secure' : '')
	);
	const set = vi.fn();
	expect(setSession({ set }, url, headers)).toBe(true);
	expect(set).toHaveBeenCalledExactlyOnceWith('session', 'abc-_123', {
		path: '/',
		httpOnly: true,
		sameSite: 'lax',
		secure
	});
});
