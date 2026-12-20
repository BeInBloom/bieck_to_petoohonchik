import { fail } from '@sveltejs/kit';
import type { PasswordResetInput } from '$lib/api/auth';
import { createAuthApi, hasStatus } from '$lib/features/auth/server';
import type { Actions } from './$types';

export const actions = {
	default: async ({ request }) => {
		const data = await request.formData();
		const email = typeof data.get('email') === 'string' ? String(data.get('email')).trim() : '';
		if (!email) return fail(400, { email, message: 'Введите email.' });

		const input: PasswordResetInput = { email };
		try {
			await createAuthApi().requestPasswordReset(input);
		} catch (error) {
			if (hasStatus(error, 400, 422)) {
				return fail(400, { email, message: 'Введите корректный email.' });
			}
			return fail(503, {
				email,
				message: 'Восстановление пароля временно недоступно. Попробуйте позже.'
			});
		}

		return {
			success:
				'Если аккаунт с таким email существует, мы отправили ссылку для восстановления пароля.'
		};
	}
} satisfies Actions;
