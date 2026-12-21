<script lang="ts">
	import { resolve } from '$app/paths';
	import CategoryForm from '$lib/features/staff/CategoryForm.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
</script>

<svelte:head>
	<title>Новая категория — модерация — Pets Board</title>
</svelte:head>

<section class="form-page" aria-labelledby="new-category-title">
	<header>
		<a href={resolve('/staff/categories')}>← К категориям</a>
		<h1 id="new-category-title">Новая категория</h1>
		<p>Заполните название, уникальный slug и положение в двухуровневой иерархии.</p>
	</header>
	{#if data.loadError}
		<StatusNotice
			variant="error"
			message={`${data.loadError} Можно создать корневую категорию, но список родителей недоступен.`}
		/>
	{/if}
	<CategoryForm categories={data.categories} {form} submitLabel="Создать категорию" />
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
	}

	header p {
		margin: 0.55rem 0 0;
		color: var(--text-muted);
	}
</style>
