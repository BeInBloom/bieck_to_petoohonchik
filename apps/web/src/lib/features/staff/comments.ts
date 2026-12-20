import { fail, type ActionFailure, type RequestEvent } from '@sveltejs/kit';

import { handleStaffApiAuthError } from './server';

export type CommentModerationResult = {
	commentId: number;
	message: string;
	success: boolean;
};

export function commentModerationError(
	cause: unknown,
	commentId: number,
	event: Pick<RequestEvent, 'cookies' | 'url'>
): ActionFailure<CommentModerationResult> {
	handleStaffApiAuthError(cause, event);
	let message = 'Не удалось изменить видимость комментария. Попробуйте ещё раз.';
	if (cause.status === 404) message = 'Комментарий не найден. Возможно, он уже удалён.';
	if (cause.status === 409)
		message = 'Комментарий изменился. Обновите страницу и попробуйте снова.';
	const status = cause.status >= 400 && cause.status < 500 ? cause.status : 503;
	return fail(status, { commentId, message, success: false });
}
