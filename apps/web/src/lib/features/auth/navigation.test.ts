import { describe, expect, it } from 'vitest';
import { loginPath, safeNextPath } from './navigation';

describe('safeNextPath', () => {
	it('preserves local paths with query and hash', () => {
		expect(safeNextPath('/account/password?from=settings#password')).toBe(
			'/account/password?from=settings#password'
		);
	});

	it('preserves local query and hash after normalization', () => {
		expect(safeNextPath('/ads/../account?from=ads#profile')).toBe('/account?from=ads#profile');
	});

	it.each([
		null,
		undefined,
		'',
		'account',
		'https://example.com',
		'//example.com',
		'/ads/..//example.com',
		'/%2e%2e//example.com?next=1#test',
		'/a/..///example.com',
		'/\\example.com'
	])('rejects unsafe next path %s', (value) => {
		expect(safeNextPath(value)).toBe('/');
	});
});

describe('loginPath', () => {
	it('encodes a local return path', () => {
		expect(loginPath('/account/password')).toBe('/login?next=%2Faccount%2Fpassword');
	});

	it('uses the local fallback for an external return path', () => {
		expect(loginPath('https://example.com')).toBe('/login?next=%2F');
	});
});
