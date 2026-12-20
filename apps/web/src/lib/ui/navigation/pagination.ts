export type PaginationItem = { type: 'page'; page: number } | { type: 'ellipsis'; key: string };

export function getPaginationItems(
	currentPage: number,
	totalPages: number,
	siblingCount = 1
): PaginationItem[] {
	const pages = new Set<number>([1, totalPages]);
	for (
		let page = Math.max(1, currentPage - siblingCount);
		page <= Math.min(totalPages, currentPage + siblingCount);
		page += 1
	) {
		pages.add(page);
	}

	const sortedPages = [...pages].sort((a, b) => a - b);
	const items: PaginationItem[] = [];
	for (const [index, page] of sortedPages.entries()) {
		const previousPage = sortedPages[index - 1];
		if (previousPage !== undefined && page - previousPage > 1) {
			items.push({ type: 'ellipsis', key: `${previousPage}-${page}` });
		}
		items.push({ type: 'page', page });
	}
	return items;
}
