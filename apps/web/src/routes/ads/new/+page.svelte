<script lang="ts">
	import AdForm from '$lib/features/ad-management/AdForm.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
</script>

<svelte:head>
	<title>Новое объявление — Pets Board</title>
</svelte:head>

<PageContainer>
	<header class="page-header">
		<p class="page-header__eyebrow">Мои объявления</p>
		<h1>Новое объявление</h1>
		<p>Опишите питомца или товар и оставьте публичные контакты для связи.</p>
	</header>
	<div class="page-form">
		<AdForm
			categories={data.categories}
			initialValues={data.initialValues}
			images={data.images}
			result={form ?? undefined}
			submitLabel={form?.adId ? 'Сохранить' : 'Создать объявление'}
		/>
	</div>
</PageContainer>

<style>
	.page-header {
		max-width: 48rem;
		margin: 0 auto 1.5rem;
	}

	.page-header__eyebrow {
		margin: 0 0 0.35rem;
		color: var(--primary);
		font-size: 0.875rem;
		font-weight: 650;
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

	.page-form {
		max-width: 48rem;
		margin: 0 auto;
	}
</style>
