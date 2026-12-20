export type AdCardImage = {
	src: string;
	alt?: string;
};

export type AdCardData = {
	id: number | string;
	title: string;
	description: string;
	price_minor: number | null;
	created_at: string;
	published_at?: string | null;
	category_name?: string | null;
	images?: ReadonlyArray<AdCardImage>;
	status?: 'active' | 'hidden' | 'deleted';
};
