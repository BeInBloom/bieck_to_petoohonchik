import type { components } from '@pets/api-types';

import { ApiClient } from './client';

export type Category = components['schemas']['CategoryRead'];
export type CategoryInput = components['schemas']['CategoryWrite'];

export class CategoriesApi {
	readonly #client: ApiClient;

	constructor(client: ApiClient = new ApiClient()) {
		this.#client = client;
	}

	public list(): Promise<Category[]> {
		return this.#client.get<Category[]>('/categories');
	}

	public get(slug: string): Promise<Category> {
		return this.#client.get<Category>(categoryPath(slug));
	}

	public create(input: CategoryInput): Promise<Category> {
		return this.#client.post<Category>('/categories', input);
	}

	public update(slug: string, input: CategoryInput): Promise<Category> {
		return this.#client.put<Category>(categoryPath(slug), input);
	}

	public async delete(slug: string): Promise<void> {
		await this.#client.delete<void>(categoryPath(slug));
	}
}

function categoryPath(slug: string): string {
	return `/categories/${encodeURIComponent(slug)}`;
}
