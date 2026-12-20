import { error, redirect } from '@sveltejs/kit';
import { ApiError } from '$lib/api/client';
import type { Ad } from '$lib/api/ads';
import type { createServerApi } from '$lib/server/api';
import {
	parseAdSubmission,
	validateImageFiles,
	type AdFormErrors,
	type AdFormResult,
	type AdFormValues,
	type AdImageView
} from './form';

type ServerApi = ReturnType<typeof createServerApi>;

export type AdSaveResult =
	| { ok: true; id: number }
	| ({ ok: false; status: number } & AdFormResult);

export function requireAdUser(locals: App.Locals, url: URL): NonNullable<App.Locals['user']> {
	if (locals.authUnavailable) {
		error(503, 'Авторизация временно недоступна. Попробуйте позже.');
	}
	if (!locals.user) {
		const next = `${url.pathname}${url.search}`;
		redirect(303, `/login?next=${encodeURIComponent(next)}`);
	}
	return locals.user;
}

export function adImageViews(api: ServerApi, ad: Ad): AdImageView[] {
	return [...ad.images]
		.sort((left, right) => left.position - right.position)
		.map((image) => ({
			id: image.id,
			src: api.ads.imageContentUrl(ad.id, image.id),
			name: image.original_filename
		}));
}

export async function saveAd(
	api: ServerApi,
	form: FormData,
	routeAdId?: number
): Promise<AdSaveResult> {
	const submission = parseAdSubmission(form);
	const submittedAdId = routeAdId ?? submittedId(form.get('ad_id'));
	const { images, originalImageIds, imageOrder, deletedImageIds, errors } = submission;
	const deleted = new Set(deletedImageIds);
	const retained = imageOrder.filter((id) => !deleted.has(id));
	const submittedIds = [...retained, ...deletedImageIds];
	if (
		new Set(submittedIds).size !== submittedIds.length ||
		submittedIds.length !== originalImageIds.length ||
		submittedIds.some((id) => !originalImageIds.includes(id)) ||
		(submittedAdId === undefined && originalImageIds.length > 0)
	) {
		errors.images = 'Проверьте порядок и список удаляемых изображений.';
	}
	const imageError = validateImageFiles(images, retained.length);
	if (imageError) errors.images = imageError;
	if (!submission.input || Object.keys(errors).length > 0) {
		return {
			ok: false,
			status: 400,
			values: submission.values,
			errors,
			adId: submittedAdId,
			message: 'Исправьте ошибки в форме.'
		};
	}

	let adId: number;
	try {
		if (submittedAdId !== undefined) {
			await api.ads.edit(
				submittedAdId,
				{
					...submission.input,
					original_image_ids: originalImageIds,
					image_order: retained,
					deleted_image_ids: deletedImageIds
				},
				images
			);
			return { ok: true, id: submittedAdId };
		}
		adId = (await api.ads.create(submission.input)).id;
	} catch (error) {
		return apiSaveFailure(error, submission.values, submittedAdId);
	}

	try {
		if (images.length > 0) await api.ads.addImages(adId, images);
	} catch {
		return {
			ok: false,
			status: 502,
			values: submission.values,
			errors: { images: 'Не удалось загрузить изображения.' },
			adId,
			partial: true,
			message:
				'Объявление создано, но изображения не загружены. Выберите файлы ещё раз и нажмите «Сохранить» — дубликат не будет создан.'
		};
	}
	return { ok: true, id: adId };
}

function saveFailure(
	status: number,
	values: AdFormValues,
	errors: AdFormErrors,
	adId?: number
): AdSaveResult {
	return {
		ok: false,
		status,
		values,
		errors,
		adId,
		message:
			status === 403
				? 'У вас нет прав на изменение этого объявления.'
				: 'Не удалось сохранить объявление.'
	};
}

function apiSaveFailure(error: unknown, values: AdFormValues, adId?: number): AdSaveResult {
	if (!(error instanceof ApiError)) {
		return {
			ok: false,
			status: 503,
			values,
			errors: {},
			adId,
			message: 'Сервис временно недоступен. Введённые данные сохранены, попробуйте ещё раз.'
		};
	}
	if (error.status === 409) {
		return {
			ok: false,
			status: 409,
			values,
			errors: {},
			adId,
			conflict: true,
			message:
				'Галерея изменилась. Изменения не сохранены. Скопируйте введённые данные перед обновлением страницы.'
		};
	}
	if (error.status === 401) {
		return {
			ok: false,
			status: 401,
			values,
			errors: {},
			adId,
			message: 'Сессия истекла. Войдите снова.'
		};
	}
	if (error.status === 403) return saveFailure(403, values, {}, adId);
	if (error.status === 404) {
		return {
			ok: false,
			status: 404,
			values,
			errors: {},
			adId,
			message: 'Объявление не найдено или уже удалено.'
		};
	}
	if (error.status === 400 || error.status === 422) {
		return {
			ok: false,
			status: 400,
			values,
			errors: {},
			adId,
			message: 'Сервис отклонил данные. Проверьте поля и выбранные изображения.'
		};
	}
	return {
		ok: false,
		status: error.status >= 500 || error.status === 0 ? 503 : 400,
		values,
		errors: {},
		adId,
		message: 'Не удалось сохранить объявление. Введённые данные сохранены, попробуйте ещё раз.'
	};
}

function submittedId(value: FormDataEntryValue | null): number | undefined {
	if (typeof value !== 'string' || !/^[1-9]\d*$/.test(value)) return undefined;
	const id = Number(value);
	return Number.isSafeInteger(id) ? id : undefined;
}
