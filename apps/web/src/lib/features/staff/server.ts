import { error, fail, redirect, type ActionFailure, type RequestEvent } from '@sveltejs/kit';

import { ApiError } from '$lib/api/client';
import { createServerApi } from '$lib/server/api';
import { clearSession } from '$lib/server/auth';
import type {
	CategoryDeleteResult,
	CategoryFieldErrors,
	CategoryFormFailure,
	CategoryFormValues
} from './categories';

type StaffRequest = Pick<RequestEvent, 'locals' | 'url'>;
type StaffApiRequest = Pick<RequestEvent, 'cookies' | 'fetch'>;

export function requireStaff({ locals, url }: StaffRequest) {
	if (locals.authUnavailable) {
		error(503, 'Авторизация временно недоступна. Попробуйте позже.');
	}
	if (!locals.user) redirectToLogin(url);
	if (locals.user.role !== 'staff') {
		error(403, 'Недостаточно прав для доступа к служебному разделу.');
	}
	return locals.user;
}

export function staffApi(event: StaffApiRequest) {
	return createServerApi({
		fetch: event.fetch,
		session: event.cookies.get('session')
	});
}

export function handleStaffApiAuthError(
	cause: unknown,
	event: Pick<RequestEvent, 'cookies' | 'url'>
): asserts cause is ApiError {
	if (!(cause instanceof ApiError)) throw cause;
	if (cause.status === 401) {
		clearSession(event.cookies, event.url);
		redirectToLogin(event.url);
	}
	if (cause.status === 403) {
		error(403, 'Недостаточно прав для выполнения этого действия.');
	}
}

export function categoryFormError(
	cause: unknown,
	values: CategoryFormValues,
	event: Pick<RequestEvent, 'cookies' | 'url'>
): ActionFailure<CategoryFormFailure> {
	handleStaffApiAuthError(cause, event);
	const fieldErrors: CategoryFieldErrors = {};
	let message: string | undefined;

	if (cause.status === 409) {
		fieldErrors.slug = ['Категория с таким slug уже существует.'];
	} else if (cause.status === 404 && cause.message.includes('parent')) {
		fieldErrors.parent_id = ['Родительская категория не найдена.'];
	} else if (cause.status === 404) {
		message = 'Категория не найдена. Возможно, она уже удалена.';
	} else if (cause.status === 400 || cause.status === 422) {
		if (cause.message.includes('two levels')) {
			fieldErrors.parent_id = ['Допустимы только два уровня категорий.'];
		} else if (cause.message.includes('parent') || cause.message.includes('cycle')) {
			fieldErrors.parent_id = ['Выбранный родитель создаёт недопустимую иерархию.'];
		} else {
			for (const field of ['name', 'slug', 'parent_id'] as const) {
				if (cause.fieldErrors[field]) fieldErrors[field] = ['Проверьте значение этого поля.'];
			}
			if (Object.keys(fieldErrors).length === 0) {
				message = 'Проверьте название, slug и родительскую категорию.';
			}
		}
	} else {
		message = 'Не удалось сохранить категорию. Попробуйте ещё раз.';
	}

	const status = cause.status >= 400 && cause.status < 500 ? cause.status : 503;
	return fail(status, { values, fieldErrors, message });
}

export function categoryDeleteError(
	cause: unknown,
	slug: string,
	event: Pick<RequestEvent, 'cookies' | 'url'>
): ActionFailure<CategoryDeleteResult> {
	handleStaffApiAuthError(cause, event);
	let message = 'Не удалось удалить категорию. Попробуйте ещё раз.';
	if (cause.status === 404) message = 'Категория не найдена. Возможно, она уже удалена.';
	if (cause.status === 409 && cause.message.includes('children')) {
		message = 'Сначала удалите или переместите дочерние категории.';
	} else if (cause.status === 409 && cause.message.includes('ads')) {
		message = 'Категорию нельзя удалить, пока в ней есть объявления.';
	} else if (cause.status === 409) {
		message = 'Категория используется и не может быть удалена.';
	}
	const status = cause.status >= 400 && cause.status < 500 ? cause.status : 503;
	return fail(status, { slug, message, deleted: false });
}

export function staffLoadError(
	cause: unknown,
	event: Pick<RequestEvent, 'cookies' | 'url'>,
	notFoundMessage?: string
): string {
	handleStaffApiAuthError(cause, event);
	if (cause.status === 404 && notFoundMessage) error(404, notFoundMessage);
	if (cause.status === 404) return 'Запрошенные данные не найдены.';
	if (cause.status === 409) return 'Данные изменились. Обновите страницу и попробуйте снова.';
	return 'Не удалось загрузить данные. Попробуйте обновить страницу.';
}

function redirectToLogin(url: URL): never {
	const next = localNext(url);
	redirect(303, `/login?next=${encodeURIComponent(next)}`);
}

function localNext(url: URL): string {
	const params = new URLSearchParams();
	for (const [key, value] of url.searchParams) {
		if (!key.startsWith('/')) params.append(key, value);
	}
	const search = params.toString();
	return `${url.pathname}${search ? `?${search}` : ''}`;
}
