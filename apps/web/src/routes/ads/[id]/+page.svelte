<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import CommentForm from '$lib/features/comments/CommentForm.svelte';
	import CommentList from '$lib/features/comments/CommentList.svelte';
	import Price from '$lib/ui/ads/Price.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import Button from '$lib/ui/forms/Button.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import ImageGallery from '$lib/ui/media/ImageGallery.svelte';
	import ConfirmDialog from '$lib/ui/overlay/ConfirmDialog.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let pendingAction = $state<string | null>(null);
	let confirmOpen = $state(false);
	let deleteForm: HTMLFormElement | undefined = $state();

	const commentActionData = $derived(
		form && ('commentError' in form || 'commentSuccess' in form || 'content' in form) ? form : null
	);

	function formatDate(value: string | null | undefined): string {
		if (!value) return 'Не указана';
		return new Intl.DateTimeFormat('ru-RU', {
			dateStyle: 'long',
			timeStyle: 'short'
		}).format(new Date(value));
	}

	function requestDelete(event: MouseEvent) {
		event.preventDefault();
		const button = event.currentTarget as HTMLButtonElement;
		deleteForm = button.closest('form') ?? undefined;
		confirmOpen = true;
	}

	function confirmDelete() {
		const form = deleteForm;
		if (!form || pendingAction) return;
		confirmOpen = false;
		deleteForm = undefined;
		form.requestSubmit();
	}

	function submitAction(name: string): SubmitFunction {
		return ({ cancel }) => {
			if (pendingAction) return cancel();
			pendingAction = name;
			return async ({ update }) => {
				try {
					await update();
				} finally {
					pendingAction = null;
				}
			};
		};
	}
</script>

<svelte:head>
	<title>{data.ad.title} — Pets Board</title>
	<meta name="description" content={data.ad.description.slice(0, 160)} />
</svelte:head>

<PageContainer>
	<div class="ad-page">
		<a class="ad-page__back" href={resolve(data.backHref as '/ads')}>
			<span aria-hidden="true">←</span> Назад к объявлениям
		</a>

		{#if form && 'moderationError' in form && form.moderationError}
			<StatusNotice variant="error" title="Действие не выполнено" message={form.moderationError} />
		{:else if form && 'moderationSuccess' in form && form.moderationSuccess}
			<StatusNotice variant="success" message={form.moderationSuccess} />
		{/if}

		<article class="ad-details">
			<div class="ad-details__layout">
				<ImageGallery images={data.ad.images} label={`Изображения: ${data.ad.title}`} />
				<div class="ad-details__aside">
					<header class="ad-details__header">
						<div class="ad-details__heading">
							<div class="ad-details__category-row">
								<a
									class="ad-details__category"
									href={resolve(`/ads?category=${data.ad.category_id}` as '/ads')}
								>
									{data.ad.category_name ?? `Категория №${data.ad.category_id}`}
								</a>
								{#if data.ad.status !== 'active'}
									<span class="ad-details__status">
										{data.ad.status === 'hidden' ? 'Скрыто' : 'Удалено'}
									</span>
								{/if}
							</div>
							<h1>{data.ad.title}</h1>
							<p class="ad-details__owner">
								{data.ad.is_owner ? 'Ваше объявление' : `Автор: пользователь №${data.ad.owner_id}`}
							</p>
						</div>
						<Price amountMinor={data.ad.price_minor} />
					</header>

					{#if data.ad.can_edit || data.ad.can_delete || data.ad.can_moderate}
						<div class="ad-details__controls" aria-label="Управление объявлением">
							{#if data.ad.can_edit}
								<a
									class="ad-details__edit"
									href={resolve('/ads/[id]/edit', { id: String(data.ad.id) })}
								>
									Редактировать
								</a>
							{/if}
							{#if data.ad.can_moderate}
								<form
									method="post"
									action={data.ad.status === 'hidden' ? '?/unhide' : '?/hide'}
									use:enhance={submitAction('visibility')}
								>
									<Button type="submit" variant="secondary" disabled={pendingAction !== null}>
										{pendingAction === 'visibility'
											? 'Сохраняем…'
											: data.ad.status === 'hidden'
												? 'Опубликовать снова'
												: 'Скрыть объявление'}
									</Button>
								</form>
							{/if}
							{#if data.ad.can_delete}
								<form
									method="post"
									action={`?${data.backQuery ? `${data.backQuery}&` : ''}/delete`}
									use:enhance={submitAction('delete')}
								>
									<Button
										type="submit"
										variant="danger"
										disabled={pendingAction !== null}
										onclick={requestDelete}
									>
										{pendingAction === 'delete' ? 'Удаляем…' : 'Удалить объявление'}
									</Button>
								</form>
							{/if}
						</div>
					{/if}

					<section class="ad-details__contacts" aria-labelledby="contacts-title">
						<h2 id="contacts-title">Контакты</h2>
						<p>{data.ad.contacts}</p>
					</section>
					<dl class="ad-details__facts">
						<div>
							<dt>Создано</dt>
							<dd>{formatDate(data.ad.created_at)}</dd>
						</div>
						<div>
							<dt>Обновлено</dt>
							<dd>{formatDate(data.ad.updated_at)}</dd>
						</div>
					</dl>
				</div>
				<section class="ad-details__section" aria-labelledby="description-title">
					<h2 id="description-title">Описание</h2>
					<p class="ad-details__description">{data.ad.description}</p>
				</section>
			</div>
		</article>

		<section class="comments-section" aria-labelledby="comments-title">
			<header>
				<h2 id="comments-title">Комментарии</h2>
				{#if !data.commentsError}
					<p>
						{data.comments.length === 0
							? 'Обсуждение пока не началось.'
							: `Всего: ${data.comments.length}`}
					</p>
				{/if}
			</header>

			<CommentList comments={data.comments} loadError={data.commentsError} />

			{#if data.ad.status === 'active'}
				<div class="comments-section__composer">
					{#if data.user}
						<h3>Новый комментарий</h3>
						<CommentForm actionData={commentActionData} />
					{:else}
						<div class="comments-section__guest">
							<p>Войдите в аккаунт, чтобы задать вопрос или оставить комментарий.</p>
							<a href={resolve(`/login?next=${encodeURIComponent(data.returnPath)}` as '/login')}
								>Войти и прокомментировать</a
							>
						</div>
					{/if}
				</div>
			{:else if data.ad.status === 'hidden'}
				<p>Пока объявление скрыто, новые комментарии недоступны.</p>
			{/if}
		</section>
	</div>

	<ConfirmDialog
		bind:open={confirmOpen}
		title="Удалить объявление?"
		description={`«${data.ad.title}» будет скрыто из каталога. Это действие нельзя отменить в интерфейсе.`}
		confirmLabel="Удалить"
		busy={pendingAction === 'delete'}
		onconfirm={confirmDelete}
		oncancel={() => (deleteForm = undefined)}
	/>
</PageContainer>

<style>
	.ad-page {
		display: grid;
		gap: 1.5rem;
	}

	.ad-page__back {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		width: fit-content;
		min-height: 44px;
		color: var(--primary);
		font-weight: 600;
	}

	.ad-details {
		display: grid;
		gap: 1.5rem;
	}

	.ad-details__header {
		padding: 1.5rem;
		background: var(--lavender);
		border-radius: 20px;
		display: grid;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
	}

	.ad-details__heading {
		min-width: 0;
	}

	.ad-details__category-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.6rem;
		margin-bottom: 0.45rem;
	}

	.ad-details__category {
		color: var(--primary);
		font-size: 0.925rem;
		font-weight: 650;
	}

	.ad-details__status {
		padding: 0.15rem 0.5rem;
		border-radius: 999px;
		background: #fff0ed;
		color: var(--danger);
		font-size: 0.75rem;
		font-weight: 700;
	}

	h1 {
		margin: 0;
		font-size: clamp(1.4rem, 2.25vw, 2.1rem);
		line-height: 1.15;
		overflow-wrap: anywhere;
	}

	.ad-details__owner {
		margin: 0.55rem 0 0;
		color: var(--text-muted);
		font-size: 0.875rem;
	}

	.ad-details__controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.75rem;
		padding: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.ad-details__edit {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		padding: 0.75rem 1rem;
		border-radius: var(--radius);
		background: var(--primary);
		color: #fff;
		font-weight: 600;
	}

	.ad-details__layout {
		display: grid;
		grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr);
		align-items: start;
		gap: 1.5rem;
	}

	.ad-details__header :global(.price) {
		font-size: 1.6rem;
		white-space: normal;
		overflow-wrap: anywhere;
	}
	.ad-details__contacts {
		box-shadow: inset 5px 0 var(--lime);
	}

	.ad-details__aside {
		grid-row: span 2;
		display: grid;
		gap: 1.5rem;
		min-width: 0;
	}

	.ad-details__section,
	.ad-details__contacts,
	.ad-details__facts {
		padding: 1.25rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.ad-details__section h2,
	.ad-details__contacts h2 {
		margin: 0 0 0.75rem;
		font-size: 1.15rem;
	}

	.ad-details__description,
	.ad-details__contacts p {
		margin: 0;
		line-height: 1.65;
		overflow-wrap: anywhere;
		white-space: pre-wrap;
	}

	.ad-details__facts {
		display: grid;
		gap: 0.85rem;
		margin: 0;
	}

	.ad-details__facts div {
		display: grid;
		gap: 0.15rem;
	}

	.ad-details__facts dt {
		color: var(--text-muted);
		font-size: 0.8rem;
	}

	.ad-details__facts dd {
		margin: 0;
		font-size: 0.9rem;
	}

	.comments-section {
		display: grid;
		gap: 1.25rem;
		padding-top: 1rem;
		border-top: 1px solid var(--border);
	}

	.comments-section > header {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 1rem;
	}

	.comments-section h2 {
		margin: 0;
		font-size: 1.5rem;
	}

	.comments-section > header p {
		margin: 0;
		color: var(--text-muted);
		font-size: 0.875rem;
	}

	.comments-section__composer {
		display: grid;
		gap: 0.75rem;
		max-width: 46rem;
	}

	.comments-section__composer h3 {
		margin: 0;
		font-size: 1.1rem;
	}

	.comments-section__guest {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		padding: 1.25rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.comments-section__guest p {
		margin: 0;
		color: var(--text-muted);
	}

	.comments-section__guest a {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		padding: 0.65rem 0.9rem;
		border-radius: var(--radius);
		background: var(--primary);
		color: #fff;
		font-weight: 650;
	}

	@media (max-width: 799px) {
		.ad-details__layout {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	@media (max-width: 539px) {
		.ad-details__header {
			padding: 1rem;
		}
		.comments-section > header {
			flex-wrap: wrap;
		}
		.ad-details__aside,
		.ad-details__layout {
			gap: 1rem;
		}

		.ad-details__controls {
			align-items: stretch;
			flex-direction: column;
		}
	}
</style>
