import type { components } from '@pets/api-types';

import { ApiClient } from './client';

export type Comment = components['schemas']['CommentRead'];
export type StaffComment = components['schemas']['StaffCommentRead'];
export type CommentInput = components['schemas']['CommentCreate'];
export type CommentCreated = components['schemas']['CommentCreated'];
export type CommentVisibilityInput = components['schemas']['CommentVisibilityUpdate'];

export class CommentsApi {
	readonly #client: ApiClient;

	constructor(client: ApiClient = new ApiClient()) {
		this.#client = client;
	}

	public list(adId: number): Promise<Comment[]> {
		return this.#client.get<Comment[]>(commentsPath(adId));
	}

	public create(adId: number, input: CommentInput): Promise<CommentCreated> {
		return this.#client.post<CommentCreated>(commentsPath(adId), input);
	}

	public listStaff(): Promise<StaffComment[]> {
		return this.#client.get<StaffComment[]>('/staff/comments');
	}

	public moderate(id: number, input: CommentVisibilityInput): Promise<StaffComment> {
		return this.#client.patch<StaffComment>(`/staff/comments/${id}`, input);
	}
}

function commentsPath(adId: number): string {
	return `/ads/${adId}/comments`;
}
