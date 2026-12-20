import { fail } from '@sveltejs/kit';
import type { PasswordResetConfirmInput } from '$lib/api/auth';
import { createAuthApi, hasStatus } from '$lib/features/auth/server';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = ({ url }) => ({
	token: url.searchParams.get('token') ?? ''
});

export const actions = {
	default: async ({ request }) => {
		const data = await request.formData();
		const token = typeof data.get('token') === 'string' ? String(data.get('token')) : '';
		const password =
			typeof data.get('new_password') === 'string' ? String(data.get('new_password')) : '';
		const confirmation =
			typeof data.get('password_confirmation') === 'string'
				? String(data.get('password_confirmation'))
				: '';

		if (!token) return fail(400, { message: 'Ссылка для сброса пароля не содержит токен.' });
		if (password.length < 8 || password.length > 256) {
			return fail(400, { message: 'Пароль должен содержать от 8 до 256 символов.' });
		}
		if (password !== confirmation) return fail(400, { message: 'Пароли не совпадают.' });

		const input: PasswordResetConfirmInput = { token, new_password: password };
		try {
			await createAuthApi().confirmPasswordReset(input);
		} catch (error) {
			if (hasStatus(error, 400, 422)) {
				return fail(400, {
					message: 'Ссылка недействительна или устарела. Запросите восстановление ещё раз.'
				});
			}
			return fail(503, {
				message: 'Восстановление пароля временно недоступно. Попробуйте позже.'
			});
		}

		return { success: 'Пароль изменён. Теперь вы можете войти с новым паролем.' };
	}
} satisfies Actions;
