<script lang="ts">
	import { resolve } from '$app/paths';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Обзор модерации — Pets Board</title>
</svelte:head>

<section class="dashboard" aria-labelledby="staff-dashboard-title">
	<div class="dashboard__intro">
		<div>
			<h1 id="staff-dashboard-title">Обзор модерации</h1>
			<p>Управляйте структурой каталога и видимостью комментариев.</p>
		</div>
	</div>

	{#if data.loadError}
		<StatusNotice variant="error" message={data.loadError} />
	{/if}

	<div class="dashboard__grid">
		<a class="dashboard-card" href={resolve('/staff/categories')}>
			<span class="dashboard-card__label">Категории</span>
			<strong class="dashboard-card__value">{data.categoryCount ?? '—'}</strong>
			<span class="dashboard-card__description">
				Создание, редактирование и удаление разделов каталога
			</span>
			<span class="dashboard-card__link">Открыть категории</span>
		</a>
		<a class="dashboard-card" href={resolve('/staff/comments')}>
			<span class="dashboard-card__label">Комментарии</span>
			<strong class="dashboard-card__value">{data.commentCount ?? '—'}</strong>
			<span class="dashboard-card__description">
				{#if data.hiddenCommentCount !== null}
					Скрыто: {data.hiddenCommentCount}. Можно скрыть нарушающий правила комментарий или вернуть
					его.
				{:else}
					Проверка и изменение видимости комментариев
				{/if}
			</span>
			<span class="dashboard-card__link">Открыть комментарии</span>
		</a>
	</div>

	<aside class="dashboard__note">
		<h2>Модерация объявлений</h2>
		<p>Действия с объявлением находятся на его публичной странице рядом с содержимым.</p>
	</aside>
</section>

<style>
	.dashboard {
		display: grid;
		gap: 1.5rem;
	}

	.dashboard__intro h1 {
		margin: 0;
		font-size: clamp(1.75rem, 4vw, 2.35rem);
		line-height: 1.15;
	}

	.dashboard__intro p {
		margin: 0.6rem 0 0;
		color: var(--text-muted);
	}

	.dashboard__grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));
		gap: 1rem;
	}

	.dashboard-card {
		display: flex;
		flex-direction: column;
		min-height: 15rem;
		padding: 1.4rem;
		border: 1px solid var(--border);
		border-radius: calc(var(--radius) + 4px);
		background: var(--surface);
		box-shadow: var(--shadow-sm);
		transition:
			border-color 120ms ease,
			transform 120ms ease;
	}

	.dashboard-card:hover {
		border-color: var(--primary);
		transform: translateY(-2px);
	}

	.dashboard-card__label {
		color: var(--text-muted);
		font-weight: 650;
	}

	.dashboard-card__value {
		margin-top: 0.5rem;
		font-size: 2.75rem;
		line-height: 1.1;
	}

	.dashboard-card__description {
		margin-top: 0.8rem;
		color: var(--text-muted);
		line-height: 1.55;
	}

	.dashboard-card__link {
		margin-top: auto;
		padding-top: 1.25rem;
		color: var(--primary);
		font-weight: 700;
	}

	.dashboard__note {
		padding: 1.1rem 1.25rem;
		border-left: 3px solid var(--primary);
		border-radius: 0 var(--radius) var(--radius) 0;
		background: var(--surface);
	}

	.dashboard__note h2 {
		margin: 0;
		font-size: 1rem;
	}

	.dashboard__note p {
		margin: 0.4rem 0 0;
		color: var(--text-muted);
	}
</style>
