<script lang="ts">
	import { navigating, page } from '$app/state';
	import { resolve } from '$app/paths';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	function current(path: string, exact = false) {
		return exact ? page.url.pathname === path : page.url.pathname.startsWith(path);
	}
</script>

<PageContainer>
	<div class="staff-layout">
		<header class="staff-header">
			<div>
				<p class="staff-header__eyebrow">Модерация</p>
				<p class="staff-header__title">Служебный раздел</p>
			</div>
			<nav class="staff-nav" aria-label="Служебный раздел">
				<a href={resolve('/staff')} aria-current={current('/staff', true) ? 'page' : undefined}
					>Обзор</a
				>
				<a
					href={resolve('/staff/categories')}
					aria-current={current('/staff/categories') ? 'page' : undefined}
				>
					Категории
				</a>
				<a
					href={resolve('/staff/comments')}
					aria-current={current('/staff/comments') ? 'page' : undefined}
				>
					Комментарии
				</a>
			</nav>
		</header>
		{#if navigating.to}
			<p class="staff-loading" role="status">Загружаем данные…</p>
		{/if}
		{@render children()}
	</div>
</PageContainer>

<style>
	.staff-layout {
		display: grid;
		gap: 1.5rem;
	}

	.staff-header {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		padding-bottom: 1rem;
		border-bottom: 1px solid var(--border);
	}

	.staff-header__eyebrow,
	.staff-header__title {
		margin: 0;
	}

	.staff-header__eyebrow {
		color: var(--primary);
		font-size: 0.8rem;
		font-weight: 700;
		letter-spacing: 0.06em;
		text-transform: uppercase;
	}

	.staff-header__title {
		margin-top: 0.2rem;
		font-size: 1.25rem;
		font-weight: 750;
	}

	.staff-nav {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
	}

	.staff-nav a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		padding: 0.55rem 0.75rem;
		border-radius: var(--radius);
		color: var(--text-muted);
		font-size: 0.925rem;
		font-weight: 600;
	}

	.staff-nav a:hover {
		background: var(--surface-muted);
		color: var(--text);
	}

	.staff-nav a[aria-current='page'] {
		background: color-mix(in srgb, var(--primary) 10%, var(--surface));
		color: var(--primary-hover);
	}

	.staff-loading {
		margin: -0.5rem 0 0;
		color: var(--text-muted);
		font-size: 0.9rem;
	}

	@media (max-width: 639px) {
		.staff-header {
			align-items: flex-start;
		}

		.staff-nav {
			display: grid;
			grid-template-columns: repeat(3, minmax(0, 1fr));
			width: 100%;
		}

		.staff-nav a {
			justify-content: center;
			padding-inline: 0.4rem;
			text-align: center;
		}
	}
</style>
