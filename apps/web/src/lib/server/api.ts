import { env } from '$env/dynamic/private';

import { AdsApi } from '$lib/api/ads';
import { AuthApi } from '$lib/api/auth';
import { CategoriesApi } from '$lib/api/categories';
import { ApiClient } from '$lib/api/client';
import { CommentsApi } from '$lib/api/comments';

export type ServerApiOptions = {
	baseUrl?: string;
	fetch?: typeof fetch;
	session?: string;
};

export function serverApiBaseUrl(): string {
	return env.API_BASE_URL || 'http://127.0.0.1:8000';
}

export function createServerApi(options: ServerApiOptions = {}) {
	const headers = new Headers();
	if (options.session) headers.set('cookie', `session=${encodeURIComponent(options.session)}`);

	const client = new ApiClient({
		baseUrl: options.baseUrl ?? serverApiBaseUrl(),
		fetch: options.fetch,
		headers
	});
	return {
		ads: new AdsApi(client),
		auth: new AuthApi(client),
		categories: new CategoriesApi(client),
		comments: new CommentsApi(client)
	};
}
