import { error, fail, redirect } from '@sveltejs/kit';
import { ApiError } from '$lib/api/client';
import { createServerApi } from '$lib/server/api';
import { adImageViews, requireAdUser } from '$lib/features/ad-management/server';
import type { Actions, PageServerLoad } from './$types';

const pageSize = 12;

export const load: PageServerLoad = async ({ locals, cookies, url }) => {
	requireAdUser(locals, url);
	const requestedPage = positivePage(url.searchParams.get('page'));
	const api = createServerApi({ session: cookies.get('session') });
	try {
		const page = await api.ads.listMine({
			limit: pageSize,
			offset: (requestedPage - 1) * pageSize
		});
		const totalPages = Math.max(1, Math.ceil(page.total / pageSize));
		if (requestedPage > totalPages) redirect(303, `/my/ads?page=${totalPages}`);
		return {
			ads: page.items.map((ad) => ({
				id: ad.id,
				title: ad.title,
				description: ad.description,
				price_minor: ad.price_minor,
				created_at: ad.created_at,
				published_at: ad.published_at,
				status: ad.hidden_at ? ('hidden' as const) : ('active' as const),
				images: adImageViews(api, ad),
				can_edit: ad.can_edit,
				can_delete: ad.can_delete
			})),
			currentPage: requestedPage,
			totalPages,
			total: page.total,
			notice: url.searchParams.has('created')
				? 'Объявление создано.'
				: url.searchParams.has('updated')
					? 'Изменения сохранены.'
					: url.searchParams.has('deleted')
						? 'Объявление удалено.'
						: undefined
		};
	} catch (caught) {
		if (caught instanceof ApiError && caught.status === 401) {
			redirect(303, `/login?next=${encodeURIComponent(url.pathname)}`);
		}
		if (caught instanceof ApiError) error(503, 'Не удалось загрузить ваши объявления.');
		throw caught;
	}
};

export const actions = {
	delete: async ({ request, locals, cookies, url }) => {
		requireAdUser(locals, url);
		const form = await request.formData();
		const id = Number(form.get('ad_id'));
		if (!Number.isSafeInteger(id) || id <= 0) {
			return fail(400, { deleteError: 'Не удалось определить объявление.' });
		}
		const api = createServerApi({ session: cookies.get('session') });
		try {
			await api.ads.delete(id);
		} catch (caught) {
			if (caught instanceof ApiError) {
				const message =
					caught.status === 403
						? 'У вас нет прав на удаление этого объявления.'
						: caught.status === 404
							? 'Объявление не найдено или уже удалено.'
							: caught.status === 401
								? 'Сессия истекла. Войдите снова.'
								: 'Не удалось удалить объявление. Попробуйте ещё раз.';
				return fail(caught.status || 503, { deleteError: message, deleteId: id });
			}
			return fail(503, { deleteError: 'Сервис временно недоступен. Попробуйте ещё раз.' });
		}
		redirect(303, '/my/ads?deleted=1');
	}
} satisfies Actions;

function positivePage(value: string | null): number {
	if (!value || !/^[1-9]\d*$/.test(value)) return 1;
	const page = Number(value);
	return Number.isSafeInteger(page) ? page : 1;
}
