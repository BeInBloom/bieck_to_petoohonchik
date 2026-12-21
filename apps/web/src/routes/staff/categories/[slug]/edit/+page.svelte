<script lang="ts">
	import { resolve } from '$app/paths';
	import CategoryForm from '$lib/features/staff/CategoryForm.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
</script>

<svelte:head>
	<title
		>{data.category ? `Редактирование ${data.category.name}` : 'Категория'} — модерация — Pets Board</title
	>
</svelte:head>

<section class="form-page" aria-labelledby="edit-category-title">
	<header>
		<a href={resolve('/staff/categories')}>← К категориям</a>
		<h1 id="edit-category-title">
			{data.category ? `Редактирование «${data.category.name}»` : 'Редактирование категории'}
		</h1>
		<p>Можно изменить название, slug и родительскую категорию.</p>
	</header>
	{#if data.loadError}
		<StatusNotice variant="error" message={data.loadError} />
		<a class="retry-link" href={resolve('/staff/categories/[slug]/edit', { slug: data.slug })}>
			Повторить загрузку
		</a>
	{:else if data.category}
		<CategoryForm categories={data.categories} category={data.category} {form} />
	{/if}
</section>

<style>
	.form-page {
		display: grid;
		gap: 1.25rem;
	}

	header > a {
		display: inline-flex;
		min-height: 40px;
		align-items: center;
		color: var(--primary);
		font-weight: 600;
	}

	h1 {
		margin: 0.35rem 0 0;
		font-size: clamp(1.75rem, 4vw, 2.35rem);
		line-height: 1.15;
		overflow-wrap: anywhere;
	}

	header p {
		margin: 0.55rem 0 0;
		color: var(--text-muted);
	}

	.retry-link {
		color: var(--primary);
		font-weight: 650;
		text-decoration: underline;
		text-underline-offset: 0.2em;
	}
</style>
