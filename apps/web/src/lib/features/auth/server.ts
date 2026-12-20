import { ApiError } from '$lib/api/client';
import { createServerApi } from '$lib/server/api';

export function createAuthApi(session?: string) {
	return createServerApi({
		session,
		fetch: (input, init) =>
			fetch(input, {
				...init,
				redirect: 'error',
				signal: AbortSignal.timeout(3000)
			})
	}).auth;
}

export function hasStatus(error: unknown, ...statuses: number[]): boolean {
	return error instanceof ApiError && statuses.includes(error.status);
}
