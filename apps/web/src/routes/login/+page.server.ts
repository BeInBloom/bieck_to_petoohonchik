import { fail, redirect } from '@sveltejs/kit';
import type { LoginInput } from '$lib/api/auth';
import { setSession } from '$lib/server/auth';
import { createAuthApi, hasStatus } from '$lib/features/auth/server';
import { safeNextPath } from '$lib/features/auth/navigation';
import type { Actions, PageServerLoad } from './$types';

function unavailable(email: string, next: string) {
	return fail(503, {
		message: 'Авторизация временно недоступна. Попробуйте позже.',
		email,
		next
	});
}

export const load: PageServerLoad = ({ locals, url }) => {
	const next = safeNextPath(url.searchParams.get('next'));
	if (locals.user) redirect(303, next);
	return { next };
};

export const actions = {
	default: async ({ request, cookies, url }) => {
		const data = await request.formData();
		const email = data.get('email');
		const password = data.get('password');
		const next = safeNextPath(
			typeof data.get('next') === 'string' ? String(data.get('next')) : null
		);
		if (typeof email !== 'string' || !email.trim() || typeof password !== 'string' || !password) {
			return fail(400, {
				message: 'Введите email и пароль.',
				email: typeof email === 'string' ? email.trim() : '',
				next
			});
		}

		const credentials: LoginInput = { email: email.trim(), password };
		let response: Response;
		try {
			response = (await createAuthApi().loginWithResponse(credentials)).response;
		} catch (error) {
			if (hasStatus(error, 400, 401, 422)) {
				return fail(401, {
					message: 'Неверный email или пароль.',
					email: credentials.email,
					next
				});
			}
			return unavailable(credentials.email, next);
		}

		if (!setSession(cookies, url, response.headers)) return unavailable(credentials.email, next);
		redirect(303, next);
	}
} satisfies Actions;
