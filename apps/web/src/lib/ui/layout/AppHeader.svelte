<script lang="ts">
	import { resolve } from '$app/paths';
	import mark from '$lib/assets/favicon.svg';
	import { onMount } from 'svelte';
	import type { Snippet } from 'svelte';
	import type { CurrentUser } from '$lib/api/auth';

	type Props = {
		user?: CurrentUser | null;
		logout?: Snippet;
	};

	let { user = null, logout }: Props = $props();
	let enhanced = $state(false);
	let mobileOpen = $state(false);
	let menuButton: HTMLButtonElement;
	const baseId = $props.id();
	const navigationId = `${baseId}-navigation`;

	onMount(() => {
		enhanced = true;
	});

	function closeMenu() {
		mobileOpen = false;
	}

	function handleKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape' && mobileOpen) {
			closeMenu();
			menuButton.focus();
		}
	}
</script>

<svelte:window onkeydown={handleKeydown} />

<header class="app-header" class:app-header--enhanced={enhanced}>
	<div class="app-header__inner">
		<a class="app-header__brand" href={resolve('/')} onclick={closeMenu}
			><img src={mark} alt="" width="52" height="44" />Pets Board</a
		>
		<a
			class="app-header__post"
			href={resolve('/ads/new')}
			aria-label="Подать объявление"
			onclick={closeMenu}
		>
			<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v16M4 12h16" /></svg>
			<span class="app-header__post-label"
				>Подать<span class="app-header__post-long">&nbsp;объявление</span></span
			></a
		>
		<button
			bind:this={menuButton}
			class="app-header__menu-toggle"
			type="button"
			aria-label={mobileOpen ? 'Закрыть меню' : 'Открыть меню'}
			aria-expanded={mobileOpen}
			aria-controls={navigationId}
			onclick={() => (mobileOpen = !mobileOpen)}
		>
			<svg viewBox="0 0 24 24" aria-hidden="true">
				{#if mobileOpen}
					<path d="m6 6 12 12M18 6 6 18"></path>
				{:else}
					<path d="M4 7h16M4 12h16M4 17h16"></path>
				{/if}
			</svg>
		</button>

		<nav
			id={navigationId}
			class:app-header__nav--open={mobileOpen}
			class="app-header__nav"
			aria-label="Основная навигация"
		>
			<a class="app-header__link" href={resolve('/ads')} onclick={closeMenu}
				><svg viewBox="0 0 24 24" aria-hidden="true"
					><rect x="3" y="3" width="7" height="7" rx="2" /><rect
						x="14"
						y="3"
						width="7"
						height="7"
						rx="2"
					/><rect x="3" y="14" width="7" height="7" rx="2" /><rect
						x="14"
						y="14"
						width="7"
						height="7"
						rx="2"
					/></svg
				>Каталог</a
			>
			{#if user}
				<a class="app-header__link" href={resolve('/my/ads')} onclick={closeMenu}>Мои объявления</a>
				{#if user.role === 'staff'}
					<a class="app-header__link" href={resolve('/staff')} onclick={closeMenu}>Модерация</a>
				{/if}
				<a
					class="app-header__user"
					href={resolve('/account')}
					onclick={closeMenu}
					aria-label="Личный кабинет"
				>
					{user.display_name}
				</a>
				{#if logout}
					{@render logout()}
				{:else}
					<form class="app-header__logout" method="post" action={resolve('/logout')}>
						<button type="submit">Выйти</button>
					</form>
				{/if}
			{:else}
				<a class="app-header__link" href={resolve('/login')} onclick={closeMenu}
					><svg viewBox="0 0 24 24" aria-hidden="true"
						><circle cx="12" cy="7" r="4" /><path d="M4 21v-2a6 6 0 016-5h4a6 6 0 016 5v2z" /></svg
					>Войти</a
				>
				<a class="app-header__link" href={resolve('/register')} onclick={closeMenu}>
					Регистрация
				</a>
			{/if}
		</nav>
	</div>
</header>
