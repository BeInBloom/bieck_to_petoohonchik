import type { Ad } from '$lib/api/ads';
import type { Category } from '$lib/api/categories';

export type PresentedAd = Omit<Ad, 'images'> & {
	category_name: string | null;
	status: 'active' | 'hidden' | 'deleted';
	images: Array<{
		id: number;
		src: string;
		alt: string;
		position: number;
		original_filename: string;
	}>;
};

export function presentAd(
	ad: Ad,
	categories: readonly Category[],
	imageContentUrl: (adId: number, imageId: number) => string
): PresentedAd {
	return {
		...ad,
		category_name: categories.find((category) => category.id === ad.category_id)?.name ?? null,
		status: ad.deleted_at ? 'deleted' : ad.hidden_at ? 'hidden' : 'active',
		images: [...ad.images]
			.sort((left, right) => left.position - right.position)
			.map((image) => ({
				id: image.id,
				src: imageContentUrl(ad.id, image.id),
				alt: image.original_filename || ad.title,
				position: image.position,
				original_filename: image.original_filename
			}))
	};
}
