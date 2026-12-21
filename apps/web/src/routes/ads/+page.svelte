<script lang="ts">
	import { navigating } from '$app/state';
	import { resolve } from '$app/paths';
	import AdCardGrid from '$lib/features/catalog/AdCardGrid.svelte';
	import { adHref, CATALOG_PAGE_SIZE, catalogHref } from '$lib/features/catalog/catalog-query';
	import CategoryList from '$lib/ui/categories/CategoryList.svelte';
	import type { CategoryListItem } from '$lib/ui/categories/category-tree';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import AdSearch from '$lib/features/catalog/AdSearch.svelte';
	import { afterNavigate } from '$app/navigation';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import Pagination from '$lib/ui/navigation/Pagination.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const totalPages = $derived(Math.max(1, Math.ceil(data.total / CATALOG_PAGE_SIZE)));
	const loading = $derived(navigating.to?.url.pathname === '/ads');
	const hasFilters = $derived(Boolean(data.filters.search || data.filters.categoryId !== null));

	const selectedCategory = $derived(
		data.categories.find((category) => category.id === data.filters.categoryId)
	);

	afterNavigate(({ from, to, type }) => {
		if (
			type !== 'link' ||
			from?.route.id !== '/ads/[id]' ||
			!from.params ||
			from.url.search !== to?.url.search
		) {
			return;
		}
		const card = document.getElementById(`ad-${from.params.id}`);
		card?.querySelector('a')?.focus({ preventScroll: true });
		card?.scrollIntoView({ block: 'nearest', behavior: 'instant' });
	});

	function categoryHref(category: CategoryListItem | null) {
		return catalogHref(data.filters, {
			categoryId: category ? Number(category.id) : null,
			page: 1
		});
	}

	function pageHref(page: number) {
		return catalogHref(data.filters, { page });
	}
</script>

<svelte:head>
	<title>Каталог объявлений — Pets Board</title>
	<meta name="description" content="Поиск объявлений о животных по тексту и категориям." />
</svelte:head>

<PageContainer>
	<div class="catalog-page">
		<header class="catalog-header">
			<h1>Объявления</h1>
			<AdSearch search={data.filters.search} categoryId={data.filters.categoryId} />
		</header>

		{#if hasFilters || data.validationError}
			<div class="filters">
				{#if data.filters.search}
					<a
						href={resolve(catalogHref(data.filters, { search: '', page: 1 }) as '/ads')}
						aria-label="Убрать поисковый запрос"
						>{data.filters.search} <span aria-hidden="true">×</span></a
					>
				{/if}
				{#if selectedCategory}
					<a href={resolve(categoryHref(null) as '/ads')} aria-label="Убрать категорию"
						>{selectedCategory.name} <span aria-hidden="true">×</span></a
					>
				{/if}
				<a class="reset" href={resolve('/ads')}>Сбросить фильтры</a>
			</div>
		{/if}

		{#if loading}
			<StatusNotice variant="info" message="Загружаем объявления…" />
		{/if}
		{#if data.validationError}
			<StatusNotice
				variant="error"
				title="Проверьте параметры поиска"
				message={data.validationError}
			/>
		{/if}
		{#if data.categoriesError}
			<StatusNotice variant="warning" message={data.categoriesError} />
		{/if}

		<div class="catalog-layout">
			{#snippet categories()}
				<CategoryList
					categories={data.categories}
					selectedId={data.filters.categoryId}
					getHref={categoryHref}
					title="Категории"
				/>
			{/snippet}
			<aside class="catalog-sidebar">
				<div class="desktop-categories">{@render categories()}</div>
				<details class="mobile-categories">
					<summary>Категории</summary>
					{@render categories()}
				</details>
			</aside>

			<section class="catalog-results" aria-label="Результаты поиска" aria-busy={loading}>
				{#if data.loadError}
					<StatusNotice variant="error" title="Каталог недоступен" message={data.loadError} />
					<a
						class="catalog-retry"
						data-sveltekit-reload
						href={resolve(catalogHref(data.filters) as '/ads')}>Попробовать снова</a
					>
				{:else if !data.validationError && data.ads.length === 0}
					<EmptyState
						title={hasFilters ? 'Ничего не найдено' : 'Объявлений пока нет'}
						description={hasFilters
							? 'Измените поисковый запрос или выберите другую категорию.'
							: 'Свежие объявления появятся здесь после публикации.'}
					/>
				{:else if !data.validationError}
					<p class="catalog-count" aria-live="polite">
						{data.total === 1 ? 'Найдено 1 объявление' : `Найдено объявлений: ${data.total}`}
					</p>
					<AdCardGrid ads={data.ads} getHref={(ad) => adHref(data.filters, ad.id)} />
					<Pagination currentPage={data.filters.page} {totalPages} getHref={pageHref} />
				{/if}
			</section>
		</div>
	</div>
</PageContainer>

<style>
	.catalog-page,
	.catalog-results {
		display: grid;
		gap: 1.5rem;
	}
	.catalog-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1.5rem;
		background: var(--lavender);
		padding: 1.5rem 2rem;
		border-radius: 24px;
	}
	.catalog-header :global(form) {
		width: min(65%, 44rem);
	}
	h1 {
		font-size: clamp(1.5rem, 2.4vw, 2rem);
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.filters a {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		min-height: 44px;
		background: var(--surface-muted);
		border-radius: 1rem;
		padding: 0.5rem 1rem;
		font-weight: 700;
		color: var(--primary);
		overflow-wrap: anywhere;
		max-width: 100%;
	}
	.filters a:hover {
		background: var(--lavender);
	}
	.filters .reset {
		background: transparent;
		text-decoration: underline;
		text-underline-offset: 0.2em;
	}
	.catalog-layout {
		display: grid;
		grid-template-columns: clamp(12rem, 20vw, 16rem) minmax(0, 1fr);
		align-items: start;
		gap: 1.5rem;
	}
	.catalog-sidebar {
		background: white;
		border: 1px solid var(--border);
		border-radius: 16px;
		padding: 1rem;
	}
	.catalog-results {
		--columns: 3;
		gap: 1rem;
	}
	.catalog-count {
		font-size: 0.925rem;
		color: var(--text-muted);
		font-weight: 650;
	}
	.catalog-retry {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		width: fit-content;
		padding: 0.65rem 0.9rem;
		border-radius: var(--radius);
		background: var(--primary);
		color: white;
		font-weight: 700;
	}
	.mobile-categories {
		display: none;
	}
	@media (max-width: 760px) {
		.catalog-header {
			padding: 1rem;
			display: grid;
			gap: 0.75rem;
			border-radius: 18px;
		}
		.catalog-header :global(form) {
			width: 100%;
		}
		.catalog-layout,
		.catalog-page {
			grid-template-columns: minmax(0, 1fr);
			gap: 1rem;
		}
		.desktop-categories {
			display: none;
		}
		.mobile-categories {
			display: block;
		}
		summary {
			font-weight: 800;
			cursor: pointer;
			line-height: 44px;
		}
		.catalog-sidebar {
			padding: 0.25rem 1rem;
		}
	}
</style>
