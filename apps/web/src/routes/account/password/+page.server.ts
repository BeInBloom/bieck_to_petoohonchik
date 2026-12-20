import { fail, type Actions } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import type { PasswordChangeInput } from '$lib/api/auth';
import { createAuthApi, hasStatus } from '$lib/features/auth/server';
import { requireAdUser } from '$lib/features/ad-management/server';

export const load: PageServerLoad = ({ locals, url }) => {
	requireAdUser(locals, url);
	return {};
};

export const actions = {
	default: async ({ request, cookies, locals, url }) => {
		requireAdUser(locals, url);
		const data = await request.formData();
		const currentPassword =
			typeof data.get('current_password') === 'string' ? String(data.get('current_password')) : '';
		const newPassword =
			typeof data.get('new_password') === 'string' ? String(data.get('new_password')) : '';
		const confirmation =
			typeof data.get('password_confirmation') === 'string'
				? String(data.get('password_confirmation'))
				: '';

		if (!currentPassword) return fail(400, { message: 'Введите текущий пароль.' });
		if (newPassword.length < 8 || newPassword.length > 256) {
			return fail(400, { message: 'Новый пароль должен содержать от 8 до 256 символов.' });
		}
		if (newPassword !== confirmation) return fail(400, { message: 'Новые пароли не совпадают.' });

		const input: PasswordChangeInput = {
			current_password: currentPassword,
			new_password: newPassword
		};
		try {
			await createAuthApi(cookies.get('session')).changePassword(input);
		} catch (error) {
			if (hasStatus(error, 401)) return fail(401, { message: 'Текущий пароль указан неверно.' });
			if (hasStatus(error, 400, 422)) {
				return fail(400, { message: 'Проверьте текущий и новый пароль.' });
			}
			return fail(503, { message: 'Смена пароля временно недоступна. Попробуйте позже.' });
		}

		return { success: 'Пароль изменён. Текущая сессия сохранена.' };
	}
} satisfies Actions;
