<script lang="ts">
	import { resolve } from '$app/paths';
	import AdForm from '$lib/features/ad-management/AdForm.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
</script>

<svelte:head>
	<title>Редактирование: {data.ad.title} — Pets Board</title>
</svelte:head>

<PageContainer>
	<header class="page-header">
		<a class="page-header__back" href={resolve('/my/ads')}>← Мои объявления</a>
		<h1>Редактирование объявления</h1>
		<p>Изменения текста, порядка и состава изображений применятся после сохранения.</p>
	</header>
	<div class="page-form">
		<AdForm
			categories={data.categories}
			initialValues={data.initialValues}
			images={data.images}
			result={form ?? undefined}
			adId={data.ad.id}
			submitLabel="Сохранить изменения"
		/>
	</div>
</PageContainer>

<style>
	.page-header {
		max-width: 48rem;
		margin: 0 auto 1.5rem;
	}

	.page-header__back {
		display: inline-flex;
		margin-bottom: 0.75rem;
		color: var(--primary);
		font-size: 0.9rem;
		font-weight: 600;
	}

	.page-header h1 {
		margin: 0;
		font-size: clamp(1.8rem, 4vw, 2.4rem);
		line-height: 1.15;
	}

	.page-header > p:last-child {
		margin: 0.65rem 0 0;
		color: var(--text-muted);
	}
</style>
