<script lang="ts">
	import { navigating } from '$app/state';
	import { resolve } from '$app/paths';
	import AdCardGrid from '$lib/features/catalog/AdCardGrid.svelte';
	import { adHref, CATALOG_PAGE_SIZE, catalogHref } from '$lib/features/catalog/catalog-query';
	import CategoryList from '$lib/ui/categories/CategoryList.svelte';
	import type { CategoryListItem } from '$lib/ui/categories/category-tree';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import Button from '$lib/ui/forms/Button.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import TextField from '$lib/ui/forms/TextField.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import Pagination from '$lib/ui/navigation/Pagination.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const totalPages = $derived(Math.max(1, Math.ceil(data.total / CATALOG_PAGE_SIZE)));
	const loading = $derived(navigating.to?.url.pathname === '/ads');
	const hasFilters = $derived(Boolean(data.filters.search || data.filters.categoryId !== null));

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
			<p>Найдите питомца, товары или услуги по названию, описанию и категории.</p>
		</header>

		<form class="catalog-search" method="get" action={resolve('/ads')}>
			<div class="catalog-search__field">
				<FormField id="catalog-search" label="Поиск по объявлениям">
					<TextField
						id="catalog-search"
						name="search"
						type="search"
						value={data.filters.search}
						placeholder="Например, щенок или переноска"
					/>
				</FormField>
			</div>
			{#if data.filters.categoryId !== null}
				<input type="hidden" name="category" value={data.filters.categoryId} />
			{/if}
			<Button type="submit">Найти</Button>
		</form>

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
			<aside class="catalog-sidebar">
				<CategoryList
					categories={data.categories}
					selectedId={data.filters.categoryId}
					getHref={categoryHref}
					title="Категории"
				/>
			</aside>

			<section class="catalog-results" aria-label="Результаты поиска" aria-busy={loading}>
				{#if data.loadError}
					<StatusNotice variant="error" title="Каталог недоступен" message={data.loadError} />
					<a class="catalog-retry" href={resolve('/ads')}>Попробовать снова</a>
				{:else if !data.validationError && data.ads.length === 0}
					<EmptyState
						title={hasFilters ? 'Ничего не найдено' : 'Объявлений пока нет'}
						description={hasFilters
							? 'Измените поисковый запрос или выберите другую категорию.'
							: 'Свежие объявления появятся здесь после публикации.'}
					>
						{#snippet actions()}
							{#if hasFilters}
								<a class="catalog-reset" href={resolve('/ads')}>Сбросить фильтры</a>
							{/if}
						{/snippet}
					</EmptyState>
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
	.catalog-page {
		display: grid;
		gap: 1.5rem;
	}

	.catalog-header h1 {
		margin: 0;
		font-size: clamp(1.75rem, 4vw, 2.35rem);
		line-height: 1.2;
	}

	.catalog-header p {
		max-width: 46rem;
		margin: 0.5rem 0 0;
		color: var(--text-muted);
	}

	.catalog-search {
		display: flex;
		align-items: end;
		gap: 0.75rem;
		padding: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.catalog-search__field {
		min-width: 0;
		flex: 1;
	}

	.catalog-layout {
		display: grid;
		grid-template-columns: minmax(11rem, 15rem) minmax(0, 1fr);
		align-items: start;
		gap: 1.5rem;
	}

	.catalog-sidebar {
		padding: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.catalog-results {
		display: grid;
		gap: 1rem;
		min-width: 0;
	}

	.catalog-count {
		margin: 0;
		color: var(--text-muted);
		font-size: 0.9rem;
	}

	.catalog-retry,
	.catalog-reset {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		width: fit-content;
		padding: 0.65rem 0.9rem;
		border-radius: var(--radius);
		background: var(--primary);
		color: #fff;
		font-weight: 650;
	}

	@media (max-width: 719px) {
		.catalog-layout {
			grid-template-columns: 1fr;
		}

		.catalog-sidebar {
			overflow-x: auto;
		}
	}

	@media (max-width: 479px) {
		.catalog-search {
			align-items: stretch;
			flex-direction: column;
		}
	}
</style>
