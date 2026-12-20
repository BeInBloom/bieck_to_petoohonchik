import { fail, redirect } from '@sveltejs/kit';
import type { RegisterInput } from '$lib/api/auth';
import { setSession } from '$lib/server/auth';
import { createAuthApi, hasStatus } from '$lib/features/auth/server';
import { safeNextPath } from '$lib/features/auth/navigation';
import type { Actions, PageServerLoad } from './$types';

function unavailable(values: { email: string; displayName: string; next: string }) {
	return fail(503, { ...values, message: 'Регистрация временно недоступна. Попробуйте позже.' });
}

export const load: PageServerLoad = ({ locals, url }) => {
	const next = safeNextPath(url.searchParams.get('next'));
	if (locals.user) redirect(303, next);
	return { next };
};

export const actions = {
	default: async ({ request, cookies, url }) => {
		const data = await request.formData();
		const email = typeof data.get('email') === 'string' ? String(data.get('email')).trim() : '';
		const displayName =
			typeof data.get('display_name') === 'string' ? String(data.get('display_name')).trim() : '';
		const password = typeof data.get('password') === 'string' ? String(data.get('password')) : '';
		const confirmation =
			typeof data.get('password_confirmation') === 'string'
				? String(data.get('password_confirmation'))
				: '';
		const next = safeNextPath(
			typeof data.get('next') === 'string' ? String(data.get('next')) : null
		);
		const values = { email, displayName, next };

		if (!email || !displayName || !password || !confirmation) {
			return fail(400, { ...values, message: 'Заполните все поля.' });
		}
		if (displayName.length > 128) {
			return fail(400, { ...values, message: 'Имя должно содержать не более 128 символов.' });
		}
		if (password.length < 8 || password.length > 256) {
			return fail(400, { ...values, message: 'Пароль должен содержать от 8 до 256 символов.' });
		}
		if (password !== confirmation) {
			return fail(400, { ...values, message: 'Пароли не совпадают.' });
		}

		const input: RegisterInput = { email, display_name: displayName, password };
		let response: Response;
		try {
			response = (await createAuthApi().registerWithResponse(input)).response;
		} catch (error) {
			if (hasStatus(error, 409)) {
				return fail(409, { ...values, message: 'Пользователь с таким email уже зарегистрирован.' });
			}
			if (hasStatus(error, 400, 422)) {
				return fail(400, { ...values, message: 'Проверьте email, имя и пароль.' });
			}
			return unavailable(values);
		}

		if (!setSession(cookies, url, response.headers)) return unavailable(values);
		redirect(303, next);
	}
} satisfies Actions;
