import { fail, type Actions } from '@sveltejs/kit';

import type { StaffComment } from '$lib/api/comments';
import { commentModerationError, type CommentModerationResult } from '$lib/features/staff/comments';
import { requireStaff, staffApi, staffLoadError } from '$lib/features/staff/server';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	requireStaff(event);
	let comments: StaffComment[] = [];
	let loadError: string | null = null;
	try {
		comments = await staffApi(event).comments.listStaff();
	} catch (cause) {
		loadError = staffLoadError(cause, event);
	}
	return { comments, loadError };
};

export const actions = {
	moderate: async (event) => {
		requireStaff(event);
		const form = await event.request.formData();
		const commentId = Number(form.get('comment_id'));
		const hiddenValue = form.get('hidden');
		if (
			!Number.isSafeInteger(commentId) ||
			commentId <= 0 ||
			(hiddenValue !== 'true' && hiddenValue !== 'false')
		) {
			return fail(400, {
				commentId: Number.isSafeInteger(commentId) ? commentId : 0,
				message: 'Некорректные параметры модерации. Обновите страницу.',
				success: false
			} satisfies CommentModerationResult);
		}

		const hidden = hiddenValue === 'true';
		try {
			await staffApi(event).comments.moderate(commentId, { hidden });
		} catch (cause) {
			return commentModerationError(cause, commentId, event);
		}
		return {
			commentId,
			message: hidden ? 'Комментарий скрыт.' : 'Комментарий снова опубликован.',
			success: true
		} satisfies CommentModerationResult;
	}
} satisfies Actions;
