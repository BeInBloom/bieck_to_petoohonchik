import { error, fail, redirect } from '@sveltejs/kit';
import { ApiError } from '$lib/api/client';
import { createServerApi } from '$lib/server/api';
import { adFormValues } from '$lib/features/ad-management/form';
import { adImageViews, requireAdUser, saveAd } from '$lib/features/ad-management/server';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ params, locals, cookies, url }) => {
	requireAdUser(locals, url);
	const api = createServerApi({ session: cookies.get('session') });
	const id = Number(params.id);
	try {
		const [ad, categories] = await Promise.all([api.ads.get(id), api.categories.list()]);
		if (!ad.can_edit) error(403, 'У вас нет прав на редактирование этого объявления.');
		return { ad, categories, initialValues: adFormValues(ad), images: adImageViews(api, ad) };
	} catch (caught) {
		if (caught instanceof ApiError) {
			if (caught.status === 403) error(403, 'У вас нет прав на редактирование этого объявления.');
			if (caught.status === 404) error(404, 'Объявление не найдено.');
			if (caught.status === 0 || caught.status >= 500) {
				error(503, 'Не удалось загрузить объявление. Попробуйте позже.');
			}
		}
		throw caught;
	}
};

export const actions = {
	save: async ({ params, request, locals, cookies, url }) => {
		requireAdUser(locals, url);
		const api = createServerApi({ session: cookies.get('session') });
		const result = await saveAd(api, await request.formData(), Number(params.id));
		if (!result.ok) {
			if (result.status === 401) {
				redirect(303, `/login?next=${encodeURIComponent(`/ads/${params.id}/edit`)}`);
			}
			return fail(result.status, result);
		}
		redirect(303, '/my/ads?updated=1');
	}
} satisfies Actions;
