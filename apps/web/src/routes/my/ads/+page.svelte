<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import AdCard from '$lib/ui/ads/AdCard.svelte';
	import EmptyState from '$lib/ui/feedback/EmptyState.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import Button from '$lib/ui/forms/Button.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import Pagination from '$lib/ui/navigation/Pagination.svelte';
	import ConfirmDialog from '$lib/ui/overlay/ConfirmDialog.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let deleting = $state(false);
	let confirmOpen = $state(false);
	let selectedTitle = $state('');
	let deleteForm: HTMLFormElement | undefined = $state();

	function requestDelete(event: MouseEvent, title: string) {
		event.preventDefault();
		const button = event.currentTarget as HTMLButtonElement;
		deleteForm = button.closest('form') ?? undefined;
		selectedTitle = title;
		confirmOpen = true;
	}

	function clearDeleteSelection() {
		selectedTitle = '';
		deleteForm = undefined;
	}

	function confirmDelete() {
		const form = deleteForm;
		if (!form || deleting) return;
		confirmOpen = false;
		clearDeleteSelection();
		form.requestSubmit();
	}

	const submitDelete: SubmitFunction = ({ cancel }) => {
		if (deleting) return cancel();
		deleting = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				deleting = false;
			}
		};
	};
</script>

<svelte:head>
	<title>Мои объявления — Pets Board</title>
</svelte:head>

<PageContainer>
	<header class="page-header">
		<div>
			<p class="page-header__eyebrow">Личный кабинет</p>
			<h1>Мои объявления</h1>
			<p>
				{data.total === 0 ? 'Здесь появятся ваши объявления.' : `Всего объявлений: ${data.total}`}
			</p>
		</div>
		<a class="page-header__create" href={resolve('/ads/new')}>Добавить объявление</a>
	</header>

	{#if data.notice}<StatusNotice variant="success" message={data.notice} />{/if}
	{#if form?.deleteError}<StatusNotice variant="error" message={form.deleteError} />{/if}
	{#if deleting}<StatusNotice message="Удаляем объявление…" />{/if}

	{#if data.ads.length === 0}
		<EmptyState
			title="У вас пока нет объявлений"
			description="Создайте первое объявление, добавьте контакты и изображения."
			actionLabel="Создать объявление"
			actionHref="/ads/new"
		/>
	{:else}
		<div class="ad-list" aria-busy={deleting}>
			{#each data.ads as ad (ad.id)}
				<AdCard {ad}>
					{#snippet actions()}
						{#if ad.can_edit}<a
								class="ad-action"
								href={resolve('/ads/[id]/edit', { id: String(ad.id) })}>Редактировать</a
							>{/if}
						{#if ad.can_delete}
							<form method="post" action="?/delete" use:enhance={submitDelete}>
								<input type="hidden" name="ad_id" value={ad.id} />
								<Button
									type="submit"
									variant="danger"
									disabled={deleting}
									onclick={(event) => requestDelete(event, ad.title)}
								>
									Удалить
								</Button>
							</form>
						{/if}
					{/snippet}
				</AdCard>
			{/each}
		</div>
		<Pagination
			currentPage={data.currentPage}
			totalPages={data.totalPages}
			getHref={(page) => `/my/ads?page=${page}`}
			label="Страницы моих объявлений"
		/>
	{/if}

	<ConfirmDialog
		bind:open={confirmOpen}
		title="Удалить объявление?"
		description={`«${selectedTitle}» будет скрыто из каталога. Это действие нельзя отменить в интерфейсе.`}
		confirmLabel="Удалить"
		busy={deleting}
		onconfirm={confirmDelete}
		oncancel={clearDeleteSelection}
	/>
</PageContainer>

<style>
	.page-header {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 1.5rem;
		padding: clamp(1rem, 3vw, 2rem);
		border-radius: 20px;
		background: var(--lavender);
	}

	.page-header__eyebrow {
		margin: 0 0 0.35rem;
		color: var(--primary);
		font-size: 0.875rem;
		font-weight: 650;
	}

	.page-header h1 {
		margin: 0;
		font-size: clamp(1.3rem, 3vw, 2rem);
		line-height: 1.15;
	}

	.page-header > div > p:last-child {
		margin: 0.5rem 0 0;
		color: var(--text-muted);
	}

	.page-header__create,
	.ad-action {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		padding: 0.7rem 1rem;
		border-radius: var(--radius);
		font-weight: 600;
	}

	.page-header__create {
		background: var(--primary);
		color: #fff;
	}

	.page-header__create:hover {
		background: var(--primary-hover);
	}

	.ad-list {
		display: grid;
		gap: 1rem;
		margin: 1.25rem 0;
	}

	.ad-action {
		border: 1px solid var(--border);
		background: var(--surface);
		font-size: 0.875rem;
	}

	.ad-action:hover {
		background: var(--surface-muted);
	}

	.ad-list :global(.ad-card__actions .button) {
		min-height: 44px;
		font-size: 0.875rem;
	}
</style>
