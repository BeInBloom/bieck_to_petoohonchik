<script lang="ts">
	/* eslint-disable svelte/no-navigation-without-resolve */
	import { buildCategoryTree, type CategoryListItem } from './category-tree';

	type Props = {
		categories: ReadonlyArray<CategoryListItem>;
		selectedId?: string | number | null;
		selectedSlug?: string | null;
		baseHref?: string;
		categoryParam?: string;
		getHref?: (category: CategoryListItem | null) => string;
		title?: string;
		showAll?: boolean;
		allLabel?: string;
	};

	let {
		categories,
		selectedId = null,
		selectedSlug = null,
		baseHref = '/',
		categoryParam = 'category',
		getHref,
		title = 'Категории',
		showAll = true,
		allLabel = 'Все категории'
	}: Props = $props();

	const headingId = $props.id();
	const tree = $derived(buildCategoryTree(categories));
	const nothingSelected = $derived(selectedId === null && selectedSlug === null);

	function isSelected(category: CategoryListItem): boolean {
		return selectedId === category.id || selectedSlug === category.slug;
	}

	function hrefFor(category: CategoryListItem | null): string {
		if (getHref) return getHref(category);
		if (!category) return baseHref;
		const separator = baseHref.includes('?') ? '&' : '?';
		return `${baseHref}${separator}${encodeURIComponent(categoryParam)}=${encodeURIComponent(category.slug)}`;
	}
</script>

<nav class="category-list" aria-labelledby={headingId}>
	<h2 id={headingId} class="category-list__title">{title}</h2>
	<ul class="category-list__items">
		{#if showAll}
			<li>
				<a
					class="category-list__link category-list__link--all"
					href={hrefFor(null)}
					aria-current={nothingSelected ? 'page' : undefined}
				>
					{allLabel}
				</a>
			</li>
		{/if}
		{#each tree as category (category.id)}
			<li class="category-list__item">
				<a
					class="category-list__link"
					href={hrefFor(category)}
					aria-current={isSelected(category) ? 'page' : undefined}
				>
					{category.name}
				</a>
				{#if category.children.length > 0}
					<ul class="category-list__children">
						{#each category.children as child (child.id)}
							<li>
								<a
									class="category-list__link category-list__link--child"
									href={hrefFor(child)}
									aria-current={isSelected(child) ? 'page' : undefined}
								>
									{child.name}
								</a>
							</li>
						{/each}
					</ul>
				{/if}
			</li>
		{/each}
	</ul>
</nav>

<style>
	.category-list {
		min-width: 0;
	}

	.category-list__title {
		margin: 0 0 0.75rem;
		font-size: 1rem;
		line-height: 1.4;
	}

	.category-list__items,
	.category-list__children {
		display: grid;
		gap: 0.2rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.category-list__children {
		margin: 0.2rem 0 0.45rem 0.75rem;
		padding-left: 0.65rem;
		border-left: 1px solid var(--border);
	}

	.category-list__link {
		display: flex;
		align-items: center;
		min-height: 44px;
		padding: 0.5rem 0.65rem;
		border-radius: calc(var(--radius) - 2px);
		color: var(--text-muted);
		font-size: 0.925rem;
		line-height: 1.35;
		overflow-wrap: anywhere;
	}

	.category-list__link:hover {
		background: var(--surface-muted);
		color: var(--text);
	}

	.category-list__link[aria-current='page'] {
		background: var(--lavender);
		color: var(--primary-hover);
		font-weight: 700;
	}

	.category-list__link--child {
		font-size: 0.875rem;
	}
</style>
