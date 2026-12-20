import { fail, redirect } from '@sveltejs/kit';
import { clearSession } from '$lib/server/auth';
import { createAuthApi, hasStatus } from '$lib/features/auth/server';
import type { Actions } from './$types';

export const actions = {
	default: async ({ cookies, url }) => {
		try {
			await createAuthApi(cookies.get('session')).logout();
		} catch (error) {
			if (!hasStatus(error, 401)) {
				return fail(503, {
					message: 'Не удалось выйти. Проверьте соединение и попробуйте ещё раз.'
				});
			}
		}

		clearSession(cookies, url);
		redirect(303, '/');
	}
} satisfies Actions;
