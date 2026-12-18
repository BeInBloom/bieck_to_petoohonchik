import { fail, redirect } from '@sveltejs/kit';
import { authRequest, clearSession, setSession } from '$lib/server/auth';
import type { LoginInput } from '$lib/api/auth';
import type { Actions } from './$types';

function unavailable() {
	return fail(503, { message: 'Авторизация временно недоступна. Попробуйте позже.' });
}

export const actions = {
	login: async ({ request, cookies, url }) => {
		const form = await request.formData();
		const email = form.get('email');
		const password = form.get('password');
		if (typeof email !== 'string' || !email.trim() || typeof password !== 'string' || !password) {
			return fail(400, { message: 'Введите email и пароль.' });
		}

		const credentials: LoginInput = { email: email.trim(), password };
		const response = await authRequest('/auth/login', undefined, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify(credentials)
		}).catch(() => null);
		if (response?.status === 400 || response?.status === 401) {
			return fail(response.status, { message: 'Неверный email или пароль.' });
		}
		if (!response?.ok || !setSession(cookies, url, response.headers)) return unavailable();
		redirect(303, '/');
	},

	logout: async ({ cookies, url }) => {
		const response = await authRequest('/auth/logout', cookies.get('session'), {
			method: 'POST'
		}).catch(() => null);
		if (!response?.ok && response?.status !== 401) return unavailable();

		clearSession(cookies, url);
		redirect(303, '/');
	}
} satisfies Actions;
