import type { components, paths } from '@pets/api-types';

import { ApiClient } from './client';

export type Ad = components['schemas']['AdRead'];
export type AdPage = components['schemas']['AdsPageRead'];
export type AdInput = components['schemas']['AdCreate'];
export type AdEditPayload = components['schemas']['AdEditPayload'];
export type AdUpdate = components['schemas']['AdUpdate'];
export type AdCreated = components['schemas']['AdCreated'];
export type AdImageOrder = components['schemas']['AdImageOrder'];
export type ListAdsQuery = NonNullable<paths['/ads']['get']['parameters']['query']>;
export type ListOwnAdsQuery = Pick<ListAdsQuery, 'limit' | 'offset'>;

export class AdsApi {
	readonly #client: ApiClient;

	constructor(client: ApiClient = new ApiClient()) {
		this.#client = client;
	}

	public list(query: ListAdsQuery = {}): Promise<AdPage> {
		return this.#client.get<AdPage>('/ads', { query });
	}

	public get(id: number): Promise<Ad> {
		return this.#client.get<Ad>(adPath(id));
	}

	public listMine(query: ListOwnAdsQuery = {}): Promise<AdPage> {
		return this.#client.get<AdPage>('/ads/mine', { query });
	}

	public create(input: AdInput): Promise<AdCreated> {
		return this.#client.post<AdCreated>('/ads', input);
	}

	public update(id: number, input: AdUpdate): Promise<Ad> {
		return this.#client.patch<Ad>(adPath(id), input);
	}

	public edit(id: number, payload: AdEditPayload, images: readonly File[]): Promise<Ad> {
		const data = new FormData();
		data.set('payload', JSON.stringify(payload));
		for (const image of images) data.append('images', image);
		return this.#client.put<Ad>(adPath(id), data);
	}

	public async delete(id: number): Promise<void> {
		await this.#client.delete<void>(adPath(id));
	}

	public hide(id: number): Promise<Ad> {
		return this.#client.post<Ad>(`${adPath(id)}/hide`);
	}

	public unhide(id: number): Promise<Ad> {
		return this.#client.post<Ad>(`${adPath(id)}/unhide`);
	}

	public addImages(id: number, images: readonly Blob[]): Promise<Ad> {
		return this.#client.post<Ad>(`${adPath(id)}/images`, imagesFormData(images));
	}

	public replaceImages(id: number, images: readonly Blob[]): Promise<Ad> {
		return this.#client.put<Ad>(`${adPath(id)}/images`, imagesFormData(images));
	}

	public reorderImages(id: number, imageIds: AdImageOrder['image_ids']): Promise<Ad> {
		const input: AdImageOrder = { image_ids: imageIds };
		return this.#client.put<Ad>(`${adPath(id)}/images/order`, input);
	}

	public async deleteImage(id: number, imageId: number): Promise<void> {
		await this.#client.delete<void>(`${adPath(id)}/images/${imageId}`);
	}

	public imageContentUrl(id: number, imageId: number): string {
		return `/api${adPath(id)}/images/${imageId}/content`;
	}
}

function adPath(id: number): string {
	return `/ads/${id}`;
}

function imagesFormData(images: readonly Blob[]): FormData {
	const data = new FormData();
	for (const image of images) data.append('data', image);
	return data;
}
