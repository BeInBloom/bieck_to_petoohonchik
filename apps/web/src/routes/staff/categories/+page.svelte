<script lang="ts">
	import { resolve } from '$app/paths';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import StaffCategoryList from '$lib/features/staff/StaffCategoryList.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
</script>

<svelte:head>
	<title>Категории — модерация — Pets Board</title>
</svelte:head>

<section class="categories-page" aria-labelledby="categories-title">
	<header class="page-heading">
		<div>
			<h1 id="categories-title">Категории</h1>
			<p>Каталог поддерживает корневые категории и один уровень подкатегорий.</p>
		</div>
		<a class="page-heading__action" href={resolve('/staff/categories/new')}>Создать категорию</a>
	</header>

	{#if form?.deleted}
		<StatusNotice variant="success" message={form.message} />
	{:else if data.successMessage}
		<StatusNotice variant="success" message={data.successMessage} />
	{/if}
	{#if data.loadError}
		<StatusNotice variant="error" message={data.loadError} />
	{:else if data.categories.length === 0}
		<EmptyState
			title="Категорий пока нет"
			description="Создайте первый корневой раздел, затем при необходимости добавьте подкатегории."
			actionLabel="Создать категорию"
			actionHref="/staff/categories/new"
		/>
	{:else}
		<StaffCategoryList categories={data.categories} {form} />
	{/if}
</section>

<style>
	.categories-page {
		display: grid;
		gap: 1.25rem;
	}

	.page-heading {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
	}

	.page-heading h1 {
		margin: 0;
		font-size: clamp(1.75rem, 4vw, 2.35rem);
		line-height: 1.15;
	}

	.page-heading p {
		margin: 0.55rem 0 0;
		color: var(--text-muted);
	}

	.page-heading__action {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		padding: 0.7rem 1rem;
		border-radius: var(--radius);
		background: var(--primary);
		color: #fff;
		font-weight: 650;
	}

	.page-heading__action:hover {
		background: var(--primary-hover);
	}
</style>
