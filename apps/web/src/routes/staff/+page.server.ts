import type { PageServerLoad } from './$types';
import { requireStaff, staffApi, staffLoadError } from '$lib/features/staff/server';

export const load: PageServerLoad = async (event) => {
	requireStaff(event);
	const api = staffApi(event);
	const [categories, comments] = await Promise.allSettled([
		api.categories.list(),
		api.comments.listStaff()
	]);

	let loadError: string | null = null;
	if (categories.status === 'rejected') {
		loadError = staffLoadError(categories.reason, event);
	}
	if (comments.status === 'rejected') {
		loadError = staffLoadError(comments.reason, event);
	}

	const commentItems = comments.status === 'fulfilled' ? comments.value : [];
	return {
		categoryCount: categories.status === 'fulfilled' ? categories.value.length : null,
		commentCount: comments.status === 'fulfilled' ? comments.value.length : null,
		hiddenCommentCount:
			comments.status === 'fulfilled'
				? commentItems.filter((comment) => comment.hidden_at !== null).length
				: null,
		loadError
	};
};
