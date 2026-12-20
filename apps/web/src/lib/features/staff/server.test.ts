import { expect, test, vi } from 'vitest';

import { ApiError } from '$lib/api/client';
import { handleStaffApiAuthError, requireStaff } from './server';

function event(role: 'user' | 'staff' | null, authUnavailable = false) {
	return {
		locals: {
			user: role ? { role, display_name: 'Модератор' } : null,
			authUnavailable
		},
		url: new URL('https://board.test/staff/categories?filter=active&/delete')
	} as never;
}

test('guest is redirected to login with a local next path', () => {
	try {
		requireStaff(event(null));
		throw new Error('guard did not redirect');
	} catch (cause) {
		expect(cause).toMatchObject({
			status: 303,
			location: '/login?next=%2Fstaff%2Fcategories%3Ffilter%3Dactive'
		});
	}
});

test('regular user receives 403 and staff passes the guard', () => {
	try {
		requireStaff(event('user'));
		throw new Error('guard did not reject the user');
	} catch (cause) {
		expect(cause).toMatchObject({ status: 403 });
	}
	expect(requireStaff(event('staff'))).toMatchObject({ role: 'staff' });
});

test('authentication outage does not become a login redirect', () => {
	try {
		requireStaff(event(null, true));
		throw new Error('guard did not reject the request');
	} catch (cause) {
		expect(cause).toMatchObject({ status: 503 });
	}
});

test('expired API session is cleared before redirecting to login', () => {
	const cookies = { delete: vi.fn() };
	const url = new URL('https://board.test/staff/comments');
	try {
		handleStaffApiAuthError(new ApiError('Unauthorized', 401, null), {
			cookies: cookies as never,
			url
		});
		throw new Error('API error did not redirect');
	} catch (cause) {
		expect(cause).toMatchObject({
			status: 303,
			location: '/login?next=%2Fstaff%2Fcomments'
		});
	}
	expect(cookies.delete).toHaveBeenCalledWith('session', { path: '/', secure: true });
});
