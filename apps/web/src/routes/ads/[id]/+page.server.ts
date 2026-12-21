import { error, fail, redirect } from '@sveltejs/kit';
import { ApiError } from '$lib/api/client';
import type { Ad } from '$lib/api/ads';
import type { Comment } from '$lib/api/comments';
import { catalogBackHref, catalogBackQuery } from '$lib/features/catalog/catalog-query';
import { presentAd } from '$lib/features/catalog/present-ad';
import { validateComment } from '$lib/features/comments/validation';
import { createServerApi } from '$lib/server/api';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, cookies, params, url }) => {
	if (!/^[1-9]\d*$/.test(params.id) || !Number.isSafeInteger(Number(params.id))) {
		error(404, 'Объявление не найдено.');
	}

	const adId = Number(params.id);
	const api = createServerApi({ fetch, session: cookies.get('session') });
	let sourceAd: Ad;
	try {
		sourceAd = await api.ads.get(adId);
	} catch (cause) {
		if (cause instanceof ApiError && (cause.status === 400 || cause.status === 404)) {
			error(404, 'Объявление не найдено.');
		}
		error(503, 'Не удалось загрузить объявление. Попробуйте позже.');
	}
	if (sourceAd.deleted_at) error(404, 'Объявление не найдено.');

	const [commentsResult, categoriesResult] = await Promise.allSettled([
		api.comments.list(adId),
		api.categories.list()
	]);
	const comments: Comment[] = commentsResult.status === 'fulfilled' ? commentsResult.value : [];
	const categories = categoriesResult.status === 'fulfilled' ? categoriesResult.value : [];

	return {
		ad: presentAd(sourceAd, categories, api.ads.imageContentUrl.bind(api.ads)),
		comments,
		commentsError:
			commentsResult.status === 'rejected'
				? 'Не удалось загрузить комментарии. Обновите страницу, чтобы попробовать снова.'
				: null,
		backHref: catalogBackHref(url.searchParams),
		backQuery: catalogBackQuery(url.searchParams),
		returnPath: `${url.pathname}${url.search}`
	};
};

export const actions = {
	comment: async ({ request, fetch, cookies, params }) => {
		const form = await request.formData();
		const content = typeof form.get('content') === 'string' ? String(form.get('content')) : '';
		const validation = validateComment(content);
		if (validation.error) return fail(400, { content, commentError: validation.error });

		const api = createServerApi({ fetch, session: cookies.get('session') });
		try {
			await api.comments.create(Number(params.id), { content: validation.content });
			return { commentSuccess: true };
		} catch (cause) {
			const commentError = commentErrorMessage(cause);
			const status = cause instanceof ApiError && cause.status >= 400 ? cause.status : 500;
			return fail(Math.min(status, 599), { content, commentError });
		}
	},

	hide: async ({ fetch, cookies, params }) => {
		return changeVisibility(true, fetch, cookies.get('session'), Number(params.id));
	},

	unhide: async ({ fetch, cookies, params }) => {
		return changeVisibility(false, fetch, cookies.get('session'), Number(params.id));
	},

	delete: async ({ fetch, cookies, params, url }) => {
		const api = createServerApi({ fetch, session: cookies.get('session') });
		try {
			await api.ads.delete(Number(params.id));
		} catch (cause) {
			return fail(actionStatus(cause), { moderationError: moderationErrorMessage(cause) });
		}
		redirect(303, catalogBackHref(url.searchParams));
	}
} satisfies Actions;

async function changeVisibility(
	hidden: boolean,
	fetcher: typeof fetch,
	session: string | undefined,
	adId: number
) {
	const api = createServerApi({ fetch: fetcher, session });
	try {
		if (hidden) await api.ads.hide(adId);
		else await api.ads.unhide(adId);
		return { moderationSuccess: hidden ? 'Объявление скрыто.' : 'Объявление снова опубликовано.' };
	} catch (cause) {
		return fail(actionStatus(cause), { moderationError: moderationErrorMessage(cause) });
	}
}

function commentErrorMessage(cause: unknown): string {
	if (!(cause instanceof ApiError)) return 'Не удалось добавить комментарий. Попробуйте позже.';
	if (cause.status === 401) return 'Сессия истекла. Войдите снова, чтобы оставить комментарий.';
	if (cause.status === 403) return 'У вас нет права оставлять комментарии.';
	if (cause.status === 404) return 'Объявление больше недоступно.';
	if (cause.status === 400 || cause.status === 422) return 'Проверьте текст комментария.';
	return 'Не удалось добавить комментарий. Попробуйте позже.';
}

function moderationErrorMessage(cause: unknown): string {
	if (!(cause instanceof ApiError)) return 'Не удалось выполнить действие. Попробуйте позже.';
	if (cause.status === 401) return 'Сессия истекла. Войдите снова.';
	if (cause.status === 403) return 'У вас нет права на это действие.';
	if (cause.status === 404) return 'Объявление больше недоступно.';
	return 'Не удалось выполнить действие. Попробуйте позже.';
}

function actionStatus(cause: unknown): number {
	return cause instanceof ApiError && cause.status >= 400 ? Math.min(cause.status, 599) : 500;
}
