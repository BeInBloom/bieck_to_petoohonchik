export type CategoryId = number | string;

export type CategoryListItem = {
	id: CategoryId;
	name: string;
	slug: string;
	parent_id?: CategoryId | null;
	children?: ReadonlyArray<CategoryListItem>;
};

export type CategoryTreeItem = Omit<CategoryListItem, 'children'> & {
	children: CategoryTreeItem[];
};

export function buildCategoryTree(categories: ReadonlyArray<CategoryListItem>): CategoryTreeItem[] {
	const nodes = new Map<CategoryId, CategoryTreeItem>();
	const parentIds = new Map<CategoryId, CategoryId | null>();

	function addItems(items: ReadonlyArray<CategoryListItem>, inheritedParent: CategoryId | null) {
		for (const item of items) {
			if (!nodes.has(item.id)) {
				const { children: nestedChildren, ...category } = item;
				nodes.set(item.id, { ...category, children: [] });
				parentIds.set(item.id, item.parent_id ?? inheritedParent);
				if (nestedChildren) addItems(nestedChildren, item.id);
			}
		}
	}

	addItems(categories, null);
	const roots: CategoryTreeItem[] = [];
	for (const [id, node] of nodes) {
		const parentId = parentIds.get(id);
		const parent = parentId === null || parentId === undefined ? undefined : nodes.get(parentId);
		if (parent && parentId !== id) parent.children.push(node);
		else roots.push(node);
	}
	return roots;
}
