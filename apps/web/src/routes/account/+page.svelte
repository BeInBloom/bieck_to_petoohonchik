<script lang="ts">
	import { resolve } from '$app/paths';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Личный кабинет — Pets Board</title>
</svelte:head>

<PageContainer narrow>
	<section class="account">
		<header class="account__header">
			<p class="account__eyebrow">Личный кабинет</p>
			<h1>{data.user.display_name}</h1>
			<p>{data.user.email}</p>
		</header>

		<nav class="account__links" aria-label="Управление аккаунтом">
			<a class="account__link" href={resolve('/my/ads')}>
				<strong>Мои объявления</strong>
				<span>Просмотр, создание, изменение и удаление ваших объявлений.</span>
				<span class="account__arrow" aria-hidden="true">→</span>
			</a>
			<a class="account__link" href={resolve('/account/password')}>
				<strong>Смена пароля</strong>
				<span>Обновите пароль для входа в аккаунт.</span>
				<span class="account__arrow" aria-hidden="true">→</span>
			</a>
		</nav>
	</section>
</PageContainer>

<style>
	.account {
		display: grid;
		gap: 1.5rem;
	}

	.account__header {
		padding: 1.5rem;
		border: 1px solid var(--border);
		border-radius: 16px;
		background: var(--surface);
	}

	.account__header {
		background: var(--lavender);
		border-radius: 20px;
		padding: 1.5rem;
	}
	.account__eyebrow {
		margin: 0 0 0.4rem;
		color: var(--primary);
		font-size: 0.875rem;
		font-weight: 650;
	}

	.account__header h1 {
		margin: 0;
		font-size: clamp(1.75rem, 5vw, 2.3rem);
		overflow-wrap: anywhere;
	}

	.account__header > p:last-child {
		margin: 0.5rem 0 0;
		color: var(--text-muted);
		overflow-wrap: anywhere;
	}

	.account__links {
		display: grid;
		gap: 0.75rem;
	}

	.account__link {
		position: relative;
		display: grid;
		gap: 0.35rem;
		padding: 1.1rem 3rem 1.1rem 1.1rem;
		border: 1px solid var(--border);
		border-radius: 16px;
		background: var(--surface);
	}

	.account__link:hover {
		border-color: var(--primary);
		box-shadow: var(--shadow-sm);
	}

	.account__link > span:not(.account__arrow) {
		color: var(--text-muted);
		font-size: 0.9rem;
	}

	.account__arrow {
		position: absolute;
		top: 1.1rem;
		right: 1.1rem;
		color: var(--primary);
		background: var(--lime);
		border-radius: 50%;
		width: 2rem;
		height: 2rem;
		display: grid;
		place-items: center;
		font-size: 1.25rem;
	}
</style>
