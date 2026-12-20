import { error, fail, redirect } from '@sveltejs/kit';
import { createServerApi } from '$lib/server/api';
import { emptyAdFormValues } from '$lib/features/ad-management/form';
import { requireAdUser, saveAd } from '$lib/features/ad-management/server';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ locals, cookies, url }) => {
	requireAdUser(locals, url);
	const api = createServerApi({ session: cookies.get('session') });
	try {
		return {
			categories: await api.categories.list(),
			initialValues: emptyAdFormValues,
			images: []
		};
	} catch {
		error(503, 'Не удалось загрузить категории. Попробуйте позже.');
	}
};

export const actions = {
	save: async ({ request, locals, cookies, url }) => {
		requireAdUser(locals, url);
		const api = createServerApi({ session: cookies.get('session') });
		const result = await saveAd(api, await request.formData());
		if (!result.ok) {
			if (result.status === 401) redirect(303, `/login?next=${encodeURIComponent('/ads/new')}`);
			return fail(result.status, result);
		}
		redirect(303, '/my/ads?created=1');
	}
} satisfies Actions;
